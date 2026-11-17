"""Fault-free baseline check for candidate routes (av_stack scenarios/sil_routes.xml or any route XML).

For each route id: run_benchmark.py PDM + supervised MPC, no fault, --green-lights, at the given speed(s); then
  - completed: leaderboard status Completed, route completion 100 %, no collision / off-road / timeout
  - events: engine.scenarios.detect_route_events on the baseline ticks (same detector and thresholds the campaign
    uses) and, per onset event, the time left after it; an event is gradeable when >= min_left_s remain
    (5 s evaluation window + max +1 s offset = 6 s, scenario_space route_onset_exclusions rule)

    python tools/check_sil_routes.py --routes scenarios/sil_routes.xml --speeds 30 40 --out outputs/route_check
Writes <out>/summary.json and prints one line per (route, speed). Needs CARLA running.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import scenarios as SC  # noqa: E402
from engine.config import load_stage_configs  # noqa: E402
from engine.monitor import load_av_stack_run  # noqa: E402

AV = ROOT / "pipeline" / "08_carla_paired_run" / "av_stack"
EVENTS = ("straight", "curve_entry", "curve_apex", "curve_exit")


def check_one(py: str, routes: str, rid: str, kmh: float, out: Path, host: str, port: int, det_cfg: dict,
              min_left_s: float) -> dict:
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [py, str(AV / "run_benchmark.py"), "--routes", routes, "--route-id", rid, "--planner", "pdm",
           "--controller", "supervised", "--max-speed", "%.1f" % kmh, "--seed", "0", "--host", host, "--port", str(port),
           "--traffic-manager-port", str(port + 5000), "--timeout", "600", "--supervisor", "tight", "--no-view",
           "--green-lights", "--out", str(out)]
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    t0 = time.time()
    with (out.parent / (out.name + ".log")).open("w", encoding="utf-8") as fh:
        try:
            rc = subprocess.run(cmd, cwd=str(AV), stdout=fh, stderr=subprocess.STDOUT, env=env, timeout=1500).returncode
        except subprocess.TimeoutExpired:
            rc = -9
    row = {"route_id": rid, "kmh": kmh, "rc": rc, "wall_s": round(time.time() - t0, 1), "out": str(out)}
    try:   # leaderboard's re-planned route (~1 point per metre): catches sparse waypoints that detour around a block
        txt = (out.parent / (out.name + ".log")).read_text(encoding="utf-8", errors="replace")
        row["dense_waypoints"] = int(txt.split("Dense Waypoints:")[1].split()[0])
    except (OSError, IndexError, ValueError):
        row["dense_waypoints"] = None
    try:
        res = json.loads((out / "results.json").read_text(encoding="utf-8"))
        vals = dict(zip(res.get("labels") or [], res.get("values") or []))
        rec = ((res.get("_checkpoint") or {}).get("records") or [{}])[0]
        row.update(status=res.get("entry_status"), route_status=rec.get("status"),
                   completion=float(vals.get("Avg. route completion", 0)),
                   collisions=sum(float(vals.get(k, 0)) for k in vals if k.startswith("Collisions")),
                   offroad=float(vals.get("Off-road infractions", 0)), timeouts=float(vals.get("Route timeouts", 0)),
                   blocked=float(vals.get("Agent blocked", 0)))
    except (OSError, ValueError) as e:
        row["error"] = f"results.json: {e}"
        return row
    try:
        run = load_av_stack_run(out)
        ev = SC.detect_route_events(run.ticks, run.dt, **det_cfg)
        t_end = ev.get("t_end")
        row["n_curves"] = ev.get("n_curves")
        row["t_end"] = t_end
        row["events"] = {e: (None if ev.get(e) is None else round(ev[e], 2)) for e in EVENTS}
        row["gradeable"] = [e for e in EVENTS if ev.get(e) is not None and t_end is not None and t_end - ev[e] >= min_left_s]
    except Exception as e:  # noqa: BLE001 - report, keep checking the other routes
        row["error"] = f"events: {e}"
    row["ok"] = (row.get("completion", 0) >= 99.9 and row.get("collisions", 1) == 0 and row.get("offroad", 1) == 0
                 and row.get("timeouts", 1) == 0 and row.get("blocked", 1) == 0)
    return row


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--routes", default="scenarios/sil_routes.xml", help="route XML (relative to av_stack or absolute)")
    ap.add_argument("--ids", nargs="*", help="route ids (default: all in the file)")
    ap.add_argument("--speeds", nargs="+", type=float, default=[30.0])
    ap.add_argument("--out", default=str(ROOT / "outputs" / "route_check"))
    ap.add_argument("--host", default=os.environ.get("CARLA_HOST", "127.0.0.1"))
    ap.add_argument("--port", type=int, default=int(os.environ.get("CARLA_PORT", "3000")))
    ap.add_argument("--min-left-s", type=float, default=6.0)
    args = ap.parse_args()

    rpath = Path(args.routes) if Path(args.routes).is_absolute() else AV / args.routes
    ids = args.ids or [r.get("id") for r in ET.parse(rpath).getroot().findall("route")]
    towns = {r.get("id"): r.get("town") for r in ET.parse(rpath).getroot().findall("route")}
    cfg = load_stage_configs()
    det_cfg = cfg["paired_runs"].get("event_detection") or {}
    py = str(AV / ".venv-tfpp" / "Scripts" / "python.exe")
    if not Path(py).is_file():
        py = str(AV / ".venv-tfpp" / "bin" / "python")
    out_root = Path(args.out).resolve()   # run_benchmark.py runs with cwd=av_stack
    rows = []
    for rid in ids:
        for kmh in args.speeds:
            row = check_one(py, args.routes, rid, kmh, out_root / f"r{rid}_{int(kmh)}kmh", args.host, args.port,
                            det_cfg, args.min_left_s)
            row["town"] = towns.get(rid)
            rows.append(row)
            print(json.dumps({k: row.get(k) for k in ("route_id", "town", "kmh", "ok", "completion", "collisions", "dense_waypoints",
                                                     "offroad", "t_end", "n_curves", "gradeable", "wall_s", "error")}),
                  flush=True)
            (out_root / "summary.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
