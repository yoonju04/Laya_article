"""v18 part L orchestrator (PC, .venv-bench python; detached via scheduled task, single instance by named mutex).
Protocol: research/laya_v18_L_protocol.md. AT51 seeds 11-30, arms LLM-F (spec AT51) and LLM-F-GB (spec AT51gb),
interleaved; then replay of counterexamples on our SUT (import_llmfals --replay falsifying).

Gates before EVERY new LLM-F (MATLAB) process; nothing is ever killed:
  G0 pause   : results/laya_v18/L/PAUSE exists, or control.json {"pause": true}
  G2 MATLAB  : count(MATLAB.exe) + 1 <= 5
  G3 RAM     : available physical RAM - 2400 MB >= 4096 MB
  G4 rate    : while v17 A runs, protocol §3 (median v17 A R3 step seconds after L start / baseline <= 1.10)
  G5 cost    : spent + 2.20 USD x (running + 1) <= 85 USD (cap raised from 60 by user 2026-11-30; reserve raised from 1.50, deviations 2026-11-30)
Lane cap: min(control.json max_lanes (default 2), rate-rule lanes) while v17 A runs; control.json max_lanes after.
Running children are ADOPTED on restart (by command line); finished campaigns are skipped by .done files; a campaign whose
process ended unsuccessfully is moved to raw/aborted/ and rerun once with the same seed.
OPENAI_API_KEY: only that .env line is read into the child environment; never printed or written.

  python -u -m experiments.laya_v18.l_orchestrator --i-am-launching
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

import numpy as np

from experiments.laya_v15 import a_common as C15
from experiments.laya_v15.a_orchestrator import (AdoptedProc, _NullFH, ARCHCOMP, BELOW_NORMAL, CREATE_NO_WINDOW, PY_BENCH,
                                                 PY_LLMF, ROOT, list_processes, load_key_env, matlab_count, mem_mb)

OUT = ROOT / "results" / "laya_v18" / "L"
A17 = ROOT / "results" / "laya_v17" / "A"
SCRIPT = "autotrans_v18_specs.py"
ARMS = {"LLM-F": ("AT51", OUT / "llmf"), "LLM-F-GB": ("AT51gb", OUT / "llmf_gb")}
SEEDS = range(11, 31)
BUDGET = 100
ENGINE_MB, RAM_FLOOR_MB, MAX_MATLAB = 2400, 4096, 5
CAP_USD, PER_CAMPAIGN_USD = 85.0, 2.20   # [A] 2026-11-30: cap 60 -> 85 (user t571u, 00:49 CST); reserve 1.50 -> 2.20 (00:22 CST)
RATE_MAX, RATE_N_MIN, RATE_WINDOW, BASELINE_N = 1.10, 30, 40, 60
ALLOWED = {"AT51", "AT51gb"}
MUTEX = "Local\\laya_v18_L_orch"


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def log(msg):
    with (OUT / "orchestrator.log").open("a", encoding="utf-8") as f:
        f.write(f"{now()} {msg}\n")
    print(f"{now()} {msg}", flush=True)


def event(**kw):
    with (OUT / "events.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(dict(t=now(), **kw)) + "\n")


def spent():
    tot = 0.0
    for _, d in ARMS.values():
        for p in (d / "raw").rglob("*.evals.jsonl"):
            try:
                tot += C15.cost_of_rows(C15.read_jsonl(p))
            except (ValueError, OSError):
                pass
    return tot


def control():
    try:
        c = json.loads((OUT / "control.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        c = {}
    return dict(max_lanes=int(c.get("max_lanes", 2)), pause=bool(c.get("pause", False)))


# ---------------- v17 A rate (protocol §3) ----------------
def a_files():
    return sorted(A17.glob("AT6*_R3_s*.jsonl"), key=lambda p: p.stat().st_mtime)


def a_done():
    return all((A17 / f"{sp}_R3_s{s}.done").exists() for sp in ("AT6b", "AT6c") for s in range(21, 31))


def steps_of(lines):
    """Deviation [B] 2026-11-30 00:20 CST: work-normalised step time = t_wall increment / r3_n_pairs (seconds per scored
    pair) on R3 router steps; raw step time varies 5.8-14.5 s per campaign with the number of pairs."""
    out, prev = [], None
    for ln in lines:
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if prev is not None and r.get("r3_n_pairs") and r.get("t_wall") is not None and prev.get("t_wall") is not None:
            out.append((r["t_wall"] - prev["t_wall"]) / r["r3_n_pairs"])
        prev = r
    return out


def read_lines(p):
    try:
        return [l for l in p.read_text(encoding="utf-8", errors="ignore").splitlines() if l.strip()]
    except OSError:
        return []


def make_baseline():
    steps, counts = [], {}
    for p in a_files():
        L = read_lines(p); counts[p.name] = len(L)
        steps += steps_of(L)
    steps = steps[-BASELINE_N:]     # the most recent regime before the first L launch
    b = dict(t=now(), metric="seconds per scored R3 pair", median_step_s=float(np.median(steps)) if steps else None, n_steps=len(steps),
             files_done=[p.name for p in a_files() if p.with_suffix(".done").exists()], line_counts_at_start=counts)
    (OUT / "rate_baseline.json").write_text(json.dumps(b, indent=1), encoding="utf-8")
    return b


def steps_after(base, since_counts=None):
    """Steps written after the baseline snapshot (or after a later snapshot `since_counts`)."""
    ref = since_counts if since_counts is not None else base["line_counts_at_start"]
    out = []
    for p in a_files():
        L = read_lines(p); k = ref.get(p.name, 0)
        if len(L) > k:
            # include the previous line so the first new increment is defined
            out += steps_of(L[max(0, k - 1):])
    return out


class Orch:
    def __init__(self, a):
        self.a = a
        for _, d in ARMS.values():
            (d / "raw" / "aborted").mkdir(parents=True, exist_ok=True); (d / "prompts").mkdir(parents=True, exist_ok=True)
        self.running = {}
        st = self.load_state()
        self.rate_lanes = st.get("rate_lanes", 1)
        self.rate_paused = st.get("rate_paused", False)
        self.since = st.get("since")            # line counts at the last lane change
        self.retried = set(tuple(x) for x in st.get("retried", []))

    def load_state(self):
        try:
            return json.loads((OUT / "state.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def save_state(self):
        (OUT / "state.json").write_text(json.dumps(dict(rate_lanes=self.rate_lanes, rate_paused=self.rate_paused, since=self.since,
                                                        retried=sorted(self.retried)), indent=1), encoding="utf-8")

    def stem(self, arm, s):
        return ARMS[arm][1] / "raw" / f"AT51_B4_llmfals_s{s}"

    def jobs(self):
        return [(arm, s) for s in SEEDS for arm in ("LLM-F", "LLM-F-GB")
                if not Path(str(self.stem(arm, s)) + ".done").exists() and (arm, s) not in self.running
                and (arm, s) not in self.failed]

    # -------- rate rule --------
    def rate_check(self):
        if a_done():
            return None
        bp = OUT / "rate_baseline.json"
        if not bp.exists():
            return None
        base = json.loads(bp.read_text(encoding="utf-8"))
        if not base.get("median_step_s"):
            return None
        st = steps_after(base, self.since)
        if len(st) < RATE_N_MIN:
            return dict(n=len(st), ratio=None)
        ratio = float(np.median(st[-RATE_WINDOW:])) / base["median_step_s"]
        res = dict(n=len(st), ratio=round(ratio, 3), lanes=self.rate_lanes)
        if ratio > RATE_MAX:
            if self.rate_lanes >= 2:
                self.rate_lanes = 1; self.since = {p.name: len(read_lines(p)) for p in a_files()}
                event(kind="rate_reduce_to_1", **res); log(f"RATE >1.10 ({ratio:.3f}): lanes -> 1")
            elif not self.rate_paused:
                self.rate_paused = True
                event(kind="rate_pause", **res); log(f"RATE >1.10 ({ratio:.3f}) with 1 lane: pause new L launches until v17 A ends")
            self.save_state()
        elif self.rate_lanes == 1 and not self.rate_paused and self.since is None:
            self.rate_lanes = 2; self.since = {p.name: len(read_lines(p)) for p in a_files()}
            event(kind="rate_allow_2", **res); log(f"RATE ok ({ratio:.3f}, n={len(st)}): second lane allowed")
            self.save_state()
        return res

    def lane_cap(self):
        c = control()
        if a_done():
            return c["max_lanes"]
        if self.rate_paused:
            return 0
        return min(c["max_lanes"], self.rate_lanes, 2)

    def gate(self):
        try:
            c = control()
            if (OUT / "PAUSE").exists() or c["pause"]:
                return "G0 PAUSE"
            n = matlab_count()
            if n + 1 > MAX_MATLAB:
                return f"G2 MATLAB={n}"
            av, _ = mem_mb()
            if av - ENGINE_MB < RAM_FLOOR_MB:
                return f"G3 RAM avail={av:.0f}MB"
            if len(self.running) >= self.lane_cap():
                return f"G4 lanes running={len(self.running)} cap={self.lane_cap()}"
            s = spent()
            if s + PER_CAMPAIGN_USD * (len(self.running) + 1) > CAP_USD:
                return f"G5 cost spent={s:.3f}"
            return None
        except Exception as e:  # noqa: BLE001
            return f"G9 gate error {type(e).__name__}: {e}"

    def quarantine(self, arm, s, why):
        st = self.stem(arm, s); ab = st.parent / "aborted"; tag = time.strftime("%Y%m%d%H%M%S")
        for ext in (".evals.jsonl", ".log"):
            p = Path(str(st) + ext)
            if p.exists():
                p.rename(ab / f"{st.name}.{tag}{ext}")
        event(kind="aborted", arm=arm, seed=s, why=why)
        if (arm, s) in self.retried:
            self.failed.add((arm, s)); log(f"ABORTED twice {arm} s{s} ({why}): not rerun"); event(kind="failed_twice", arm=arm, seed=s)
        else:
            self.retried.add((arm, s)); log(f"ABORTED {arm} s{s} ({why}): will rerun once")
        self.save_state()

    def run(self):
        k = ctypes.windll.kernel32
        k.CreateMutexW.restype = ctypes.c_void_p
        self._mutex = k.CreateMutexW(None, False, MUTEX)
        if k.GetLastError() == 183:
            print("another L orchestrator holds the mutex; exiting"); return
        self.failed = set(tuple(x) for x in self.load_state().get("failed", []))
        log(f"ORCH START pid={os.getpid()}")
        env = load_key_env()
        if not env.get("OPENAI_API_KEY"):
            log("key absent: nothing started"); return
        env.update(PYTHONPATH=str(ROOT / "llm-falsifier" / "src"), PYTHONWARNINGS="ignore", PYTHONUTF8="1")
        procs = list_processes()
        for arm, (sp, d) in ARMS.items():
            for s in SEEDS:
                st = self.stem(arm, s)
                if Path(str(st) + ".done").exists():
                    continue
                pid = next((p for p, cmd in procs if ".venv-llmfals" in cmd and SCRIPT in cmd and f" -s {sp} " in cmd
                            and f" --seed {s} " in cmd), None)
                lg = Path(str(st) + ".log")
                if pid:
                    self.running[(arm, s)] = (AdoptedProc(pid), _NullFH(), os.path.getctime(lg) if lg.exists() else time.time())
                    log(f"ADOPTED {arm} s{s} pid={pid}")
                elif Path(str(st) + ".evals.jsonl").exists() or lg.exists():
                    self.quarantine(arm, s, "orphan at orchestrator start (process gone, no .done)")
        last_wait, last_rate = None, 0.0
        while True:
            for key_, (p, fh, t0) in list(self.running.items()):
                if p.poll() is None:
                    continue
                fh.close(); arm, s = key_; st = self.stem(arm, s); wall = time.time() - t0
                ev = Path(str(st) + ".evals.jsonl"); rows = C15.read_jsonl(ev) if ev.exists() else []
                ok = p.returncode == 0 and rows and (len(rows) >= BUDGET or C15.ttff(rows) is not None)
                pr = ARCHCOMP / "autotrans_all_specs" / "LLMGB" / f"{ARMS[arm][0]}_LLMGB_seed{s}_prompts.txt"
                if pr.exists():
                    shutil.copy2(pr, ARMS[arm][1] / "prompts" / pr.name)
                del self.running[key_]
                if ok:
                    Path(str(st) + ".done").write_text(f"wall_s={wall:.1f}", encoding="utf-8")
                    log(f"END {arm} s{s} rc={p.returncode} wall_s={wall:.0f} n={len(rows)} ttff={C15.ttff(rows)} "
                        f"cost={C15.cost_of_rows(rows):.3f} spent={spent():.3f}")
                    event(kind="end", arm=arm, seed=s, n=len(rows), ttff=C15.ttff(rows), wall_s=round(wall, 1),
                          cost=round(C15.cost_of_rows(rows), 4))
                else:
                    self.quarantine(arm, s, f"rc={p.returncode} n={len(rows)}")
            if time.time() - last_rate > 300:
                last_rate = time.time(); self.last_rate = self.rate_check()
            jobs = self.jobs()
            if jobs:
                g = self.gate()
                if g is None:
                    if not (OUT / "rate_baseline.json").exists() and not a_done():
                        b = make_baseline(); log(f"RATE baseline median_step_s={b['median_step_s']} n={b['n_steps']}")
                        event(kind="baseline", median_step_s=b["median_step_s"], n=b["n_steps"])
                    arm, s = jobs[0]; sp = ARMS[arm][0]
                    assert sp in ALLOWED
                    st = self.stem(arm, s); ev = Path(str(st) + ".evals.jsonl")
                    cenv = dict(env, LLMFALS_EVAL_LOG=str(ev))
                    args = [str(PY_LLMF), "-W", "ignore", SCRIPT, "-s", sp, "-o", "LLMGB", "-l", "gpt-5-mini", "-r", "high",
                            "-m", str(BUDGET), "--seed", str(s), "--output-time-selection", "6", "--include-critical-time"]
                    fh = open(str(st) + ".log", "ab")
                    p = subprocess.Popen(args, cwd=str(ARCHCOMP), stdout=fh, stderr=subprocess.STDOUT, env=cenv,
                                         creationflags=BELOW_NORMAL | CREATE_NO_WINDOW)
                    self.running[(arm, s)] = (p, fh, time.time())
                    log(f"START {arm} s{s} pid={p.pid} spent_before={spent():.3f} running={len(self.running)} cap={self.lane_cap()}")
                    event(kind="start", arm=arm, seed=s, pid=p.pid, running=len(self.running))
                    last_wait = None
                    time.sleep(90)       # let the engine come up before re-measuring RAM / MATLAB count
                    continue
                if g.startswith("G5") and not self.running:
                    log(f"BUDGET STOP: {g}; not started: {jobs}"); event(kind="budget_stop", left=len(jobs)); break
                if last_wait is None or g.split()[0] != last_wait.split()[0]:
                    log(f"waiting: {g}"); last_wait = g
            elif not self.running:
                break
            (OUT / "heartbeat.json").write_text(json.dumps(dict(t=now(), pid=os.getpid(), running=[f"{a} s{s}" for a, s in self.running],
                jobs_left=len(jobs), spent=round(spent(), 4), cap=CAP_USD, lane_cap=self.lane_cap(), rate=getattr(self, "last_rate", None),
                last_wait=last_wait, a17_done=a_done(), failed=sorted(self.failed))), encoding="utf-8")
            time.sleep(self.a.poll)
        st = self.load_state(); st["failed"] = sorted(self.failed); (OUT / "state.json").write_text(json.dumps(st, indent=1))
        for arm, (sp, d) in ARMS.items():
            if (d / "imported" / "campaigns_llmfals.jsonl").exists():
                continue
            while self.gate_replay() is not None:
                time.sleep(self.a.poll)
            log(f"START replay {arm}")
            fh = open(d / "replay.log", "ab")
            p = subprocess.Popen([str(PY_BENCH), "-u", "-m", "experiments.sf.import_llmfals", "--dir", str(d / "raw"), "--budget",
                                  str(BUDGET), "--out", str(d / "imported"), "--replay", "falsifying"], cwd=str(ROOT), stdout=fh,
                                 stderr=subprocess.STDOUT, env=dict(os.environ, PYTHONUTF8="1"), creationflags=BELOW_NORMAL | CREATE_NO_WINDOW)
            p.wait(); fh.close(); log(f"END replay {arm} rc={p.returncode}")
        (OUT / "L_DONE").write_text(now(), encoding="utf-8"); log("ORCH DONE")

    def gate_replay(self):
        n = matlab_count(); av, _ = mem_mb()
        if (OUT / "PAUSE").exists():
            return "PAUSE"
        if n + 1 > MAX_MATLAB or av - ENGINE_MB < RAM_FLOOR_MB:
            return "resources"
        return None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--poll", type=int, default=30)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    if a.dry_run:
        av, cm = mem_mb()
        st = []
        for p in a_files():
            st += steps_of(read_lines(p))
        st = st[-BASELINE_N:]
        print(json.dumps(dict(matlab=matlab_count(), avail_mb=round(av), spent=round(spent(), 4), a17_done=a_done(),
                              a17_baseline_median_step_s=float(np.median(st)) if st else None, a17_n_steps=len(st),
                              key_present=bool(load_key_env().get("OPENAI_API_KEY")), script_present=(ARCHCOMP / SCRIPT).exists(),
                              control=control())))
        return
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")
    Orch(a).run()


if __name__ == "__main__":
    main()
