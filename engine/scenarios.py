"""04 scenario handling: candidate schema, space filling, local perturbation, feasibility gate, GP features.

The scenario space is sim-eval's scenario_space_av_stack.yaml (faults F-01..F-07, environment,
fault_timing). Candidates look like:
  {scenario_id, seed_scenario_id, source, route_id, environment: {max_speed_kmh},
   fault: {fault_id, mode, params}, onset_event, onset_offset_s, hypothesis_ids: ['S1'],
   evidence_ids, expected_mechanism, missing_information, tags}
"""
from __future__ import annotations

import hashlib
import json
import math
import random
from typing import Any

from . import judgment as J

WHOLE_RUN_S = 500.0  # same as sim-eval scenario_space.py: faults without duration stay on until the route ends


def cand_id(c: dict) -> str:
    key = json.dumps({k: c.get(k) for k in ("route_id", "environment", "fault", "onset_event", "onset_offset_s")},
                     sort_keys=True, default=str)
    return "SC-" + hashlib.sha1(key.encode()).hexdigest()[:10]


def faults_by_id(space: dict) -> dict[str, dict]:
    return {f["id"]: f for f in space.get("faults", [])}


FRICTION = "tire_friction_scale"


def friction_axis(space: dict) -> dict | None:
    """environment.tire_friction_scale when run_benchmark.py can apply it (has a `cli:` flag; integration3), else None."""
    spec = (space.get("environment") or {}).get(FRICTION)
    return spec if isinstance(spec, dict) and spec.get("cli") and "range" in spec else None


def friction_of(c: dict) -> float:
    """Tire friction scale of a candidate (1.0 = CARLA default tyres, also for candidates made before integration3)."""
    v = (c.get("environment") or {}).get(FRICTION)
    return 1.0 if v is None else float(v)


def _param_unit(spec: dict, value: Any) -> float | None:
    if "range" in spec:
        lo, hi = spec["range"]
        return None if not isinstance(value, (int, float)) else (float(value) - lo) / (hi - lo)
    if "ranges" in spec:
        lo, hi = spec["ranges"][0][0], spec["ranges"][-1][1]
        return (float(value) - lo) / (hi - lo)
    vals = spec.get("values") or []
    if value in vals:
        return vals.index(value) / max(1, len(vals) - 1)
    return None


def _param_from_unit(spec: dict, u: float) -> Any:
    u = min(max(u, 0.0), 1.0)
    if "range" in spec:
        lo, hi = spec["range"]
        return lo + u * (hi - lo)
    if "ranges" in spec:
        lo, hi = spec["ranges"][0][0], spec["ranges"][-1][1]
        return lo + u * (hi - lo)
    vals = spec["values"]
    return vals[min(len(vals) - 1, int(round(u * (len(vals) - 1))))]


def sampling_ranges(space: dict, fault: dict) -> dict:
    """Ranges to SAMPLE a fault from: the global environment / timing ranges, narrowed by the fault's
    `handover_axes` (integration3 #3, control faults F-01/F-02: onset around curve entry/apex, higher speed,
    friction). Validation (G-02) still uses the global ranges."""
    ho = fault.get("handover_axes") or {}
    fax = friction_axis(space)
    pick = lambda key, default: (ho.get(key) or {}).get("range") or (ho.get(key) or {}).get("values") or default
    return {"onset_event": list(pick("onset_event", space["fault_timing"]["onset_event"]["values"])),
            "offset_s": list(pick("offset_s", space["fault_timing"]["offset_s"]["range"])),
            "max_speed_kmh": list(pick("max_speed_kmh", space["environment"]["max_speed_kmh"]["range"])),
            "tire_friction_scale": list(pick("tire_friction_scale", fax["range"])) if fax else None}


def onset_exclusions(space: dict, route_id: str | None, speed_kmh: float | None = None) -> set[str]:
    """integration3 #8b: onset_events this route cannot grade (scenario_space route_onset_exclusions).
    An entry is an event name (always excluded) or {event, min_kmh} (excluded at max_speed_kmh >= min_kmh; with
    speed_kmh None such a conditional entry is not applied).
    route_max_speed_kmh {route: cap}: at max_speed_kmh >= cap every onset event is excluded (the fault-free baseline
    of that route fails at that speed, e.g. PDM collides in a junction), so no candidate on it passes the gate."""
    out: set[str] = set()
    cap = (space.get("route_max_speed_kmh") or {}).get(route_id)
    if cap is not None and speed_kmh is not None and float(speed_kmh) >= float(cap) - 1e-9:
        return set(space["fault_timing"]["onset_event"]["values"])
    for e in ((space.get("route_onset_exclusions") or {}).get(route_id) or []):
        if isinstance(e, str):
            out.add(e)
        elif isinstance(e, dict) and e.get("event"):
            lo = e.get("min_kmh")
            if lo is None or (speed_kmh is not None and float(speed_kmh) >= float(lo) - 1e-9):
                out.add(str(e["event"]))
    return out


def allowed_onset_events(space: dict, route_id: str, fault: dict | None = None, speed_kmh: float | None = None) -> list[str]:
    """onset_event values minus route_onset_exclusions for this route (and speed). With `fault`, start from the fault's
    sampling values (handover_axes of the control faults) instead of the global list."""
    base = sampling_ranges(space, fault)["onset_event"] if fault is not None else space["fault_timing"]["onset_event"]["values"]
    ex = onset_exclusions(space, route_id, speed_kmh)
    return [e for e in base if e not in ex]


