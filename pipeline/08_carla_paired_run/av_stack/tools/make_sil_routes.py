"""Generate multi-curve route candidates on the installed CARLA towns for the SIL fault campaign.

Why: the Bench2Drive routes on Town01-05/10HD are 70-155 m scenario snippets, mostly without a curve, so a fault
onset can rarely be graded (>= 6 s after the event) and almost every rare failure in result_8..12 came from the one
long route (town10_long). This tool samples spawn-point pairs per town, plans them with CARLA's GlobalRoutePlanner and
keeps routes that look like town10_long: 300-650 m, no lane changes, >= 2 real turns, the first turn after a straight
lead-in and enough road after it for the 6 s evaluation window at 40 km/h. No scenarios are attached (clean MPC
fault tests); run them with --green-lights like town10_long.

    python tools/make_sil_routes.py --out scenarios/sil_routes.xml --per-town 3

Needs a running CARLA 0.9.15 (loads each town in turn). Output: one <route id=...> per kept candidate plus a JSON
summary next to it. Candidates still need a fault-free baseline check (tools/check_sil_routes.py).
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "third_party" / "carla_0915"))

import carla  # noqa: E402
from agents.navigation.global_route_planner import GlobalRoutePlanner  # noqa: E402
from agents.navigation.local_planner import RoadOption  # noqa: E402

TOWNS = ["Town01", "Town02", "Town03", "Town04", "Town05", "Town10HD_Opt"]
LANE_CHANGES = {RoadOption.CHANGELANELEFT, RoadOption.CHANGELANERIGHT}


def wrap(a: float) -> float:
    return (a + 180.0) % 360.0 - 180.0


def analyse(path: list) -> dict:
    """path: [(carla.Waypoint, RoadOption)] at ~2 m spacing -> length and turns (>= 30 deg within 40 m)."""
    pts = [w.transform.location for w, _ in path]
    yaw = [w.transform.rotation.yaw for w, _ in path]
    s = [0.0]
    for a, b in zip(pts, pts[1:]):
        s.append(s[-1] + a.distance(b))
    turns, i, n = [], 0, len(path)
    while i < n - 1:
        j = i
        while j + 1 < n and s[j + 1] - s[i] <= 40.0:
            j += 1
        if abs(wrap(yaw[j] - yaw[i])) >= 30.0:
            # grow the turn while the heading keeps changing, then record [start, end]
            k = j
            while k + 1 < n and abs(wrap(yaw[k + 1] - yaw[k])) > 0.5:
                k += 1
            a = i
            while a + 1 < k and abs(wrap(yaw[a + 1] - yaw[a])) <= 0.5:
                a += 1
            turns.append({"s_start": round(s[a], 1), "s_end": round(s[k], 1), "deg": round(wrap(yaw[k] - yaw[a]), 1)})
            i = k + 1
        else:
            i += 1
    return {"length_m": round(s[-1], 1), "turns": turns, "s": s}


def sparse(path: list, s: list, every_m: float = 15.0) -> list:
    keep, last = [0], 0.0
    n = len(path)
    for i in range(1, n):
        # never in or near a junction (+-4 path points = +-8 m): the leaderboard re-plans between consecutive sparse
        # points, and a point at a junction boundary can snap to another connecting lane and send the route around
        # the block (route 1 of the first draft: 637 m planned -> 1234 dense waypoints)
        near_junction = any(path[j][0].is_junction for j in range(max(0, i - 4), min(n, i + 5)))
        if s[i] - last >= every_m and not near_junction:
            keep.append(i); last = s[i]
    if keep[-1] != len(path) - 1:
        keep.append(len(path) - 1)
    return [path[i][0].transform.location for i in keep]


def replanned_length(grp: GlobalRoutePlanner, pts: list) -> float:
    """Length the leaderboard will actually drive: GRP between each pair of consecutive sparse points
    (leaderboard interpolate_trajectory does the same)."""
    total = 0.0
    for a, b in zip(pts, pts[1:]):
        seg = grp.trace_route(a, b)
        locs = [w.transform.location for w, _ in seg]
        total += sum(p.distance(q) for p, q in zip(locs, locs[1:]))
    return total


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=3000)
    ap.add_argument("--out", default=str(ROOT / "scenarios" / "sil_routes.xml"))
    ap.add_argument("--per-town", type=int, default=3)
    ap.add_argument("--tries", type=int, default=600)
    ap.add_argument("--min-len", type=float, default=300.0)
    ap.add_argument("--max-len", type=float, default=650.0)
    ap.add_argument("--lead-in-m", type=float, default=60.0, help="first turn must start this far in (launch + straight)")
    ap.add_argument("--tail-m", type=float, default=90.0, help="road left after the first turn (6 s at 40 km/h = 67 m)")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    client = carla.Client(args.host, args.port)
    client.set_timeout(120.0)
    rng = random.Random(args.seed)
    kept, rid = [], 0
    for town in TOWNS:
        world = client.load_world(town)
        cmap = world.get_map()
        grp = GlobalRoutePlanner(cmap, 2.0)
        spawns = cmap.get_spawn_points()
        found, starts = [], []
        for _ in range(args.tries):
            if len(found) >= args.per_town:
                break
            a, b = rng.sample(spawns, 2)
            if any(a.location.distance(p) < 60.0 for p in starts):
                continue   # spread the routes over the town
            path = grp.trace_route(a.location, b.location)
            if len(path) < 10 or any(opt in LANE_CHANGES for _, opt in path):
                continue
            g = analyse(path)
            L, turns = g["length_m"], g["turns"]
            if not (args.min_len <= L <= args.max_len) or len(turns) < 2:
                continue
            first = turns[0]
            if first["s_start"] < args.lead_in_m or L - first["s_end"] < args.tail_m:
                continue
            pts = sparse(path, g["s"])
            L2 = replanned_length(grp, pts)
            if L2 > 1.10 * L:
                continue   # the sparse points send the re-planned route around a block (detour). Re-planned
                           # lengths of good routes read ~10-15 % SHORT (segment start snapping), so only long is bad
            starts.append(a.location)
            found.append({"town": town, "length_m": L, "replanned_length_m": round(L2, 1), "turns": turns,
                          "first_turn": first, "tail_after_first_turn_m": round(L - first["s_end"], 1),
                          "waypoints": [(round(p.x, 1), round(p.y, 1), round(p.z, 1)) for p in pts]})
        for f in found:
            rid += 1
            f["id"] = str(rid)
            kept.append(f)
        print(f"{town}: kept {len(found)}", flush=True)

    out = Path(args.out)
    lines = ["<!-- av_stack: SIL fault-campaign routes generated by tools/make_sil_routes.py on CARLA 0.9.15",
             "     (GlobalRoutePlanner, no lane changes, >= 2 turns, first turn after a straight lead-in).",
             "     The Bench2Drive leaderboard needs >= 1 scenario per route (config.scenario_configs[0]); each route has",
             "     one HardBreakRoute triggered at its LAST waypoint, i.e. after every graded window, so it never acts",
             "     during a fault test. Run with the green-lights flag. Validate with tools/check_sil_routes.py. -->",
             "<routes>"]
    for f in kept:
        (x1, y1, _), (x2, y2, z2) = f["waypoints"][-2], f["waypoints"][-1]
        yaw = round(math.degrees(math.atan2(y2 - y1, x2 - x1)) % 360.0, 1)
        lines.append(f'   <route id="{f["id"]}" town="{f["town"]}">')
        lines.append("      <waypoints>")
        lines += [f'         <position x="{x}" y="{y}" z="{z}"/>' for x, y, z in f["waypoints"]]
        lines.append("      </waypoints>")
        lines.append("      <scenarios>")
        lines.append(f'         <scenario name="HardBreakRoute_end" type="HardBreakRoute">')
        lines.append(f'            <trigger_point x="{x2}" y="{y2}" z="{z2}" yaw="{yaw}"/>')
        lines.append("         </scenario>")
        lines.append("      </scenarios>")
        lines.append("   </route>")
    lines.append("</routes>")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    summary = [{k: v for k, v in f.items() if k != "waypoints"} for f in kept]
    out.with_suffix(".json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"wrote {len(kept)} routes -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
