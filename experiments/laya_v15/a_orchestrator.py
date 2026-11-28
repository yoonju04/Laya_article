"""v15 part A orchestrator (PC, .venv-bench python; detached). Runs A0 -> (A1 LLM-F lanes + A2 U lane) -> A1 replay.

Gates checked before EVERY new MATLAB-using process (never kills anything; running campaigns are never cut):
  G1 chain step (1) done      : results/gpu_chain_nov27/s1_stage3_r3s5.DONE exists
  G2 MATLAB engines           : count(MATLAB.exe) + 1 <= 5 (shared with part B); <= 2 while (2) is training (v15.1 fix)
  G3 RAM                      : available physical RAM - ENGINE_MB >= RAM_FLOOR_MB (4 GB; was 8 GB until ② ended)  and  available commit >= 2*ENGINE_MB
  G4 training speed (2)       : baseline items/s of the NEWEST results/gpu_chain_nov27/s2b_train*.out (v15.1 fix: follows the
                                restarted log; rate = optimizer micro-steps x micro_batch, so a micro-batch change does not
                                fake a slowdown), measured only after the log has run >= 10 min warm-up plus >= 15 min of steps
                                (or given with --base-ips); after launches, if the 15-min rate < 0.9 x baseline the A1 lane
                                limit drops by one (min 0, at most one change per 15 min). Skipped once the training log has
                                stopped for 20 min. A change of the newest log resets the baseline.
  G0 pause                    : results/laya_v15/A/PAUSE exists -> no new launch (running campaigns are never cut).
  G5 cost (A1 only)           : spent_A1 + 1.2 USD x (running A1 campaigns + 1) <= CAP (default 40 USD)
A1 job order is the protocol's interleaved order; up to --a1-lanes (3) concurrent LLM-F campaigns, each its own MATLAB
engine. On start the orchestrator ADOPTS still-running A1/A2 child processes (by command line) instead of relaunching them.
OPENAI_API_KEY: only that line of the .env is read into the child environment; never printed or written."""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from . import a_common as C

ROOT = Path(r"C:\Users\omen\sil_bench\surrogate_falsif")
PY_BENCH = Path(r"C:\Users\omen\sil_bench\.venv-bench\Scripts\python.exe")
PY_LLMF = ROOT / ".venv-llmfals" / "Scripts" / "python.exe"
ARCHCOMP = ROOT / "llm-falsifier" / "archcomp"
DOTENV = Path(r"C:\Users\omen\SIL_HACKATHON\.env")
CHAIN = ROOT / "results" / "gpu_chain_nov27"
TRAIN_LOG_GLOB = "s2b_train*.out"      # v15.1: follow the newest of these (s2b_train.out, s2b_train_restart.out, ...)
TRAIN_DONE = CHAIN / "s2_train_r3_at6b_s1_5.DONE"
TRAIN_ACTIVE_S = 1200                  # a log not written for this long = training stopped
BASELINE_WARMUP_S = 600                # ignore the first 10 min of a (new) training log
BASELINE_WINDOW_S = 900                # baseline needs >= 15 min of step lines after warm-up
MAX_MATLAB_TRAINING = 2                # v15.1: total MATLAB.exe on the PC while (2) trains
OUT = ROOT / "results" / "laya_v15" / "A"
ENGINE_MB = 2500
RAM_FLOOR_MB = 4096            # v15.3: was 8192; lowered after ② ended (윤주 님 t555u)
MAX_MATLAB = 5
PAUSE_FILE_NAME = "PAUSE"
BELOW_NORMAL = 0x00004000
CREATE_NO_WINDOW = 0x08000000
PER_CAMPAIGN_USD = 1.2


def log(msg):
    line = f"{time.strftime('%Y-%m-%dT%H:%M:%S')} {msg}"
    with (OUT / "orchestrator.log").open("a", encoding="utf-8") as f:
        f.write(line + "\n")
    print(line, flush=True)


class MEMSTAT(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong), ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong), ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


def mem_mb():
    m = MEMSTAT(); m.dwLength = ctypes.sizeof(MEMSTAT)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.ullAvailPhys / 2**20, m.ullAvailPageFile / 2**20


