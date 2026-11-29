"""v16-A orchestrator (PC, .venv-bench python; detached). LLM-F lanes (AT6b_thr2/AT6c_thr2 s11-20) + 1 U lane, then
import_llmfals --replay falsifying. Helpers come from the v15 A orchestrator (unchanged).

Gates before EVERY new MATLAB-using process (never kills anything; running campaigns are never cut):
  G0 pause   : results/laya_v16/A/PAUSE exists -> no new launch
  G1 chosen  : results/laya_v16/A/select/SELECTION_COMMITTED exists (protocol: selection committed before any run)
  G2 MATLAB  : count(MATLAB.exe) + 1 <= 5
  G3 RAM     : available physical RAM - 2500 MB >= 4096 MB and available commit >= 5000 MB
  G5 cost    : (LLM-F only) spent + 1.2 USD x (running LLM-F + 1) <= 15 USD   (protocol §3, code-enforced cap)
On start, running v16 LLM-F / U children are ADOPTED by command line instead of relaunched; finished campaigns are skipped
by .done files. OPENAI_API_KEY: only that .env line is read into the child environment; never printed or written."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import time
from pathlib import Path

from experiments.laya_v15 import a_common as C15
from experiments.laya_v15.a_orchestrator import (AdoptedProc, _NullFH, ARCHCOMP, BELOW_NORMAL, CREATE_NO_WINDOW, PY_BENCH,
                                                 PY_LLMF, ROOT, list_processes, load_key_env, matlab_count, mem_mb)

from . import a_common as C

OUT = ROOT / "results" / "laya_v16" / "A"
SCRIPT = "autotrans_thr2_specs.py"
ENGINE_MB = 2500
RAM_FLOOR_MB = 4096
MAX_MATLAB = 5
PER_CAMPAIGN_USD = 1.2


def log(msg):
    line = f"{time.strftime('%Y-%m-%dT%H:%M:%S')} {msg}"
    with (OUT / "orchestrator.log").open("a", encoding="utf-8") as f:
        f.write(line + "\n")
    print(line, flush=True)


def spent(raw: Path) -> float:
    tot = 0.0
    for p in raw.glob("*.evals.jsonl"):
        try:
            tot += C15.cost_of_rows(C15.read_jsonl(p))
        except (ValueError, OSError):
            pass
    return tot


def find_llmf(procs, sp, seed):
    for pid, cmd in procs:
        if ".venv-llmfals" in cmd and SCRIPT in cmd and f" -s {sp} " in cmd and f" --seed {seed} " in cmd:
            return pid
    return None


def find_u(procs):
    for pid, cmd in procs:
        if ".venv-bench" in cmd and "experiments.laya_v16.a_u" in cmd:
            return pid
    return None


class Orch:
    def __init__(self, a):
        self.a = a
        self.raw = OUT / "llmf" / "raw"; self.raw.mkdir(parents=True, exist_ok=True)
        (OUT / "llmf" / "prompts").mkdir(parents=True, exist_ok=True)
        self.udir = OUT / "u"; self.udir.mkdir(parents=True, exist_ok=True)
        self.running = {}

    def gate(self, kind):
        try:
            if (OUT / "PAUSE").exists():
                return "G0 PAUSE file present"
            if not (OUT / "select" / "SELECTION_COMMITTED").exists():
                return "G1 selection not committed"
            n = matlab_count()
            if n + 1 > MAX_MATLAB:
                return f"G2 MATLAB={n} cap={MAX_MATLAB}"
            av, cm = mem_mb()
            if av - ENGINE_MB < RAM_FLOOR_MB or cm < 2 * ENGINE_MB:
                return f"G3 RAM avail={av:.0f}MB commit_avail={cm:.0f}MB floor={RAM_FLOOR_MB}"
            if kind == "LLMF":
                s = spent(self.raw)
                if s + PER_CAMPAIGN_USD * (self.n_llmf() + 1) > self.a.cap:
                    return f"G5 cost spent={s:.3f} cap={self.a.cap}"
            return None
        except Exception as e:  # noqa: BLE001
            log(f"WARNING gate({kind}) error {type(e).__name__}: {e}")
            return f"G9 gate error {type(e).__name__}"

    def spawn(self, args, cwd, logf, env):
        fh = open(logf, "ab")
        p = __import__("subprocess").Popen(args, cwd=str(cwd), stdout=fh, stderr=__import__("subprocess").STDOUT, env=env,
                                           creationflags=BELOW_NORMAL | CREATE_NO_WINDOW)
        return p, fh

    def n_llmf(self):
        return sum(1 for j in self.running.values() if j[0].poll() is None)

    def status(self, jobs, u, last_wait):
        (OUT / "status.json").write_text(json.dumps(dict(t=time.strftime('%Y-%m-%dT%H:%M:%S'), jobs_left=len(jobs),
            running=[f"{k[0]} s{k[1]} pid={v[0].pid}" for k, v in self.running.items()],
            u=("running pid=%s" % u[0].pid) if isinstance(u, tuple) else u, spent=round(spent(self.raw), 4), cap=self.a.cap,
            last_wait=last_wait)), encoding="utf-8")

    def run(self):
        log(f"ORCH START pid={os.getpid()} lanes={self.a.lanes} cap={self.a.cap}")
        env = load_key_env()
        key = bool(env.get("OPENAI_API_KEY"))
        log(f"key={'present' if key else 'absent'}")
        lanes = self.a.lanes if key else 0
        env.update(PYTHONPATH=str(ROOT / "llm-falsifier" / "src"), PYTHONWARNINGS="ignore", PYTHONUTF8="1")
        jobs = [j for j in C.job_order() if not (self.raw / f"{j[0]}_B4_llmfals_s{j[1]}.done").exists()]
        u = None if (self.udir / "U_DONE").exists() or self.a.no_u else "pending"
        procs = list_processes()
        for sp, sd in list(jobs):
            pid = find_llmf(procs, sp, sd)
            if pid:
                lg = self.raw / f"{sp}_B4_llmfals_s{sd}.log"
                self.running[(sp, sd)] = (AdoptedProc(pid), _NullFH(), os.path.getctime(lg) if lg.exists() else time.time())
                jobs.remove((sp, sd)); log(f"ADOPTED LLM-F {sp} s{sd} pid={pid}")
        if u == "pending":
            pid = find_u(procs)
            if pid:
                u = (AdoptedProc(pid), _NullFH()); log(f"ADOPTED U pid={pid}")
        stop_new = lanes == 0
        last_wait = None
        while jobs or self.running or u not in (None, "done"):
            for key_, (p, fh, t0) in list(self.running.items()):
                if p.poll() is not None:
                    fh.close()
                    sp, s = key_
                    stem = self.raw / f"{sp}_B4_llmfals_s{s}"
                    wall = time.time() - t0
                    if p.returncode == 0:
                        (stem.parent / (stem.name + ".done")).write_text(f"wall_s={wall:.1f}", encoding="utf-8")
                    pr = ARCHCOMP / "autotrans_all_specs" / "LLMGB" / f"{sp}_LLMGB_seed{s}_prompts.txt"
                    if pr.exists():
                        shutil.copy2(pr, OUT / "llmf" / "prompts" / pr.name)
                    ev = stem.parent / (stem.name + ".evals.jsonl")
                    rows = C15.read_jsonl(ev) if ev.exists() else []
                    log(f"END LLM-F {sp} s{s} rc={p.returncode} wall_s={wall:.0f} n={len(rows)} ttff={C15.ttff(rows)} "
                        f"cost={C15.cost_of_rows(rows):.3f} spent={spent(self.raw):.3f}")
                    del self.running[key_]
            if isinstance(u, tuple) and u[0].poll() is not None:
                u[1].close(); log(f"END U rc={u[0].returncode}"); u = "done"
            u_turn = u == "pending" and (self.n_llmf() >= 1 or not jobs or stop_new)
            if not u_turn and jobs and not stop_new and self.n_llmf() < lanes:
                g = self.gate("LLMF")
                if g is None:
                    sp, s = jobs.pop(0)
                    C.assert_allowed(sp)
                    stem = self.raw / f"{sp}_B4_llmfals_s{s}"
                    ev = stem.parent / (stem.name + ".evals.jsonl")
                    if ev.exists():
                        ev.unlink()
                    cenv = dict(env, LLMFALS_EVAL_LOG=str(ev))
                    args = [str(PY_LLMF), "-W", "ignore", SCRIPT, "-s", sp, "-o", "LLMGB", "-l", "gpt-5-mini", "-r", "high",
                            "-m", str(C.BUDGET), "--seed", str(s), "--output-time-selection", "6", "--include-critical-time"]
                    p, fh = self.spawn(args, ARCHCOMP, stem.parent / (stem.name + ".log"), cenv)
                    self.running[(sp, s)] = (p, fh, time.time())
                    log(f"START LLM-F {sp} s{s} pid={p.pid} spent_before={spent(self.raw):.3f} running={self.n_llmf()}")
                    time.sleep(60)
                elif g.startswith("G5"):
                    log(f"BUDGET STOP: {g}; {len(jobs)} LLM-F campaigns not started: {jobs}"); stop_new = True; jobs = []
                elif last_wait is None or g.split()[0] != last_wait.split()[0]:
                    log(f"waiting (LLM-F): {g}"); last_wait = g
            if u_turn:
                g = self.gate("U")
                if g is None:
                    p, fh = self.spawn([str(PY_BENCH), "-u", "-m", "experiments.laya_v16.a_u", "--out", str(self.udir), "--i-am-launching"],
                                       ROOT, self.udir / "u.log", dict(os.environ, PYTHONUTF8="1"))
                    u = (p, fh); log(f"START U pid={p.pid}"); time.sleep(60)
                elif last_wait is None or g.split()[0] != last_wait.split()[0]:
                    log(f"waiting (U): {g}"); last_wait = g
            if stop_new and jobs:
                jobs = []
            self.status(jobs, u, last_wait)
            time.sleep(self.a.poll)
        if any(self.raw.glob("*.done")) and not (OUT / "llmf" / "imported" / "campaigns_llmfals.jsonl").exists():
            while self.gate("REPLAY") is not None:
                time.sleep(self.a.poll)
            log("START replay")
            p, fh = self.spawn([str(PY_BENCH), "-u", "-m", "experiments.sf.import_llmfals", "--dir", str(self.raw), "--budget",
                                str(C.BUDGET), "--out", str(OUT / "llmf" / "imported"), "--replay", "falsifying"],
                               ROOT, OUT / "llmf" / "replay.log", dict(os.environ, PYTHONUTF8="1"))
            while p.poll() is None:
                time.sleep(self.a.poll)
            fh.close(); log(f"END replay rc={p.returncode}")
        (OUT / "A_DONE").write_text(time.strftime("%Y-%m-%dT%H:%M:%S"), encoding="utf-8")
        self.status([], u, None)
        log("ORCH DONE")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--lanes", type=int, default=3)
    ap.add_argument("--cap", type=float, default=C.CAP_USD)
    ap.add_argument("--poll", type=int, default=20)
    ap.add_argument("--no-u", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args(argv)
    if a.cap > C.CAP_USD:
        raise SystemExit(f"cap {a.cap} above the protocol cap {C.CAP_USD}")
    OUT.mkdir(parents=True, exist_ok=True)
    if a.dry_run:
        av, cm = mem_mb()
        print(json.dumps(dict(matlab=matlab_count(), avail_mb=round(av), commit_avail_mb=round(cm),
                              selection_committed=(OUT / "select" / "SELECTION_COMMITTED").exists(),
                              spent=round(spent(OUT / "llmf" / "raw"), 4), key_present=bool(load_key_env().get("OPENAI_API_KEY")),
                              script_present=(ARCHCOMP / SCRIPT).exists(), jobs=len(C.job_order()))))
        return
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")
    Orch(a).run()


if __name__ == "__main__":
    main()
