"""SYNTHETIC run-folder generator for --mock mode (no CARLA). NOT MEASURED DATA.

Writes the same file layout as sim-eval's PDM agent (integration/pdm_agent.py, monitor_logs.py,
benchmark_recording.py) so that 09 monitor / 10 video explainer can be exercised end to end:
  agent_controls.jsonl, steps.jsonl, behavior.jsonl, monitor_probe.jsonl, collisions.json,
  summary.json, agent_config.json, manifest.json, results.json, evaluation_events.json,
  front_frames.jsonl + front.mp4 (tiny top-down rendering, only if ffmpeg is available)

The vehicle model is a kinematic error model (e_y' = v sin e_psi, e_psi' = v tan(delta)/L - v kappa)
with a linear "MPC" (self-limited to 60 deg/s like mpc.py steer_rate_lim_dps), the av_stack supervisor rules
(SUPERVISOR_PROFILES below = av_stack integration/supervised_lateral.py: tight 0.6 m / 0.35 rad held 0.15 s + MPC
command rate > 90 deg/s, legacy 1.0 m / 0.6 rad held 0.25 s without a rate check; solver_failure same tick, latched)
and an "LQR" with angle clip + 90 deg/s rate limit. Gains, route
shapes and the collision rule are invented so that both recoveries and failures occur. Every file
carries synthetic_fixture: true.
"""
from __future__ import annotations

import json
import math
import random
import shutil
import subprocess
from pathlib import Path
from typing import Any

import numpy as np

DT = 0.05
WHEELBASE = 2.9
MAX_STEER = 0.70           # rad, synthetic
HALF_W, HALF_L, LANE_W = 0.93, 2.4, 3.5
COLLISION_OFFSET_M = 3.2   # synthetic: |offset| beyond this = hit roadside object
GRIP_MU = 0.9              # synthetic tyre: a_lat <= GRIP_MU * tire_friction_scale * g (integration3)
# onset-risk (SYNTHETIC log fields only, the dynamics do not see them): a lead car starts LEAD_S0_M ahead at
# LEAD_SPEED_FRAC * max speed; the ego does not follow it (no car-following model), so the gap closes and the lead is
# dropped once the gap reaches 0. vehicle_hazard = headway < HAZARD_HEADWAY_S, junction = |kappa| >= JUNCTION_KAPPA.
LEAD_S0_M, LEAD_SPEED_FRAC, LEAD_RANGE_M, HAZARD_HEADWAY_S, JUNCTION_KAPPA = 80.0, 0.5, 50.0, 2.0, 1 / 30


def synthetic_lead(t: float, s: float, v: float, v_cap: float) -> dict:
    """SYNTHETIC lead_* fields (same names as av_stack monitor_logs.py lead logging)."""
    v_lead = LEAD_SPEED_FRAC * v_cap
    gap = LEAD_S0_M + v_lead * t - s - 2 * HALF_L
    if not 0.0 < gap <= LEAD_RANGE_M:
        return dict(lead_distance_m=None, lead_rel_speed_mps=None, lead_ttc_s=None)
    rel = v_lead - v
    return dict(lead_distance_m=round(gap, 3), lead_rel_speed_mps=round(rel, 3),
                lead_ttc_s=round(gap / -rel, 3) if -rel > 0.1 else None)

# same numbers as av_stack integration/supervised_lateral.py SUPERVISOR_PROFILES (tests/test_integration3_supervisor.py
# checks they match): e_y_m, e_psi_rad, hold_s, max_steer_rate_dps (None = no rate check)
SUPERVISOR_PROFILES = {"tight": dict(e_y_m=0.6, e_psi_rad=0.35, hold_s=0.15, max_steer_rate_dps=90.0),
                       "legacy": dict(e_y_m=1.0, e_psi_rad=0.6, hold_s=0.25, max_steer_rate_dps=None)}
MPC_RATE_LIMIT_DPS = 60.0  # mpc.py MPCConfig.steer_rate_lim_dps
DEADLINE_MS = DT * 1000.0  # supervised_lateral.py MPCSupervisor(deadline_ms=dt * 1000)


def nominal_elapsed_ms(t: float) -> float:
    """SYNTHETIC wall-clock MPC solve time (always far below the deadline: no incidental deadline misses)."""
    return 8.0 + 2.0 * math.sin(t)


