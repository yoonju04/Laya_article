"""Launch part B2 MATLAB lanes under the v17 resource rules (same cap as part A).

  python -u -m experiments.laya_v17.b2_supervise --out results/laya_v17/B/b2 --i-am-launching
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

from experiments.laya_v17.a_supervise import (
    can_start_new, free_ram_mb, matlab_count, lane_all_done, lane_in_progress, running_a_run_lanes,
)

# After U/U-D finish. Chunks keep one engine on one (spec, arm, seed-range).
LANES_DEFAULT = [
    ("AT51", "GP-rho", "11-20"),
    ("AT51", "GP-J", "11-20"),
    ("AT51", "GP-LJ", "11-20"),
    ("AT51", "GP-RJ", "11-20"),
    ("AT51", "GP-rho", "21-30"),
    ("AT51", "GP-J", "21-30"),
    ("AT51", "GP-LJ", "21-30"),
    ("AT51", "GP-RJ", "21-30"),
    ("AT51", "GP-rho", "31-40"),
    ("AT51", "GP-J", "31-40"),
    ("AT51", "GP-LJ", "31-40"),
    ("AT51", "GP-RJ", "31-40"),
    ("AT51", "GP-rho", "41-50"),
    ("AT51", "GP-J", "41-50"),
    ("AT51", "GP-LJ", "41-50"),
    ("AT51", "GP-RJ", "41-50"),
    ("AT54", "GP-rho", "11-20"),
    ("AT54", "GP-J", "11-20"),
    ("AT54", "GP-LJ", "11-20"),
    ("AT54", "GP-RJ", "11-20"),
    ("AT54", "GP-rho", "21-30"),
    ("AT54", "GP-J", "21-30"),
    ("AT54", "GP-LJ", "21-30"),
    ("AT54", "GP-RJ", "21-30"),
]
PY = sys.executable


def running_b2_lanes() -> set[tuple[str, str, str]]:
    # reuse a_run detector by also matching b2_run
    import os, re
    found: set[tuple[str, str, str]] = set()
    if os.name != "nt":
        return found
    try:
        from experiments.laya_v17.a_supervise import _decode_w
        r = subprocess.run(["wmic", "process", "where", "name='python.exe'", "get", "CommandLine"],
                           capture_output=True, timeout=30)
        text = _decode_w(r.stdout or b"")
    except Exception:
        text = ""
    for line in text.splitlines():
        if "experiments.laya_v17.b2_run" not in line:
            continue
        ms = re.search(r"--spec\s+(\S+)", line)
        ma = re.search(r"--arm\s+(\S+)", line)
        md = re.search(r"--seeds\s+(\S+)", line)
        if ms and ma and md:
            found.add((ms.group(1), ma.group(1), md.group(1)))
    return found


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/laya_v17/B/b2")
    ap.add_argument("--i-am-launching", action="store_true")
    ap.add_argument("--max-engines", type=int, default=3, help="cap this supervisor's live MATLAB lanes (leave room for R3)")
    a = ap.parse_args(argv)
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    logd = out / "logs"
    logd.mkdir(exist_ok=True)
    pending = list(LANES_DEFAULT)
    procs = []
    started = time.time()
    (out / "supervise_start.json").write_text(
        json.dumps(dict(t=time.strftime("%Y-%m-%d %H:%M:%S"), free_mb=free_ram_mb(), matlab=matlab_count())),
        encoding="utf-8",
    )

    def reap():
        alive = []
        for p, lane, lp in procs:
            rc = p.poll()
            if rc is None:
                alive.append((p, lane, lp))
            else:
                print(json.dumps(dict(event="lane_exit", lane=lane, rc=rc, wall=round(time.time()-started, 1))), flush=True)
        return alive

    while pending or procs:
        procs = reap()
        while pending:
            spec, arm, seeds = pending[0]
            if lane_all_done(out, spec, arm, seeds):
                pending.pop(0)
                print(json.dumps(dict(event="skip_done", lane=(spec, arm, seeds))), flush=True)
                continue
            running = running_b2_lanes()
            if (spec, arm, seeds) in running or lane_in_progress(out, spec, arm, seeds):
                pending.pop(0)
                print(json.dumps(dict(event="skip_running", lane=(spec, arm, seeds))), flush=True)
                continue
            ok, why = can_start_new()
            if a.max_engines is not None and len(procs) >= a.max_engines:
                ok, why = False, f"b2 max_engines={a.max_engines} running={len(procs)}"
            if not ok:
                print(json.dumps(dict(event="wait", reason=why, pending=len(pending), running=len(procs),
                                      next_lane=(spec, arm, seeds))), flush=True)
                break
            pending.pop(0)
            tag = f"{spec}_{arm}_{seeds}"
            lp = logd / f"{tag}.out"
            cmd = [PY, "-u", "-m", "experiments.laya_v17.b2_run",
                   "--spec", spec, "--seeds", seeds, "--arm", arm,
                   "--out", str(out), "--i-am-launching"]
            print(json.dumps(dict(event="start", lane=(spec, arm, seeds), why=why, cmd=cmd)), flush=True)
            fh = open(lp, "a", encoding="utf-8")
            p = subprocess.Popen(cmd, stdout=fh, stderr=subprocess.STDOUT, cwd=str(Path.cwd()))
            procs.append((p, (spec, arm, seeds), lp))
            time.sleep(8)
        if pending or procs:
            time.sleep(20)
    print(json.dumps(dict(event="all_done", wall_s=round(time.time()-started, 1))), flush=True)


if __name__ == "__main__":
    main()