def make_candidate(space: dict, *, route_id: str, speed: float, fault_id: str, params: dict, onset_event: str,
                   offset: float, source: str, objective: str = "S1", round_index: int = 0,
                   seed_scenario_id: str | None = None, friction: float | None = None, **extra) -> dict:
    f = faults_by_id(space)[fault_id]
    env = {"max_speed_kmh": round(float(speed), 2)}
    if friction_axis(space) is not None:   # integration3: --tire-friction-scale (default 1.0 = CARLA tyres)
        env[FRICTION] = round(float(1.0 if friction is None else friction), 3)
    c = dict(route_id=route_id, environment=env,
             fault={"fault_id": fault_id, "mode": f["injector_mode"],
                    "params": {k: (round(v, 4) if isinstance(v, float) else v) for k, v in params.items()}},
             onset_event=onset_event, onset_offset_s=round(float(offset), 3), hypothesis_ids=[objective],
             source=source, round=round_index, evidence_ids=extra.pop("evidence_ids", []),
             expected_mechanism=extra.pop("expected_mechanism", None),
             missing_information=extra.pop("missing_information", None), tags=[], **extra)
    c["scenario_id"] = cand_id(c)
    c["seed_scenario_id"] = seed_scenario_id or c["scenario_id"]
    return c


def unit_dims(space: dict, fault_pool: list[str]) -> int:
    return 6  # route, speed, fault, param-u, onset_event, offset (+ second param folded into same u)


def space_filling(space: dict, routes: list[str], fault_pool: list[str], n: int, rng: random.Random,
                  objective: str = "S1", round_index: int = 0, source: str = "space_filling",
                  max_controls: int | None = None, speed_step: float = 0.0) -> list[dict]:
    """Latin-hypercube style: every continuous dim is stratified into n bins; categoricals cycle.

    integration3 #8c: fault types really cycle (random start; before, each sample drew a random fault, so a 4-run cold
    start covered 2-4 of 7 types), and each fault cycles through its onset_events (fault x onset stratified), routes
    cycle too. max_controls: at most this many control-fault samples (the round's BUG-025 cap, so the cycle does not
    produce control faults cap_controls would drop); the cycle then moves on to the next risk fault.
    integration3 #8b: only onset_events the route can grade at that speed (route_onset_exclusions); a route with none
    left for the fault is swapped for the next route that has one. speed_step: the runner's speed_step_kmh, so the
    exclusion is checked at the speed quantize() will round to (else 28 km/h passes and is rejected at 30)."""
    if n <= 0 or not fault_pool or not routes:
        return []
    fax = friction_axis(space)
    faults = faults_by_id(space)
    strata = [rng.sample(range(n), n) for _ in range(4 if fax else 3)]
    f0, r0 = rng.randrange(len(fault_pool)), rng.randrange(len(routes))
    ev_start = {fid: rng.randrange(8) for fid in fault_pool}
    used: dict[str, int] = {}
    n_ctrl = 0
    out = []
    k = 0          # position in the fault cycle
    for i in range(n):
        u_speed, u_par, u_off = ((strata[d][i] + rng.random()) / n for d in range(3))
        u_fr = (strata[3][i] + rng.random()) / n if fax else None
        fid = None
        for _ in range(len(fault_pool)):
            cand = fault_pool[(f0 + k) % len(fault_pool)]
            k += 1
            if max_controls is not None and faults[cand].get("group") == "control" and n_ctrl >= max_controls:
                continue
            fid = cand
            break
        if fid is None:
            break
        f = faults[fid]
        rg = sampling_ranges(space, f)   # integration3 #3: control faults sample their handover_axes
        env, off = rg["max_speed_kmh"], rg["offset_s"]
        friction = None
        if fax:
            flo, fhi = rg["tire_friction_scale"]
            friction = flo + u_fr * (fhi - flo)
        params = {k_: _param_from_unit(spec, u_par if j == 0 else rng.random()) for j, (k_, spec) in enumerate((f.get("params") or {}).items())}
        speed = env[0] + u_speed * (env[1] - env[0])
        q_speed = round(speed / speed_step) * speed_step if speed_step > 0 else speed
        route = routes[(r0 + i) % len(routes)]
        order = routes[routes.index(route):] + routes[:routes.index(route)]
        # onset_event: this fault's next one in its own cycle; the route cycle moves on to the first route that can
        # grade it (route_onset_exclusions), else to any route with an allowed onset
        base = rg["onset_event"]
        j = used.get(fid, 0)
        want = [base[(ev_start[fid] + j + t) % len(base)] for t in range(len(base))]
        allowed = {r: allowed_onset_events(space, r, f, q_speed) for r in order}
        pick = next(((r, ev) for ev in want for r in order if ev in allowed[r]), None)
        if pick is None:
            continue
        route, onset = pick
        used[fid] = j + 1 + want.index(onset)
        n_ctrl += f.get("group") == "control"
        out.append(make_candidate(space, route_id=route,
                                  speed=speed, fault_id=fid, params=params,
                                  onset_event=onset, offset=off[0] + u_off * (off[1] - off[0]),
                                  source=source, objective=objective, round_index=round_index, friction=friction))
    return out