def overrun_periods(overrun_ms: float, dt_s: float = DT) -> int:
    """compute_overrun: same as av_stack fault_injection.overrun_periods, n = ceil(overrun_ms / period_ms)."""
    return max(1, math.ceil(round(overrun_ms / (dt_s * 1000.0), 9)))

# synthetic route curvature profiles: list of (length_m, curvature_1pm)
ROUTES = {
    "bench2drive:26956": [(90, 0.0), (22, -1 / 14), (120, 0.0), (30, 1 / 30), (120, 0.0)],
    "bench2drive:28035": [(70, 0.0), (18, 1 / 10), (150, 0.0), (25, -1 / 20), (100, 0.0)],
    "town10_long": [(120, 0.0), (35, 1 / 25), (80, 0.0), (35, -1 / 25), (73, 0.0)],
    "town04_highway": [(300, 0.0), (200, 1 / 250), (300, 0.0), (200, -1 / 300), (400, 0.0)],
    # rough shapes from the 2026-10-28 CARLA 30 km/h baselines (curve timing / |kappa| only, SYNTHETIC)
    "bench2drive:24206": [(30, 0.0), (25, 1 / 45), (180, 0.0)],
    "bench2drive:28048": [(200, 0.0), (20, 1 / 15), (60, 0.0)],
    "bench2drive:28154": [(120, 0.0), (25, -1 / 40), (10, 0.0)],
}


def kappa_at(route: str, s: float) -> float:
    acc = 0.0
    for length, k in ROUTES.get(route, ROUTES["town10_long"]):
        if s < acc + length:
            return k
        acc += length
    return 0.0


def route_length(route: str) -> float:
    return float(sum(length for length, _ in ROUTES.get(route, ROUTES["town10_long"])))


def _gains(v: float, wn: float, zeta: float) -> tuple[float, float]:
    v = max(v, 2.0)
    return wn * wn * WHEELBASE / (v * v), 2 * zeta * wn * WHEELBASE / v


