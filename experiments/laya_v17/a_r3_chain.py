"""Run R3-D (21-40) then R3 (21-30) on one MATLAB engine, both specs, after A4 is committed."""
from __future__ import annotations

import argparse
import sys

from experiments.laya_v17.a_r3 import main as r3_main

JOBS = (
    ("AT6b", "R3-D", "21-40"),
    ("AT6c", "R3-D", "21-40"),
    ("AT6b", "R3", "21-30"),
    ("AT6c", "R3", "21-30"),
)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/laya_v17/A")
    ap.add_argument("--port", type=int, default=50613)
    ap.add_argument("--states", default="results/laya_v13/r2_inputs.json")
    ap.add_argument("--a4", default="results/laya_v17/A/a4_bitid.json")
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args(argv)
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")
    for spec, arm, seeds in JOBS:
        argv = [
            "--spec", spec, "--seeds", seeds, "--arm", arm,
            "--out", a.out, "--port", str(a.port), "--states", a.states,
            "--a4", a.a4, "--i-am-launching",
        ]
        print(f"CHAIN start {spec} {arm} {seeds}", flush=True)
        r3_main(argv)
        print(f"CHAIN done {spec} {arm} {seeds}", flush=True)


if __name__ == "__main__":
    main()