def truth_points(space: dict, routes: list[str], fault_pool: list[str], n: int, rng: random.Random) -> list[dict]:
    """integration3 #8c: FROZEN copy of space_filling as of 02832ea (random fault per sample, random onset), used only
    for the mock GP sign-accuracy test set (run.boundary_accuracy, Random(1234)). Changing space_filling must not move
    the yardstick: with the new cycling sampler the 40 test points changed (truth safe fraction 0.65 -> 0.90) and
    before/after accuracies were not comparable. Not used to choose scenarios."""
    if n <= 0:
        return []
    fax = friction_axis(space)
    strata = [rng.sample(range(n), n) for _ in range(4 if fax else 3)]
    out = []
    for i in range(n):
        u_speed, u_par, u_off = ((strata[d][i] + rng.random()) / n for d in range(3))
        u_fr = (strata[3][i] + rng.random()) / n if fax else None
        fid = fault_pool[(i + rng.randrange(len(fault_pool))) % len(fault_pool)]
        f = faults_by_id(space)[fid]
        rg = sampling_ranges(space, f)
        env, events, off = rg["max_speed_kmh"], rg["onset_event"], rg["offset_s"]
        events = [e for e in events if e in CURVE_EVENTS]   # onset-risk: keep the frozen set on the 4 original events
        friction = None
        if fax:
            flo, fhi = rg["tire_friction_scale"]
            friction = flo + u_fr * (fhi - flo)
        params = {k: _param_from_unit(spec, u_par if j == 0 else rng.random()) for j, (k, spec) in enumerate((f.get("params") or {}).items())}
        out.append(make_candidate(space, route_id=routes[i % len(routes)] if i < len(routes) else rng.choice(routes),
                                  speed=env[0] + u_speed * (env[1] - env[0]), fault_id=fid, params=params,
                                  onset_event=rng.choice(events), offset=off[0] + u_off * (off[1] - off[0]),
                                  source="truth_set", objective="S1", round_index=0, friction=friction))
    return out


def perturb(space: dict, seed: dict, n: int, rng: random.Random, scale: float = 0.15) -> list[dict]:
    """04 local perturbation: route, fault type and onset_event stay fixed (05b answers reusable)."""
    env = space["environment"]["max_speed_kmh"]["range"]
    off = space["fault_timing"]["offset_s"]["range"]
    f = faults_by_id(space)[seed["fault"]["fault_id"]]
    out = []
    for _ in range(n):
        sp = min(env[1], max(env[0], seed["environment"]["max_speed_kmh"] + rng.gauss(0, scale) * (env[1] - env[0])))
        of = min(off[1], max(off[0], seed["onset_offset_s"] + rng.gauss(0, scale) * (off[1] - off[0])))
        params = {}
        for k, spec in (f.get("params") or {}).items():
            u = _param_unit(spec, seed["fault"]["params"].get(k, spec.get("default")))
            params[k] = _param_from_unit(spec, (u if u is not None else 0.5) + rng.gauss(0, scale))
        fr = None
        fax = friction_axis(space)
        if fax:
            flo, fhi = fax["range"]
            fr = min(fhi, max(flo, friction_of(seed) + rng.gauss(0, scale) * (fhi - flo)))
        out.append(make_candidate(space, route_id=seed["route_id"], speed=sp, fault_id=f["id"], params=params,
                                  onset_event=seed["onset_event"], offset=of, source="perturbation",
                                  objective=(seed.get("hypothesis_ids") or ["S1"])[0], round_index=seed.get("round", 0),
                                  seed_scenario_id=seed["seed_scenario_id"], friction=fr))
    return out