def simulate(route: str, max_speed_kmh: float, fault: dict[str, Any] | None, seed: int = 17,
             stop_after_fault_s: float | None = None, max_time_s: float = 120.0,
             supervised: bool = True, tire_friction_scale: float = 1.0, supervisor: str = "tight") -> dict[str, Any]:
    """Return per-tick arrays + events. fault = {mode, start, duration, magnitude, on_s, off_s, level, ramp_s} or None.
    supervised=False is the no-reaction run (`--controller mpc_unprotected`): the MPC keeps steering (SR1 FTTI).
    tire_friction_scale (integration3, SYNTHETIC): the achievable lateral acceleration is capped at
    GRIP_MU * scale * g; beyond it the car understeers (yaw rate follows the cap, not the steering).
    supervisor: 'tight' (default, = run_benchmark.py --supervisor default) | 'legacy' (SUPERVISOR_PROFILES)."""
    sup = SUPERVISOR_PROFILES[supervisor]
    mpc_lim = math.radians(MPC_RATE_LIMIT_DPS) * DT
    u_mpc = None      # the MPC's own (rate-limited) command before the fault injector
    u_prev = None     # last MPC output the supervisor saw (after the injector)
    rng = random.Random(hash((route, round(max_speed_kmh, 3), seed)) & 0xFFFFFFFF)
    v_cap = max_speed_kmh / 3.6
    s = 0.0; v = 0.0; e_y = 0.0; e_psi = 0.0; delta = 0.0
    active = "mpc"; reason = None; switched_at = None; switch_count = 0; bad_since = None
    history: list[float] = []
    rows = []
    collisions = []
    t = 0.0
    mode = (fault or {}).get("mode", "none")
    start = (fault or {}).get("start", 1e9)
    duration = (fault or {}).get("duration", 0.0)
    mag = (fault or {}).get("magnitude", 0.0)
    end_s = route_length(route)
    # compute_overrun (same model as av_stack fault_injection.py): n periods per solve; every n-th tick delivers
    # the command computed n - 1 ticks earlier, the ticks between hold the last delivered command
    over_n = overrun_periods(float(mag)) if mode == "compute_overrun" and mag else 1
    over_k = 0; over_delivered = None; u_last_clean = None
    while t < max_time_s and s < end_s - 1.0:
        if stop_after_fault_s is not None and mode != "none" and t >= start + stop_after_fault_s:
            break
        k = kappa_at(route, s + max(v, 1.0) * 1.0)  # PDM looks ~1 s ahead for speed
        v_target = min(v_cap, math.sqrt(4.0 / abs(k)) if abs(k) > 1e-6 else v_cap)
        v += max(-3.0, min(1.5, (v_target - v) / 1.0)) * DT
        v = max(v, 0.0)
        kappa = kappa_at(route, s)
        delta_ref = math.atan(WHEELBASE * kappa)
        fault_on = mode != "none" and start <= t < start + duration
        status = "ok"
        elapsed_ms = nominal_elapsed_ms(t)
        overrun_ms = None
        if active == "mpc":
            a, b = _gains(v, 1.2, 0.9)
            u_lin = delta_ref - (a * e_y + b * e_psi)
            # integration3 #8: the MPC limits its own command rate (mpc.py), so a healthy command never jumps
            u = u_lin if u_mpc is None else max(u_mpc - mpc_lim, min(u_mpc + mpc_lim, u_lin))
            u = max(-MAX_STEER, min(MAX_STEER, u))
            u_mpc = u
            history.append(u)
            reported = (e_y, e_psi)
            ok = True
            if fault_on:
                if mode == "solver_fail":
                    ok = False
                elif mode == "stale":
                    # integration3: the repeated message (same stamp/sequence) is caught by stale_sequence at once
                    # (av_stack supervised_lateral.py); without a supervisor the last command is held
                    ok = False
                elif mode == "bias":
                    u += mag
                elif mode == "drift":
                    u += mag * (t - start)
                elif mode == "intermittent_bias":
                    on, off = fault.get("on_s", 0.2), fault.get("off_s", 0.2)
                    if round(t - start, 6) % (on + off) < on - 1e-9:
                        u += mag
                elif mode == "saturate":
                    # integration3: level = fraction of the limit, ramp_s = linear blend from the MPC command
                    target = math.copysign(float(fault.get("level", 1.0) or 1.0) * MAX_STEER, mag)
                    ramp = float(fault.get("ramp_s", 0.0) or 0.0)
                    frac = 1.0 if ramp <= 0 else min(1.0, max(0.0, round(t - start, 6) / ramp))
                    u = u + frac * (target - u)
                elif mode == "output_delay":
                    u = history[max(0, len(history) - 1 - int(round(mag)))]
                elif mode == "compute_overrun":
                    overrun_ms = float(mag)
                    elapsed_ms = max(elapsed_ms, overrun_ms)
                    if over_n >= 2:
                        if over_k % over_n == over_n - 1:
                            u = history[max(0, len(history) - over_n)]
                            over_delivered = u
                        else:
                            u = over_delivered if over_delivered is not None else (u_last_clean if u_last_clean is not None else u)
                    over_k += 1
            else:
                u_last_clean = u
                over_k, over_delivered = 0, None
            if not supervised:
                if ok:  # no supervisor: the (faulty) MPC command is applied; a failed solve holds the last command
                    lim = math.radians(60.0) * DT
                    delta = max(delta - lim, min(delta + lim, max(-MAX_STEER, min(MAX_STEER, u))))
            else:
                rate_dps = sup["max_steer_rate_dps"]
                if not ok:
                    reason = "stale_sequence" if mode == "stale" else "solver_failure"
                elif elapsed_ms > DEADLINE_MS:
                    reason = "deadline_miss"      # av_stack MPCSupervisor.inspect: checked before the stale / rate checks
                elif rate_dps is not None and u_prev is not None and abs(u - u_prev) > math.radians(rate_dps) * DT + 1e-9:
                    reason = "steer_rate_exceeded"   # av_stack MPCSupervisor.inspect: a jump the MPC cannot produce
                elif abs(reported[0]) > sup["e_y_m"] or abs(reported[1]) > sup["e_psi_rad"]:
                    bad_since = t if bad_since is None else bad_since
                    if t - bad_since >= sup["hold_s"] - 1e-9:
                        reason = "tracking_divergence"
                else:
                    bad_since = None
                if ok:
                    u_prev = u
                if reason is not None:
                    active, switched_at, switch_count = "lqr", round(t, 4), 1
                else:
                    lim = math.radians(60.0) * DT
                    delta = max(delta - lim, min(delta + lim, max(-MAX_STEER, min(MAX_STEER, u))))
        if active == "lqr":
            a, b = _gains(v, 1.6, 0.75)
            u = delta_ref - (a * e_y + b * e_psi)
            u = max(-MAX_STEER, min(MAX_STEER, u))
            lim = math.radians(90.0) * DT
            delta = max(delta - lim, min(delta + lim, u))
            status = "lqr"
        psi_dot = v * math.tan(delta) / WHEELBASE
        a_grip = GRIP_MU * float(tire_friction_scale) * 9.81
        if v > 0.5 and abs(v * psi_dot) > a_grip:   # SYNTHETIC understeer at the friction limit
            psi_dot = math.copysign(a_grip / v, psi_dot)
        e_psi_dot = psi_dot - v * kappa
        rows.append(dict(t=round(t, 4), s=s, v=v, e_y=e_y, e_psi=e_psi, delta=delta, kappa=kappa,
                         yaw_rate=psi_dot, ay=v * psi_dot + rng.gauss(0, 0.05), active=active,
                         reason=reason, switched_at=switched_at, switch_count=switch_count,
                         fault_on=fault_on, status=status, elapsed_ms=elapsed_ms, overrun_ms=overrun_ms))
        if abs(e_y) > COLLISION_OFFSET_M and not collisions:
            collisions.append(dict(t=round(t, 4), other="static.prop.synthetic_roadside"))
        e_y += v * math.sin(e_psi) * DT + rng.gauss(0, 0.003)
        e_psi += e_psi_dot * DT + rng.gauss(0, 0.0015)
        e_psi = (e_psi + math.pi) % (2 * math.pi) - math.pi
        s += v * math.cos(e_psi) * DT
        t += DT
        if collisions and t > collisions[0]["t"] + 1.0:
            break  # synthetic: run ends shortly after a collision
    return dict(rows=rows, collisions=collisions)