def decode_console(b):
    """v15.2: console output of tasklist/powershell is in the OEM/ANSI code page (CP949 on Korean Windows), not UTF-8.
    Decode bytes with the locale encoding, falling back to cp949/utf-8, never raising."""
    if b is None:
        return ""
    if isinstance(b, str):
        return b
    import locale
    for enc in (locale.getpreferredencoding(False), "cp949", "utf-8"):
        try:
            return b.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return b.decode("utf-8", "replace")


def run_console(args):
    r = subprocess.run(args, capture_output=True, creationflags=CREATE_NO_WINDOW)
    return decode_console(r.stdout)


def count_matlab_lines(text):
    return sum(1 for ln in text.splitlines() if ln.strip().lower().startswith('"matlab.exe"'))


def matlab_count():
    return count_matlab_lines(run_console(["tasklist", "/FI", "IMAGENAME eq MATLAB.exe", "/FO", "CSV", "/NH"]))


def newest_train_log(chain: Path = CHAIN):
    """Most recently written s2b_train*.out in the chain directory (None if none)."""
    cands = []
    for p in chain.glob(TRAIN_LOG_GLOB):
        try:
            cands.append((p.stat().st_mtime, str(p), p))
        except OSError:
            pass
    return max(cands)[2] if cands else None


class TrainRate:
    """Rate of the newest training log in optimizer micro-steps x micro_batch per second (= train items/s)."""
    STEP = re.compile(r"step (\d+) ")
    MB = re.compile(r"micro_batch (\d+)")

    def __init__(self, chain: Path = CHAIN):
        self.chain = chain
        self.path = None
        self.mb = 1
        self.samples = []          # (time, items) when a new step line appears
        self.last_change = time.time()
        self.first_seen = None     # first time a step line of the CURRENT log was seen

    def poll(self):
        """Returns True when the newest log changed (samples were reset)."""
        changed = False
        p = newest_train_log(self.chain)
        if p is None:
            return False
        if self.path != p:
            changed = self.path is not None
            self.path, self.samples, self.first_seen, self.mb = p, [], None, 1
            try:
                head = p.read_bytes()[:3000].decode("utf-8", "ignore")
                m = self.MB.search(head)
                self.mb = int(m.group(1)) if m else 1
            except OSError:
                pass
        try:
            tail = p.read_bytes()[-4000:].decode("utf-8", "ignore")
        except OSError:
            return changed
        st = [int(x) * self.mb for x in self.STEP.findall(tail)]
        if st and (not self.samples or st[-1] != self.samples[-1][1]):
            now = time.time()
            self.samples.append((now, st[-1])); self.last_change = now
            if self.first_seen is None:
                self.first_seen = now
        return changed

    def stopped(self):
        """True when (2) is not running: DONE marker exists, no log, or the log has been idle >= 20 min.
        v15.3: must not treat a finished log as 'still running' just because poll() stamped last_change=now."""
        return not self.running()

    def running(self):
        """(2) counts as running: a log exists, was written recently and the step-2 DONE marker does not exist."""
        if self.path is None or TRAIN_DONE.exists():
            return False
        try:
            return time.time() - self.path.stat().st_mtime <= TRAIN_ACTIVE_S
        except OSError:
            return False

    def rate(self, t_from, t_to=None, min_window=600):
        t_to = t_to or time.time()
        s = [x for x in self.samples if t_from <= x[0] <= t_to]
        if len(s) < 3 or s[-1][0] - s[0][0] < min_window:
            return None
        return (s[-1][1] - s[0][1]) / (s[-1][0] - s[0][0])


class AdoptedProc:
    """Minimal Popen look-alike (poll/returncode/pid) for a process started by an earlier orchestrator instance."""

    def __init__(self, pid):
        self.pid, self.returncode, self._h = pid, None, None
        k = ctypes.windll.kernel32
        k.OpenProcess.restype = ctypes.c_void_p
        self._h = k.OpenProcess(0x1000 | 0x100000, False, pid)   # QUERY_LIMITED_INFORMATION | SYNCHRONIZE
        if not self._h:
            self.returncode = -1

    def poll(self):
        if self.returncode is not None:
            return self.returncode
        k = ctypes.windll.kernel32
        k.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        if k.WaitForSingleObject(self._h, 0) == 0:
            code = ctypes.c_ulong()
            k.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
            k.GetExitCodeProcess(self._h, ctypes.byref(code))
            self.returncode = int(code.value)
        return self.returncode