def validate_against_space(space: dict, c: dict, routes: list[str], *, check_exclusions: bool = True) -> list[str]:
    """G-02: every parameter maps to a run_benchmark.py argument inside the declared range; integration3 #8b: and the
    (route, onset_event, speed) is not in route_onset_exclusions (would always fail V-03; check_exclusions=False for
    --gp-history, where such a run already exists and was graded)."""
    problems = []
    if c.get("route_id") not in routes:
        problems.append(f"unknown route {c.get('route_id')}")
    fid = (c.get("fault") or {}).get("fault_id")
    f = faults_by_id(space).get(fid)
    if f is None:
        return problems + [f"unknown fault {fid}"]
    if not f.get("implemented"):
        problems.append(f"{fid} not implemented in injector")
    lo, hi = space["environment"]["max_speed_kmh"]["range"]
    sp = (c.get("environment") or {}).get("max_speed_kmh")
    if not isinstance(sp, (int, float)) or not lo <= sp <= hi:
        problems.append(f"max_speed_kmh {sp} outside [{lo},{hi}]")
    fr = (c.get("environment") or {}).get(FRICTION)
    if fr is not None:
        fax = friction_axis(space)
        if fax is None:
            problems.append("tire_friction_scale given but run_benchmark has no flag for it in this space")
        elif not isinstance(fr, (int, float)) or not fax["range"][0] - 1e-9 <= fr <= fax["range"][1] + 1e-9:
            problems.append(f"tire_friction_scale {fr} outside {fax['range']}")
    if c.get("onset_event") not in space["fault_timing"]["onset_event"]["values"]:
        problems.append(f"onset_event {c.get('onset_event')}")
    elif check_exclusions and c.get("onset_event") in onset_exclusions(space, c.get("route_id"),
                                                                       sp if isinstance(sp, (int, float)) else None):
        cap = (space.get("route_max_speed_kmh") or {}).get(c.get("route_id"))
        if cap is not None and isinstance(sp, (int, float)) and float(sp) >= float(cap) - 1e-9:
            problems.append(f"max_speed_kmh {sp} on {c.get('route_id')} >= route_max_speed_kmh {cap} "
                            f"(fault-free baseline fails at that speed)")
        else:
            problems.append(f"onset_event {c.get('onset_event')} excluded on {c.get('route_id')} at {sp} km/h "
                            f"(route_onset_exclusions: < 6 s left after the event, V-03)")
    olo, ohi = space["fault_timing"]["offset_s"]["range"]
    if not isinstance(c.get("onset_offset_s"), (int, float)) or not olo <= c["onset_offset_s"] <= ohi:
        problems.append("onset_offset_s outside range")
    params = (c.get("fault") or {}).get("params") or {}
    for k, spec in (f.get("params") or {}).items():
        v = params.get(k)
        if v is None:
            problems.append(f"missing param {k}")
        elif "range" in spec and not (spec["range"][0] - 1e-9 <= v <= spec["range"][1] + 1e-9):
            problems.append(f"{k}={v} outside {spec['range']}")
        elif "values" in spec and v not in spec["values"]:
            problems.append(f"{k}={v} not in {spec['values']}")
    extra = set(params) - set(f.get("params") or {})
    if extra:
        problems.append(f"unexpected params {sorted(extra)}")
    return problems


def gate(space: dict, c: dict, routes: list[str], route_events: dict | None, lat_acc_threshold: float | None,
         min_window_s: float | None = None) -> tuple[bool, list[str], list[str]]:
    """G-01..G-03 (04 feasibility_expansion.yaml), plus V-03 once the route's baseline is known. Returns (ok, tags, problems)."""
    problems = validate_against_space(space, c, routes)
    events = None
    if route_events is not None:
        events = [k for k in ALL_EVENTS if route_events.get(k) is not None]
    nominal = None
    if route_events is not None and c.get("onset_event") in (route_events.get("kappa_at") or {}):
        k = route_events["kappa_at"][c["onset_event"]]
        v = min(c["environment"]["max_speed_kmh"] / 3.6, (route_events.get("speed_at") or {}).get(c["onset_event"], 1e9))
        nominal = v * v * abs(k)
    c["nominal_lateral_acc_mps2"] = nominal
    # integration3: P-02 limit 0.5*mu*g scales with the tyre friction of the candidate (mu = 0.9 * scale)
    lat_th = None if lat_acc_threshold is None else lat_acc_threshold * friction_of(c)
    ok, tags = J.feasibility_gate(dict(c, nominal_lateral_acc_mps2=nominal),
                                  events if events is not None else [c.get("onset_event")],
                                  lat_th, carla_mapping_ok=not problems)
    if events is None and ok:
        tags.append("G-01_pending_baseline")
    # BUG-028: an onset closer to the route end than the minimum evaluation window can never be graded (09 V-03);
    # e.g. 28035 has one curve at 46.5-49 s and ends at 52 s, so its curve_apex / curve_exit onsets are dead
    t_end = (route_events or {}).get("t_end")
    onset = onset_time(c, route_events, space) if ok and route_events and t_end is not None and min_window_s else None
    if onset is not None and t_end - onset < min_window_s:
        ok = False
        tags.append("V-03_reject")
        problems.append(f"onset {onset:.1f} s leaves {t_end - onset:.1f} s before the route ends ({min_window_s:.0f} s needed)")
    # onset-risk: the onset must stay inside the detected event window (fault_timing.onset_window, policy reject)
    wp = onset_window_problem(space, c, route_events) if ok else None
    if wp:
        ok = False
        tags.append("G-05_onset_outside_window")
        problems.append(wp)
    return ok, tags, problems


def dedup(cands: list[dict], space: dict, routes: list[str], fault_pool: list[str], min_distance: float) -> list[dict]:
    kept: list[dict] = []
    for c in cands:
        x = numeric_features(c, space, routes, fault_pool)[0]
        if all(math.dist(x, numeric_features(k, space, routes, fault_pool)[0]) >= min_distance for k in kept):
            kept.append(c)
    return kept


def param_names(space: dict, fault_pool: list[str]) -> list[str]:
    """Every fault parameter name used by the pool, in first-seen order (shared names such as magnitude_rad of
    bias / intermittent_bias share a feature column)."""
    out: list[str] = []
    for fid in fault_pool:
        for k in (faults_by_id(space).get(fid, {}).get("params") or {}):
            if k not in out:
                out.append(k)
    return out