def _render_frames(rows: list[dict], width: int = 320, height: int = 180):
    """Tiny synthetic top-down view: lane lines, car box shifted by e_y and tilted by e_psi."""
    px_per_m = 22.0
    cx = width // 2
    for r in rows:
        img = np.full((height, width, 3), 60, np.uint8)
        for side in (-1, 1):
            x = int(cx + side * LANE_W / 2 * px_per_m)
            img[:, max(0, x - 1):x + 2] = 230
        for side in (-3, 3):  # neighbouring lane edge (dashed)
            x = int(cx + side * LANE_W / 2 * px_per_m)
            if 0 <= x < width:
                img[(np.arange(height) // 10) % 2 == 0, max(0, x - 1):x + 1] = 150
        color = (40, 200, 40) if r["active"] == "mpc" else (240, 150, 0)
        car_x = cx - r["e_y"] * px_per_m          # left offset (+) drawn to the left
        for dy in range(int(-HALF_L * px_per_m), int(HALF_L * px_per_m)):
            y = height // 2 + dy
            x0 = int(car_x + dy * math.tan(r["e_psi"]) - HALF_W * px_per_m)
            x1 = int(car_x + dy * math.tan(r["e_psi"]) + HALF_W * px_per_m)
            if 0 <= y < height:
                img[y, max(0, x0):max(0, min(width, x1))] = color
        img[:6, :] = (200, 0, 200)  # magenta band = synthetic marker
        yield img


def _ffmpeg() -> str | None:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg  # type: ignore
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def write_run_folder(out: Path, *, route: str, max_speed_kmh: float, fault: dict[str, Any] | None,
                     seed: int = 17, stop_after_fault_s: float | None = None, record_front: bool = True,
                     controller: str = "supervised", tire_friction_scale: float = 1.0, supervisor: str = "tight") -> Path:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    sim = simulate(route, max_speed_kmh, fault, seed, stop_after_fault_s, supervised=controller == "supervised",
                   tire_friction_scale=tire_friction_scale, supervisor=supervisor)
    rows = sim["rows"]
    f = fault or {"mode": "none", "start": 20.0, "duration": 5.0, "magnitude": 0.05}
    marker = {"synthetic_fixture": True, "generator": "engine/fixtures/synthetic_sim.py"}
    config = dict(model=None, planner="pdm", record_front=record_front, controller=controller,
                  mpc_fault=f["mode"], fault_start=f["start"], fault_duration=f["duration"],
                  fault_magnitude=f["magnitude"], fault_on_s=f.get("on_s", 0.2), fault_off_s=f.get("off_s", 0.2),
                  fault_level=f.get("level", 1.0), fault_ramp_s=f.get("ramp_s", 0.0),
                  stop_after_fault=stop_after_fault_s, max_speed_kmh=max_speed_kmh, dt=DT, out=str(out),
                  tire_friction_scale=tire_friction_scale, supervisor=supervisor,
                  tire_friction=dict(scale=tire_friction_scale, applied=True, synthetic=True),
                  geometry=dict(max_steer_rad=MAX_STEER, lf=1.35, lr=1.55), **marker)
    (out / "agent_config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    town = {"bench2drive:26956": "Town05", "bench2drive:28035": "Town01", "bench2drive:24206": "Town03",
            "bench2drive:28048": "Town02", "bench2drive:28154": "Town10HD"}.get(route, route)
    (out / "manifest.json").write_text(json.dumps(dict(route_id=route, town=town, planner="pdm",
                                                       controller=controller, seed=seed, **marker), indent=2))
    with (out / "agent_controls.jsonl").open("w") as ac, (out / "steps.jsonl").open("w") as st, \
            (out / "behavior.jsonl").open("w") as be, (out / "monitor_probe.jsonl").open("w") as mp:
        for r in rows:
            steer = max(-1.0, min(1.0, -r["delta"] / MAX_STEER))
            lead = synthetic_lead(r["t"], r["s"], r["v"], max_speed_kmh / 3.6)
            hazard = lead["lead_distance_m"] is not None and r["v"] > 0.5 and lead["lead_distance_m"] / r["v"] < HAZARD_HEADWAY_S
            ac.write(json.dumps(dict(t=r["t"], steer=steer, throttle=0.3, brake=0.0, measured_speed=r["v"],
                                     planner="PDM-Lite", source=r["active"], tracking_error=r["e_y"],
                                     heading_error=r["e_psi"], lateral_status=r["status"],
                                     fault_injected=r["fault_on"], safe_stop=False, fault_mode=f["mode"],
                                     fault_magnitude=f["magnitude"], active_controller=r["active"],
                                     supervisor_reason=r["reason"], switched_at_s=r["switched_at"],
                                     switch_count=r["switch_count"], primary_status="ok",
                                     primary_elapsed_ms=r["elapsed_ms"], overrun_injected_ms=r["overrun_ms"],
                                     vehicle_hazard=bool(hazard), walker_hazard=False, traffic_light_hazard=False,
                                     junction=abs(r["kappa"]) >= JUNCTION_KAPPA)) + "\n")
            st.write(json.dumps(dict(t=r["t"], vx=r["v"], vy=0.0, yaw_rate=r["yaw_rate"],
                                     e_y_lane=r["e_y"], e_psi=r["e_psi"])) + "\n")
            be.write(json.dumps(dict(t=r["t"], active_controller=r["active"], supervisor_reason=r["reason"],
                                     fault_injected=r["fault_on"])) + "\n")
            mp.write(json.dumps(dict(t=r["t"], lane_offset_m=r["e_y"], lane_heading_err_rad=r["e_psi"],
                                     lane_width_m=LANE_W, intended_lane=[1, -1], map_lane_now=[1, -1],
                                     ay_mps2=r["ay"], bbox_half_length_m=HALF_L, bbox_half_width_m=HALF_W,
                                     fault_effective=None, **lead)) + "\n")
    (out / "collisions.json").write_text(json.dumps(sim["collisions"]))
    (out / "summary.json").write_text(json.dumps(dict(
        supervisor=dict(safe_stop=False),
        meta=dict(planner="PDM-Lite", controller=controller, fault_mode=f["mode"],
                  fault_start=f["start"], fault_magnitude=f["magnitude"], **marker)), indent=2))
    (out / "evaluation_events.json").write_text("[]")
    (out / "results.json").write_text(json.dumps(dict(synthetic_fixture=True, note="no Bench2Drive scoring in mock")))
    if record_front:
        exe = _ffmpeg()
        if exe is not None:
            with (out / "front_frames.jsonl").open("w") as ff:
                for i, r in enumerate(rows):
                    ff.write(json.dumps(dict(sensor_frame=1000 + i, t=r["t"], speed=r["v"])) + "\n")
            proc = subprocess.Popen([exe, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                                     "-s", "320x180", "-r", "20", "-i", "-", "-c:v", "libx264", "-preset",
                                     "ultrafast", "-pix_fmt", "yuv420p", str(out / "front.mp4")],
                                    stdin=subprocess.PIPE)
            assert proc.stdin is not None
            for img in _render_frames(rows):
                proc.stdin.write(img.tobytes())
            proc.stdin.close()
            proc.wait()
    return out