class _NullFH:
    def close(self):
        pass


def list_processes():
    """[(pid, commandline)] of python.exe processes (PowerShell CIM; no wmic on current Windows)."""
    txt = run_console(["powershell", "-NoProfile", "-Command",
                       "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | ForEach-Object { \"$($_.ProcessId)`t$($_.CommandLine)\" }"])
    out = []
    for ln in txt.splitlines():
        pid, _, cmd = ln.partition("\t")
        if pid.strip().isdigit():
            out.append((int(pid), cmd))
    return out


def find_a1_process(procs, sp, seed):
    """venv launcher (.venv-llmfals) of a running A1 campaign `sp` seed `seed`."""
    for pid, cmd in procs:
        if ".venv-llmfals" in cmd and "autotrans_contam_specs.py" in cmd and f" -s {sp} " in cmd and f" --seed {seed} " in cmd:
            return pid
    return None


def find_a2_process(procs):
    for pid, cmd in procs:
        if ".venv-bench" in cmd and "experiments.laya_v15.a2_u_thr" in cmd:
            return pid
    return None


def load_key_env():
    env = dict(os.environ)
    if not env.get("OPENAI_API_KEY") and DOTENV.exists():
        for line in DOTENV.read_text(encoding="utf-8", errors="ignore").splitlines():
            m = re.match(r'^\s*OPENAI_API_KEY\s*=\s*"?([^"\s]+)"?\s*$', line)
            if m:
                env["OPENAI_API_KEY"] = m.group(1)
    return env


def a1_spent(raw: Path) -> float:
    tot = 0.0
    for p in raw.glob("*.evals.jsonl"):
        try:
            tot += C.cost_of_rows(C.read_jsonl(p))
        except (ValueError, OSError):
            pass
    return tot