def numeric_features(c: dict, space: dict, routes: list[str], fault_pool: list[str]) -> tuple[list[float], list[str]]:
    """X-3 'numeric only' block, every value on [0, 1]: route one-hot, speed, tyre friction, fault one-hot,
    one column per fault parameter NAME (unit position in its range; spec default when the plan omits it; 0.5 when
    the fault has no such parameter), onset one-hot, offset.

    integration3: the old encoding had two shared slots param_u0/param_u1 (only the first two parameters of a fault
    reached the GP, so F-06's new magnitude/ramp would have been invisible, and different meanings shared a column)."""
    names, x = [], []
    for r in routes:
        names.append(f"route={r}"); x.append(1.0 if c.get("route_id") == r else 0.0)
    lo, hi = space["environment"]["max_speed_kmh"]["range"]
    names.append("max_speed_u"); x.append((c["environment"]["max_speed_kmh"] - lo) / (hi - lo))
    fax = friction_axis(space)
    if fax:
        flo, fhi = fax["range"]
        names.append("tire_friction_u"); x.append((friction_of(c) - flo) / (fhi - flo))
    for fid in fault_pool:
        names.append(f"fault={fid}"); x.append(1.0 if c["fault"]["fault_id"] == fid else 0.0)
    f = faults_by_id(space)[c["fault"]["fault_id"]]
    fparams = f.get("params") or {}
    given = c["fault"].get("params") or {}
    for k in param_names(space, fault_pool):
        u = None
        if k in fparams:
            u = _param_unit(fparams[k], given.get(k, fparams[k].get("default")))
        names.append(f"param:{k}"); x.append(0.5 if u is None else min(1.0, max(0.0, u)))
    for ev in space["fault_timing"]["onset_event"]["values"]:
        names.append(f"onset={ev}"); x.append(1.0 if c.get("onset_event") == ev else 0.0)
    olo, ohi = space["fault_timing"]["offset_s"]["range"]
    names.append("offset_u"); x.append((c["onset_offset_s"] - olo) / (ohi - olo))
    return x, names


def onset_time(c: dict, route_events: dict, space: dict | None = None) -> float | None:
    """Absolute onset = max(0.5, event time + onset_offset_s). onset-risk: with `space` and fault_timing.onset_window
    policy clamp, an onset outside the event window (onset_window_bounds) is moved to its nearest edge; the planned
    onset_offset_s in the candidate is not changed (the run's onset_s records the clamped time)."""
    t = route_events.get(c["onset_event"])
    if t is None:
        return None
    on = max(0.5, float(t) + float(c["onset_offset_s"]))
    if space is not None and onset_window_cfg(space)["policy"] == "clamp":
        b = onset_window_bounds(c, route_events, space)
        if b is not None:
            on = max(0.5, min(max(on, b[0]), b[1]))
    return on


def fault_cli_local(space: dict, c: dict, onset_s: float) -> list[str]:
    """Same mapping as sim-eval scenario_space.py to_cli (used only when that file is not importable)."""
    f = faults_by_id(space)[c["fault"]["fault_id"]]
    p = c["fault"]["params"]
    if "delay_ticks" in p:
        mag = p["delay_ticks"]
    elif "side" in p:
        mag = 1.0 if p["side"] == "positive" else -1.0
    elif "overrun_ms" in p:   # compute_overrun: --fault-magnitude = reported solve time [ms]
        mag = p["overrun_ms"]
    else:
        mag = p.get("magnitude_rad", p.get("rate_rad_s"))
    args = ["--mpc-fault", f["injector_mode"], "--fault-start", "%.2f" % onset_s,
            "--fault-duration", "%.2f" % p.get("duration_s", WHOLE_RUN_S)]
    if mag is not None:
        args += ["--fault-magnitude", "%.4f" % mag]
    if "on_s" in p:
        args += ["--fault-on", "%.3f" % p["on_s"], "--fault-off", "%.3f" % p["off_s"]]
    for name, spec in (f.get("params") or {}).items():   # integration3: --saturate-level / --fault-ramp
        if (spec or {}).get("cli") and p.get(name) is not None:
            args += [spec["cli"], "%.4f" % float(p[name])]
    for name, value in (c.get("environment") or {}).items():
        spec = space["environment"].get(name) or {}
        if spec.get("cli") and value is not None:
            args += [spec["cli"], spec.get("cli_format", "%.1f") % float(value)]
    return args


def fault_dict_for_sim(space: dict, c: dict, onset_s: float) -> dict:
    """Fault as run options (agent_config.json field names) — used by the synthetic simulator."""
    args = fault_cli_local(space, c, onset_s)
    get = lambda flag, d=None: float(args[args.index(flag) + 1]) if flag in args else d
    return dict(mode=c["fault"]["mode"], start=get("--fault-start"), duration=get("--fault-duration"),
                magnitude=get("--fault-magnitude", 0.05), on_s=get("--fault-on", 0.2), off_s=get("--fault-off", 0.2),
                level=get("--saturate-level", 1.0), ramp_s=get("--fault-ramp", 0.0))


def detect_route_events(ticks: list[dict], dt: float = 0.05, *, kappa_on: float = 1 / 60, kappa_off: float = 1 / 300,
                        min_curve_s: float = 1.0, min_straight_s: float = 3.0, t_min: float = 5.0,
                        event_index: int = 0, min_speed_mps: float = 2.0, straight_speed_frac: float = 0.6,
                        curve_speed_frac: float = 0.5, risk_events: dict | None = None) -> dict:
    """onset_event -> absolute time from a NO-FAULT baseline run (PROVISIONAL thresholds).

    Driven-path curvature kappa = yaw_rate / max(vx, 1) (steps.jsonl), 0.5 s moving average.
    Only ticks where the car is actually moving count (BUG-012): a stopped car has yaw_rate 0 and so reads
    as kappa 0 = "straight". v_ref = 90th percentile of the moving speed (cruise speed of this baseline);
    straight ticks need vx >= max(min_speed_mps, straight_speed_frac * v_ref), curve ticks need
    vx >= max(min_speed_mps, curve_speed_frac * v_ref) (kappa from yaw_rate/vx is noisy near standstill).
    The launch phase (before vx first reaches the straight speed) is skipped, as is t < t_min.
    curve_entry/apex/exit = start / |kappa| max / end of the event_index-th segment with |kappa| > kappa_on
    for >= min_curve_s; straight = middle of the first segment with |kappa| < kappa_off for >= min_straight_s.
    A stop ends a segment.

    onset-risk: the four events above are unchanged. `windows` adds [start, end] of the segment each event sits in
    (curve events: the curve, straight: the straight segment), and detect_risk_events adds peak_lateral,
    vehicle_hazard, junction_entry and lead_close (risk_events = their thresholds, see RISK_EVENT_DEFAULTS).
    """
    t = [r["t"] for r in ticks]
    vx = [float(r.get("vx") or 0.0) for r in ticks]
    k = [float(r.get("yaw_rate") or 0.0) / max(v, 1.0) for r, v in zip(ticks, vx)]
    k = J.moving_average(k, 0.5, dt)
    moving = sorted(v for v in vx if v > 0.5)
    v_ref = moving[int(0.9 * (len(moving) - 1))] if moving else 0.0
    v_s = max(min_speed_mps, straight_speed_frac * v_ref)
    v_c = max(min_speed_mps, curve_speed_frac * v_ref)
    t_launch = next((ti for ti, v in zip(t, vx) if v >= v_s), None)
    t0 = max(t_min, t_launch) if t_launch is not None else float("inf")
    cls: list[str | None] = []
    for ti, v, ki in zip(t, vx, k):
        if ti < t0:
            cls.append(None)
        elif abs(ki) > kappa_on and v >= v_c:
            cls.append("c")
        elif abs(ki) < kappa_off and v >= v_s:
            cls.append("s")
        else:
            cls.append(None)
    need_c, need_s = int(min_curve_s / dt), int(min_straight_s / dt)
    curves, straights = [], []
    i, n = 0, len(t)
    while i < n:
        c = cls[i]
        if c is None:
            i += 1; continue
        j = i
        while j < n and cls[j] == c:
            j += 1
        if c == "c" and j - i >= need_c:
            curves.append((i, j - 1))
        elif c == "s" and j - i >= need_s:
            straights.append((i, j - 1))
        i = j
    ev: dict[str, Any] = {"curve_entry": None, "curve_apex": None, "curve_exit": None, "straight": None,
                          "kappa_at": {}, "speed_at": {}, "n_curves": len(curves),
                          "method": "yaw_rate/vx, moving ticks only, PROVISIONAL thresholds", "kappa_on": kappa_on,
                          "v_ref_mps": v_ref, "min_straight_speed_mps": v_s, "min_curve_speed_mps": v_c,
                          "t_launch": t_launch, "t_end": t[-1] if t else None}
    ev["windows"] = {}
    if len(curves) > event_index:
        a, b = curves[event_index]
        apex = max(range(a, b + 1), key=lambda m: abs(k[m]))
        for name, idx in (("curve_entry", a), ("curve_apex", apex), ("curve_exit", b)):
            ev[name] = t[idx]; ev["kappa_at"][name] = k[idx]; ev["speed_at"][name] = vx[idx]
            ev["windows"][name] = [t[a], t[b]]
    if straights:
        a, b = straights[0]
        m = (a + b) // 2
        ev["straight"] = t[m]; ev["kappa_at"]["straight"] = k[m]; ev["speed_at"]["straight"] = vx[m]
        ev["windows"]["straight"] = [t[a], t[b]]
    detect_risk_events(ev, ticks, t, vx, k, dt, t0, min_speed_mps, **(risk_events or {}))
    return ev


# ---------------------------------------------------------------------------------------------- onset-risk events
CURVE_EVENTS = ("straight", "curve_entry", "curve_apex", "curve_exit")
RISK_EVENTS = ("peak_lateral", "vehicle_hazard", "junction_entry", "lead_close")
ALL_EVENTS = CURVE_EVENTS + RISK_EVENTS

# PROVISIONAL thresholds (paired_runs.yaml event_detection.risk_events overrides any of them)
RISK_EVENT_DEFAULTS = {
    "tail_s": 6.0,               # an event later than t_end - tail_s is ignored (5 s V-03 window + max +1 s offset)
    "smooth_s": 0.5,             # centred moving average for the lateral demand
    "min_peak_lat_mps2": 0.5,    # peak_lateral: no event when the smoothed demand never reaches this (straight route)
    "peak_window_frac": 0.5,     # peak_lateral window: contiguous ticks around the peak with demand >= frac * peak
    "hazard_min_on_s": 0.5,      # vehicle_hazard: flag on for at least this long (1-tick blips are skipped)
    "hazard_gap_s": 0.1,         # ... gaps up to this long inside an on-segment are bridged
    "hazard_pick": "first",      # first | longest qualifying on-segment
    "junction_min_on_s": 0.25,   # junction_entry: inside the junction for at least this long
    "lead_headway_s": 1.5,       # lead_close: time headway lead_distance_m / vx below this = close
    "lead_ttc_s": None,          # ... optionally also close when lead_ttc_s below this (None = headway only)
    "lead_min_on_s": 0.3,        # ... close for at least this long
}