class Orchestrator:
    def __init__(self, a):
        self.a = a
        self.tr = TrainRate()
        self.base_rate = None
        self.a1_limit = a.a1_lanes
        self.last_limit_change = 0.0
        self.first_launch = None
        self.raw = OUT / "a1" / "raw"
        self.raw.mkdir(parents=True, exist_ok=True)
        (OUT / "a1" / "prompts").mkdir(parents=True, exist_ok=True)
        self.t_start = time.time()
        if a.base_ips:
            self.base_rate = a.base_ips

    # ---------------------------------------------------------------- gates
    def matlab_cap(self):
        return MAX_MATLAB_TRAINING if self.tr.running() else MAX_MATLAB

    def gate(self, kind):
        """v15.2: a transient error in a gate check must never kill the orchestrator; treat it as 'not now'."""
        try:
            return self._gate(kind)
        except Exception as e:  # noqa: BLE001
            log(f"WARNING gate({kind}) error {type(e).__name__}: {e}; retry next poll")
            return f"G9 gate error {type(e).__name__}"

    def _gate(self, kind):
        if (OUT / PAUSE_FILE_NAME).exists():
            return "G0 PAUSE file present"
        if not (CHAIN / "s1_stage3_r3s5.DONE").exists():
            return "G1 chain step 1 not done"
        n = matlab_count()
        cap = self.matlab_cap()
        if n + 1 > cap:
            return f"G2 MATLAB={n} cap={cap}"
        avail, commit = mem_mb()
        if avail - ENGINE_MB < RAM_FLOOR_MB or commit < 2 * ENGINE_MB:
            return f"G3 RAM avail={avail:.0f}MB commit_avail={commit:.0f}MB floor={RAM_FLOOR_MB}"
        if not self.tr.stopped():
            if self.base_rate is None:
                r = self.tr.rate(self.tr.first_seen + BASELINE_WARMUP_S, min_window=BASELINE_WINDOW_S) if self.tr.first_seen else None
                if r is None:
                    return "G4 measuring baseline items/s"
                self.base_rate = r
                log(f"baseline train rate {r:.4f} items/s (micro_batch {self.tr.mb}, log {self.tr.path.name if self.tr.path else None})")
        if kind == "A1":
            spent = a1_spent(self.raw)
            if spent + PER_CAMPAIGN_USD * (self.n_running_a1() + 1) > self.a.cap:
                return f"G5 cost spent={spent:.3f}"
        return None

    def check_slowdown(self):
        if self.base_rate is None or self.first_launch is None or self.tr.stopped():
            return
        if time.time() - max(self.first_launch, self.last_limit_change) < 1200:
            return
        r = self.tr.rate(time.time() - 900)
        if r is not None and r < 0.9 * self.base_rate and self.a1_limit > 0:
            self.a1_limit -= 1
            self.last_limit_change = time.time()
            log(f"G4 train rate {r:.4f} < 0.9 x {self.base_rate:.4f} items/s: A1 lane limit -> {self.a1_limit}")
        elif r is not None and int(time.time()) % 1800 < self.a.poll:
            log(f"train rate {r:.4f} items/s (baseline {self.base_rate:.4f}); A1 limit {self.a1_limit}")

    def poll_train(self):
        """Poll the newest training log; a new log (restart) resets the baseline and the slowdown clock."""
        try:
            changed = self.tr.poll()
        except Exception as e:  # noqa: BLE001  (v15.2: never die on a transient read error)
            log(f"WARNING poll_train error {type(e).__name__}: {e}")
            return
        if changed:
            log(f"training log changed -> {self.tr.path.name} (micro_batch {self.tr.mb}); baseline reset")
            self.base_rate = None
            self.last_limit_change = time.time()

    # ---------------------------------------------------------------- processes
    def spawn(self, args, cwd, logf, env=None):
        fh = open(logf, "ab")
        p = subprocess.Popen(args, cwd=str(cwd), stdout=fh, stderr=subprocess.STDOUT, env=env,
                             creationflags=BELOW_NORMAL | CREATE_NO_WINDOW)
        if self.first_launch is None:
            self.first_launch = time.time()
        return p, fh

    def n_running_a1(self):
        return sum(1 for j in self.a1_running.values() if j[0].poll() is None)

    def wait_gate(self, kind):
        last, last_t = None, 0.0
        while True:
            self.poll_train()
            g = self.gate(kind)
            if g is None:
                return
            if last is None or g.split()[0] != last.split()[0] or time.time() - last_t > 1800:
                log(f"waiting ({kind}): {g}")
                last, last_t = g, time.time()
            time.sleep(self.a.poll)

    def run_blocking(self, name, args, logf):
        self.wait_gate(name)
        log(f"START {name}")
        p, fh = self.spawn(args, ROOT, logf, env=dict(os.environ, PYTHONUTF8="1"))
        while p.poll() is None:
            self.poll_train(); time.sleep(self.a.poll)
        fh.close()
        log(f"END {name} rc={p.returncode}")
        return p.returncode

    def run(self):
        log(f"ORCH START pid={os.getpid()} a1_lanes={self.a.a1_lanes} cap={self.a.cap}")
        # ---- A0
        a0 = OUT / "a0"
        if not (a0 / "a0_summary.json").exists():
            a0.mkdir(parents=True, exist_ok=True)
            rc = self.run_blocking("A0", [str(PY_BENCH), "-u", "-m", "experiments.laya_v15.a0_transfer", "--out", str(a0),
                                          "--i-am-launching"], a0 / "a0.log")
            if rc != 0:
                log("A0 failed: stopping"); return
        if not (a0 / "A0_COMMITTED").exists():
            log("A0 done; waiting for A0_COMMITTED (protocol: A0 results are committed before A1/A2 start)")
            while not (a0 / "A0_COMMITTED").exists():
                self.poll_train(); time.sleep(self.a.poll)
            log("A0_COMMITTED seen")
        pf = json.loads((a0 / "a0_summary.json").read_text(encoding="utf-8"))["preflight"]
        if not pf["passed"]:
            log(f"A1 pre-flight rho identity FAILED {pf}: A1 not started"); self.a.a1_lanes = 0
        env = load_key_env()
        if not env.get("OPENAI_API_KEY"):
            log("OPENAI_API_KEY absent: A1 not started"); self.a.a1_lanes = 0
        log(f"key={'present' if env.get('OPENAI_API_KEY') else 'absent'}")
        env.update(PYTHONPATH=str(ROOT / "llm-falsifier" / "src"), PYTHONWARNINGS="ignore", PYTHONUTF8="1")
        self.a1_limit = min(self.a1_limit, self.a.a1_lanes)
        # ---- A1 + A2
        jobs = [j for j in C.a1_job_order() if not (self.raw / f"{j[0]}_B4_llmfals_s{j[1]}.done").exists()]
        self.a1_running = {}
        a2_dir = OUT / "a2"; a2_dir.mkdir(parents=True, exist_ok=True)
        a2 = None if (a2_dir / "A2_DONE").exists() else "pending"
        # ---- v15.1: adopt A1/A2 children left running by a previous orchestrator instance (never relaunch a running campaign)
        procs = list_processes()
        for sp, sd in list(jobs):
            pid = find_a1_process(procs, sp, sd)
            if pid:
                stem = self.raw / f"{sp}_B4_llmfals_s{sd}"
                lg = stem.parent / (stem.name + ".log")
                t0 = os.path.getctime(lg) if lg.exists() else time.time()
                self.a1_running[(sp, sd)] = (AdoptedProc(pid), _NullFH(), t0)
                jobs.remove((sp, sd))
                log(f"ADOPTED running A1 {sp} s{sd} pid={pid}")
        if a2 == "pending":
            pid = find_a2_process(procs)
            if pid:
                a2 = (AdoptedProc(pid), _NullFH())
                log(f"ADOPTED running A2 pid={pid}")
        if self.a1_running or isinstance(a2, tuple):
            self.first_launch = time.time()
        stop_new_a1 = self.a.a1_lanes == 0
        last_wait = None
        while jobs or self.a1_running or a2 not in (None, "done"):
            self.poll_train()
            self.check_slowdown()
            # reap
            for key, (p, fh, t0) in list(self.a1_running.items()):
                if p.poll() is not None:
                    fh.close()
                    sp, s = key
                    stem = self.raw / f"{sp}_B4_llmfals_s{s}"
                    wall = time.time() - t0
                    if p.returncode == 0:
                        (stem.parent / (stem.name + ".done")).write_text(f"wall_s={wall:.1f}", encoding="utf-8")
                    pr = ARCHCOMP / "autotrans_all_specs" / "LLMGB" / f"{sp}_LLMGB_seed{s}_prompts.txt"
                    if pr.exists():
                        shutil.copy2(pr, OUT / "a1" / "prompts" / pr.name)
                    rows = C.read_jsonl(stem.parent / (stem.name + ".evals.jsonl")) if (stem.parent / (stem.name + ".evals.jsonl")).exists() else []
                    log(f"END A1 {sp} s{s} rc={p.returncode} wall_s={wall:.0f} n={len(rows)} ttff={C.ttff(rows)} "
                        f"cost={C.cost_of_rows(rows):.3f} spent={a1_spent(self.raw):.3f}")
                    del self.a1_running[key]
            if a2 not in (None, "pending", "done") and a2[0].poll() is not None:
                a2[1].close(); log(f"END A2 rc={a2[0].returncode}"); a2 = "done"
            # launch A1 lanes first (longest), A2 alongside
            started = False
            a2_turn = a2 == "pending" and (self.n_running_a1() >= 1 or not jobs or stop_new_a1)
            if not a2_turn and jobs and not stop_new_a1 and self.n_running_a1() < self.a1_limit:
                g = self.gate("A1")
                if g is None:
                    sp, s = jobs.pop(0)
                    C.assert_allowed(sp)
                    stem = self.raw / f"{sp}_B4_llmfals_s{s}"
                    ev = stem.parent / (stem.name + ".evals.jsonl")
                    if ev.exists():
                        ev.unlink()
                    cenv = dict(env, LLMFALS_EVAL_LOG=str(ev))
                    args = [str(PY_LLMF), "-W", "ignore", "autotrans_contam_specs.py", "-s", sp, "-o", "LLMGB", "-l", "gpt-5-mini",
                            "-r", "high", "-m", str(C.BUDGET), "--seed", str(s), "--output-time-selection", "6", "--include-critical-time"]
                    p, fh = self.spawn(args, ARCHCOMP, stem.parent / (stem.name + ".log"), env=cenv)
                    self.a1_running[(sp, s)] = (p, fh, time.time())
                    log(f"START A1 {sp} s{s} spent_before={a1_spent(self.raw):.3f} running={self.n_running_a1()} limit={self.a1_limit}")
                    time.sleep(60)          # let the engine come up before re-measuring RAM / MATLAB count
                    started = True
                elif g.startswith("G5"):
                    log(f"BUDGET STOP: {g}; {len(jobs)} A1 campaigns not started"); stop_new_a1 = True
                elif last_wait is None or g.split()[0] != last_wait.split()[0]:
                    log(f"waiting (A1): {g}"); last_wait = g
            if a2_turn:
                g = self.gate("A2")
                if g is None:
                    log("START A2")
                    a2 = self.spawn([str(PY_BENCH), "-u", "-m", "experiments.laya_v15.a2_u_thr", "--out", str(a2_dir), "--i-am-launching"],
                                    ROOT, a2_dir / "a2.log", env=dict(os.environ, PYTHONUTF8="1"))
                    started = True; time.sleep(60)
                elif last_wait is None or g.split()[0] != last_wait.split()[0]:
                    log(f"waiting (A2): {g}"); last_wait = g
            if stop_new_a1 and jobs and not self.a1_running:
                log(f"A1 stopped with {len(jobs)} campaigns not started: {jobs}")
                jobs = []
            (OUT / "status.json").write_text(json.dumps(dict(t=time.strftime('%Y-%m-%dT%H:%M:%S'), jobs_left=len(jobs),
                running=[f"{k[0]} s{k[1]}" for k in self.a1_running], a2=a2 if isinstance(a2, str) or a2 is None else "running",
                a1_limit=self.a1_limit, base_rate=self.base_rate, train_log=(self.tr.path.name if self.tr.path else None),
                train_running=self.tr.running(), matlab_cap=self.matlab_cap(), spent=round(a1_spent(self.raw), 4), last_wait=last_wait)), encoding="utf-8")
            time.sleep(self.a.poll)
        # ---- replay A1 counterexamples through our SUT (import_llmfals --replay falsifying)
        if any(self.raw.glob("*.done")) and not (OUT / "a1" / "imported" / "campaigns_llmfals.jsonl").exists():
            self.run_blocking("A1-replay", [str(PY_BENCH), "-u", "-m", "experiments.sf.import_llmfals", "--dir", str(self.raw),
                                            "--budget", str(C.BUDGET), "--out", str(OUT / "a1" / "imported"), "--replay", "falsifying"],
                              OUT / "a1" / "replay.log")
        (OUT / "A_DONE").write_text(time.strftime("%Y-%m-%dT%H:%M:%S"), encoding="utf-8")
        log("ORCH DONE")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--a1-lanes", type=int, default=3)
    ap.add_argument("--cap", type=float, default=40.0)
    ap.add_argument("--poll", type=int, default=20)
    ap.add_argument("--base-ips", type=float, default=None,
                    help="optional: use this baseline train rate (items/s = micro-steps x micro_batch per s) for the CURRENT training log "
                         "instead of auto-measuring it")
    ap.add_argument("--dry-run", action="store_true", help="print gate state once and exit (no launches)")
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    if a.dry_run:
        av, cm = mem_mb()
        tr = TrainRate(); tr.poll()
        print(json.dumps(dict(chain1_done=(CHAIN / "s1_stage3_r3s5.DONE").exists(), matlab=matlab_count(), avail_mb=round(av),
                              commit_avail_mb=round(cm), train_log=(tr.path.name if tr.path else None), train_mb=tr.mb, train_running=tr.running(),
                              train_last=tr.samples[-1][1] if tr.samples else None,
                              a1_spent=round(a1_spent(OUT / "a1" / "raw"), 4), key_present=bool(load_key_env().get("OPENAI_API_KEY")),
                              jobs=len(C.a1_job_order()))))
        return
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")
    Orchestrator(a).run()


if __name__ == "__main__":
    main()