def _centred_ma(values: list[float], window_s: float, dt: float) -> list[float]:
    h = max(0, int(round(window_s / dt)) // 2)
    n, out = len(values), []
    pre = [0.0]
    for v in values:
        pre.append(pre[-1] + v)
    for i in range(n):
        a, b = max(0, i - h), min(n, i + h + 1)
        out.append((pre[b] - pre[a]) / (b - a))
    return out


def _on_segments(flags: list[bool], min_len: int, max_gap: int = 0) -> list[tuple[int, int]]:
    """(first, last) index of runs of True at least min_len ticks long; False gaps <= max_gap ticks are bridged."""
    segs: list[list[int]] = []
    for i, f in enumerate(flags):
        if not f:
            continue
        if segs and i - segs[-1][1] - 1 <= max_gap:
            segs[-1][1] = i
        else:
            segs.append([i, i])
    return [(a, b) for a, b in segs if b - a + 1 >= min_len]


def _flag(v: Any) -> bool | None:
    if v is None:
        return None
    if isinstance(v, str):
        return v.strip().lower() in ("1", "true", "yes")
    return bool(v)


def _num(v: Any) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None
    return float(v)


def detect_risk_events(ev: dict, ticks: list[dict], t: list[float], vx: list[float], k: list[float], dt: float,
                       t0: float, min_speed_mps: float, **cfg) -> dict:
    """onset-risk: add peak_lateral / vehicle_hazard / junction_entry / lead_close to `ev` (in place) from the same
    NO-FAULT baseline ticks. Each is None when not detected (old logs without the field: None -> G-01 like any
    undetected event). Eligible ticks: t >= t0 (t_min and launch skipped, as for the curve events), vx >= min_speed_mps
    and t <= t_end - tail_s. Per event: time, kappa_at / speed_at (so the nominal v^2|kappa| check works) and
    windows[name] = [start, end].

      peak_lateral   argmax of the lateral demand |vx * yaw_rate| (= v^2 |kappa|, steps.jsonl; available in every
                     log), centred smooth_s moving average, over eligible ticks; needs >= min_peak_lat_mps2. Covers the
                     sharpest curve AND lane changes / avoidance (both show as yaw rate). Window = contiguous ticks
                     around the peak with demand >= peak_window_frac * peak.
      vehicle_hazard start of the first (hazard_pick: longest) on-segment of PDM-Lite's vehicle_hazard flag
                     (agent_controls.jsonl, ctrl_vehicle_hazard) lasting >= hazard_min_on_s, gaps <= hazard_gap_s
                     bridged, starting on an eligible tick. Window = the on-segment.
      junction_entry first false -> true transition of the junction flag (ctrl_junction) on an eligible tick, inside
                     for >= junction_min_on_s; a run that starts in a junction has no transition there. Window = until
                     the junction is left.
      lead_close     needs the onset-risk lead logging (monitor_probe.jsonl lead_distance_m). Close = time headway
                     lead_distance_m / vx < lead_headway_s (or lead_ttc_s < lead_ttc_s if set) for >= lead_min_on_s;
                     event = the minimum-headway tick of the first close segment. Window = the close segment.
    """
    c = dict(RISK_EVENT_DEFAULTS)
    c.update({key: v for key, v in cfg.items() if key in RISK_EVENT_DEFAULTS})
    n = len(t)
    t_end = t[-1] if t else None
    ev.setdefault("windows", {})
    ev.setdefault("kappa_at", {})
    ev.setdefault("speed_at", {})
    for name in RISK_EVENTS:
        ev[name] = None
    ev["risk_events"] = {"thresholds": c, "detail": {}}
    if not n:
        return ev
    t_last = t_end - float(c["tail_s"])
    elig = [t0 <= ti <= t_last and v >= min_speed_mps for ti, v in zip(t, vx)]

    yaw = [float(r.get("yaw_rate") or 0.0) for r in ticks]
    kc = _centred_ma([w / max(v, 1.0) for v, w in zip(vx, yaw)], float(c["smooth_s"]), dt)   # no trailing lag

    def put(name: str, idx: int, a: int, b: int, **detail):   # kappa_at: centred curvature at the event
        ev[name] = t[idx]
        ev["kappa_at"][name] = kc[idx]
        ev["speed_at"][name] = vx[idx]
        ev["windows"][name] = [t[a], t[b]]
        ev["risk_events"]["detail"][name] = {key: (round(v, 4) if isinstance(v, float) else v) for key, v in detail.items()}

    # peak_lateral
    demand = _centred_ma([abs(v * w) for v, w in zip(vx, yaw)], float(c["smooth_s"]), dt)
    cand = [i for i in range(n) if elig[i]]
    if cand:
        i_pk = max(cand, key=lambda i: (demand[i], -i))
        pk = demand[i_pk]
        lo_p = hi_p = i_pk                 # a flat top (constant-radius curve): take the middle of the plateau
        while lo_p - 1 >= 0 and elig[lo_p - 1] and demand[lo_p - 1] >= pk - 1e-6:
            lo_p -= 1
        while hi_p + 1 < n and elig[hi_p + 1] and demand[hi_p + 1] >= pk - 1e-6:
            hi_p += 1
        i_pk = (lo_p + hi_p) // 2
        if pk >= float(c["min_peak_lat_mps2"]):
            lo_v = float(c["peak_window_frac"]) * pk
            a = i_pk
            while a - 1 >= 0 and demand[a - 1] >= lo_v:
                a -= 1
            b = i_pk
            while b + 1 < n and demand[b + 1] >= lo_v:
                b += 1
            st = [_num(r.get("ctrl_steer")) for r in ticks]
            rate = None
            if st[i_pk] is not None and i_pk > 0 and st[i_pk - 1] is not None:
                rate = abs(st[i_pk] - st[i_pk - 1]) / dt
            put("peak_lateral", i_pk, a, b, lat_demand_mps2=pk, steer_rate_per_s=rate)

    # vehicle_hazard
    hz = [_flag(r.get("ctrl_vehicle_hazard")) for r in ticks]
    if any(h is not None for h in hz):
        segs = _on_segments([bool(h) for h in hz], max(1, int(round(float(c["hazard_min_on_s"]) / dt))),
                            int(round(float(c["hazard_gap_s"]) / dt)))
        segs = [(a, b) for a, b in segs if elig[a]]
        if segs:
            a, b = (max(segs, key=lambda s_: (s_[1] - s_[0], -s_[0])) if c["hazard_pick"] == "longest" else segs[0])
            put("vehicle_hazard", a, a, b, on_s=t[b] - t[a] + dt, n_segments=len(segs))

    # junction_entry
    jn = [_flag(r.get("ctrl_junction")) for r in ticks]
    if any(j is not None for j in jn):
        need = max(1, int(round(float(c["junction_min_on_s"]) / dt)))
        for i in range(1, n):
            if jn[i] and jn[i - 1] is False and elig[i]:
                b = i
                while b + 1 < n and jn[b + 1]:
                    b += 1
                if b - i + 1 >= need:
                    put("junction_entry", i, i, b, inside_s=t[b] - t[i] + dt)
                    break

    # lead_close
    gap = [_num(r.get("lead_distance_m")) for r in ticks]
    if any(g is not None for g in gap):
        ttc = [_num(r.get("lead_ttc_s")) for r in ticks]
        hw = [None if g is None or v < min_speed_mps else g / v for g, v in zip(gap, vx)]
        lim_ttc = c["lead_ttc_s"]
        close = [elig[i] and ((hw[i] is not None and hw[i] < float(c["lead_headway_s"]))
                              or (lim_ttc is not None and ttc[i] is not None and ttc[i] < float(lim_ttc)))
                 for i in range(n)]
        segs = _on_segments(close, max(1, int(round(float(c["lead_min_on_s"]) / dt))))
        if segs:
            a, b = segs[0]
            i_min = min(range(a, b + 1), key=lambda i: (hw[i] if hw[i] is not None else float("inf"), i))
            put("lead_close", i_min, a, b, lead_distance_m=gap[i_min], time_headway_s=hw[i_min],
                lead_ttc_s=ttc[i_min], lead_rel_speed_mps=_num(ticks[i_min].get("lead_rel_speed_mps")))
    return ev


def onset_window_cfg(space: dict | None) -> dict:
    """fault_timing.onset_window of the scenario space: {policy: reject | clamp | off, pre_s, apply_to}."""
    w = ((space or {}).get("fault_timing") or {}).get("onset_window") or {}
    return {"policy": str(w.get("policy", "off")), "pre_s": float(w.get("pre_s", 0.5)),
            "apply_to": list(w.get("apply_to") or [])}


def onset_window_bounds(c: dict, route_events: dict | None, space: dict | None) -> tuple[float, float] | None:
    """[window start - pre_s, window end] the onset must fall in, or None when the check does not apply (policy off,
    event not in apply_to, or the baseline has no window for it: old cached events)."""
    w = onset_window_cfg(space)
    if w["policy"] == "off" or c.get("onset_event") not in w["apply_to"]:
        return None
    win = ((route_events or {}).get("windows") or {}).get(c.get("onset_event"))
    if not win:
        return None
    return float(win[0]) - w["pre_s"], float(win[1])


def onset_window_problem(space: dict | None, c: dict, route_events: dict | None) -> str | None:
    """policy reject: a problem string when the planned onset (event time + offset) leaves the event window."""
    if onset_window_cfg(space)["policy"] != "reject" or not route_events:
        return None
    b = onset_window_bounds(c, route_events, space)
    t = route_events.get(c.get("onset_event"))
    if b is None or t is None:
        return None
    on = max(0.5, float(t) + float(c["onset_offset_s"]))
    if b[0] - 1e-9 <= on <= b[1] + 1e-9:
        return None
    return (f"onset {on:.2f} s outside the {c['onset_event']} window [{b[0]:.2f}, {b[1]:.2f}] s "
            f"(event {float(t):.2f} s, offset {float(c['onset_offset_s']):+.2f} s)")
