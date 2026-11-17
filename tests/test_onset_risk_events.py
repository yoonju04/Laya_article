"""onset-risk: peak_lateral / vehicle_hazard / junction_entry / lead_close onset events (engine/scenarios.py
detect_risk_events), the onset-inside-window check, gate acceptance and backward compatibility. Synthetic tick lists."""
import copy
import random

import pytest

from engine import scenarios as SC
from engine.config import load_yaml, resolve_scenario_space

DT = 0.05
ROUTES = ["bench2drive:28035", "town10_long", "bench2drive:24206", "bench2drive:28048", "bench2drive:28154"]
POOL = ["F-01", "F-02", "F-03", "F-04", "F-05", "F-06", "F-07"]


@pytest.fixture(scope="module")
def space():
    return load_yaml(resolve_scenario_space(False)[0])


def ticks(T=60.0, vx=8.0, yaw=None, **fields):
    """t, vx, yaw_rate (+ ctrl_* / lead_* fields as functions of t)."""
    out = []
    for i in range(int(round(T / DT))):
        t = round(i * DT, 4)
        r = {"t": t, "vx": vx(t) if callable(vx) else vx, "yaw_rate": yaw(t) if yaw else 0.0}
        for k, f in fields.items():
            r[k] = f(t)
        out.append(r)
    return out


def two_curves(t):
    if 15 <= t < 18:
        return 0.2            # kappa 0.025 at 8 m/s, demand 1.6 m/s^2
    if 30 <= t < 33:
        return 0.5            # kappa 0.0625, demand 4.0 m/s^2: the sharper one, second on the route
    return 0.0


def test_peak_lateral_finds_the_sharpest_curve_not_the_first():
    ev = SC.detect_route_events(ticks(yaw=two_curves), DT)
    assert 15.0 <= ev["curve_entry"] < 15.5 and ev["n_curves"] == 2     # curve events still use the FIRST curve
    assert 31.0 <= ev["peak_lateral"] <= 32.0          # middle of the flat top of the sharper curve
    w = ev["windows"]["peak_lateral"]
    assert 29.5 <= w[0] <= 30.5 and 32.5 <= w[1] <= 33.5
    assert ev["speed_at"]["peak_lateral"] == 8.0 and abs(ev["kappa_at"]["peak_lateral"]) > 0.05
    assert ev["risk_events"]["detail"]["peak_lateral"]["lat_demand_mps2"] == pytest.approx(4.0, abs=0.01)


def test_peak_lateral_catches_a_lane_change_on_a_straight_road():
    def lane_change(t):        # +/-0.15 rad/s for 0.7 s each: too short to be a curve (min_curve_s 1.0)
        return 0.15 if 20 <= t < 20.7 else (-0.15 if 20.7 <= t < 21.4 else 0.0)
    ev = SC.detect_route_events(ticks(yaw=lane_change), DT)
    assert ev["curve_entry"] is None and ev["n_curves"] == 0
    assert 20.0 <= ev["peak_lateral"] <= 21.4


def test_peak_lateral_none_on_a_straight_route():
    ev = SC.detect_route_events(ticks(), DT)
    assert ev["peak_lateral"] is None and "peak_lateral" not in ev["windows"]


def test_vehicle_hazard_skips_blips_and_takes_the_first_sustained_segment():
    def hz(t):
        return (8.0 <= t < 8.05          # 1-tick blip
                or 10.0 <= t < 10.3      # 0.3 s < hazard_min_on_s
                or 14.0 <= t < 14.4 or 14.45 <= t < 15.2   # 1-tick gap bridged -> 1.2 s
                or 25.0 <= t < 28.0)     # longest
    ev = SC.detect_route_events(ticks(ctrl_vehicle_hazard=hz), DT)
    assert ev["vehicle_hazard"] == pytest.approx(14.0)
    assert ev["windows"]["vehicle_hazard"] == pytest.approx([14.0, 15.15])
    ev2 = SC.detect_route_events(ticks(ctrl_vehicle_hazard=hz), DT, risk_events={"hazard_pick": "longest"})
    assert ev2["vehicle_hazard"] == pytest.approx(25.0)


def test_vehicle_hazard_needs_the_car_moving_after_t_min():
    def hz(t):
        return 2.0 <= t < 4.0            # before t_min 5 s
    assert SC.detect_route_events(ticks(ctrl_vehicle_hazard=hz), DT)["vehicle_hazard"] is None
    stopped = ticks(vx=lambda t: 0.0 if 12 <= t < 20 else 8.0, ctrl_vehicle_hazard=lambda t: 12 <= t < 20)
    assert SC.detect_route_events(stopped, DT)["vehicle_hazard"] is None   # started while standing


def test_junction_entry_skips_start_in_junction_and_blips():
    def jn(t):
        return t < 9.0 or 12.0 <= t < 12.1 or 20.0 <= t < 24.0
    ev = SC.detect_route_events(ticks(ctrl_junction=jn), DT)
    assert ev["junction_entry"] == pytest.approx(20.0)
    assert ev["windows"]["junction_entry"] == pytest.approx([20.0, 23.95])


def test_lead_close_is_the_minimum_headway_of_the_first_close_segment():
    def gap(t):                          # no lead before 10 s, then closes to 4 m at t = 25 s and opens again
        return None if t < 10 else 4.0 + abs(t - 25.0) * 2.4
    ev = SC.detect_route_events(ticks(lead_distance_m=gap, lead_ttc_s=lambda t: None,
                                      lead_rel_speed_mps=lambda t: -2.4 if t < 25 else 2.4), DT)
    assert ev["lead_close"] == pytest.approx(25.0)
    a, b = ev["windows"]["lead_close"]     # headway < 1.5 s at 8 m/s <=> gap < 12 m <=> |t - 25| < 3.33
    assert a == pytest.approx(21.7, abs=0.06) and b == pytest.approx(28.3, abs=0.06)
    d = ev["risk_events"]["detail"]["lead_close"]
    assert d["lead_distance_m"] == pytest.approx(4.0) and d["time_headway_s"] == pytest.approx(0.5)


def test_lead_close_none_when_the_lead_stays_far_or_ttc_rule():
    far = ticks(lead_distance_m=lambda t: 30.0, lead_ttc_s=lambda t: 2.0)
    assert SC.detect_route_events(far, DT)["lead_close"] is None
    ev = SC.detect_route_events(far, DT, risk_events={"lead_ttc_s": 3.0})
    assert ev["lead_close"] is not None    # ttc rule enabled


def test_tail_s_drops_events_too_close_to_the_route_end():
    ev = SC.detect_route_events(ticks(T=30.0, ctrl_junction=lambda t: t >= 26.0), DT)
    assert ev["junction_entry"] is None    # 26 > 30 - 6


def test_old_logs_have_no_new_events_and_old_events_unchanged():
    old = ticks(yaw=two_curves)
    new = ticks(yaw=two_curves, ctrl_vehicle_hazard=lambda t: 40 <= t < 42, ctrl_junction=lambda t: 15 <= t < 18,
                lead_distance_m=lambda t: 5.0 if 44 <= t < 46 else None)
    a, b = SC.detect_route_events(old, DT), SC.detect_route_events(new, DT)
    for e in SC.CURVE_EVENTS:
        assert a[e] == b[e] and a["kappa_at"].get(e) == b["kappa_at"].get(e) and a["speed_at"].get(e) == b["speed_at"].get(e)
    assert a["vehicle_hazard"] is None and a["junction_entry"] is None and a["lead_close"] is None
    assert b["vehicle_hazard"] == pytest.approx(40.0) and b["junction_entry"] == pytest.approx(15.0)
    assert b["lead_close"] == pytest.approx(44.0)


def _cand(space, event, offset=0.0, fid="F-04", route="town10_long"):
    params = {"magnitude_rad": 0.05} if fid == "F-04" else {}
    return SC.make_candidate(space, route_id=route, speed=30, fault_id=fid, params=params, onset_event=event,
                             offset=offset, source="test")


def test_gate_accepts_detected_new_events_and_rejects_undetected(space):
    ev = SC.detect_route_events(ticks(yaw=two_curves, ctrl_vehicle_hazard=lambda t: 40 <= t < 42), DT)
    ok, tags, _ = SC.gate(space, _cand(space, "vehicle_hazard", 0.3), ROUTES, ev, 4.41, 5.0)
    assert ok, tags
    ok, tags, _ = SC.gate(space, _cand(space, "peak_lateral", 0.0), ROUTES, ev, 100.0, 5.0)
    assert ok, tags
    ok, tags, _ = SC.gate(space, _cand(space, "lead_close", 0.0), ROUTES, ev, 4.41, 5.0)
    assert not ok and "G-01_reject" in tags          # no lead logging -> not detected
    ok, tags, _ = SC.gate(space, _cand(space, "junction_entry", 0.0), ROUTES, ev, 4.41, 5.0)
    assert not ok and "G-01_reject" in tags


def test_onset_outside_the_event_window_is_rejected(space):
    ev = SC.detect_route_events(ticks(ctrl_vehicle_hazard=lambda t: 40 <= t < 40.8), DT)   # window [40, 40.75]
    assert SC.onset_window_bounds(_cand(space, "vehicle_hazard"), ev, space) == pytest.approx((39.5, 40.75))
    for off, good in ((-0.5, True), (0.0, True), (0.7, True), (-0.8, False), (0.9, False)):
        c = _cand(space, "vehicle_hazard", off)
        ok, tags, problems = SC.gate(space, c, ROUTES, ev, 4.41, 5.0)
        assert ok == good, (off, tags, problems)
        if not good:
            assert "G-05_onset_outside_window" in tags and "outside the vehicle_hazard window" in problems[-1]
        assert (SC.onset_window_problem(space, c, ev) is None) == good


def test_old_curve_events_keep_their_offset_behaviour(space):
    ev = SC.detect_route_events(ticks(yaw=two_curves), DT)
    c = _cand(space, "curve_exit", 1.0)              # 1 s past the curve end: allowed as before (not in apply_to)
    assert SC.onset_window_problem(space, c, ev) is None
    assert SC.onset_time(c, ev, space) == pytest.approx(ev["curve_exit"] + 1.0)
    old_cached = {k: v for k, v in ev.items() if k != "windows"}   # events detected before windows existed
    c2 = _cand(space, "peak_lateral", 1.0)
    assert SC.onset_window_problem(space, c2, old_cached) is None


def test_clamp_and_off_policies(space):
    ev = SC.detect_route_events(ticks(ctrl_vehicle_hazard=lambda t: 40 <= t < 40.8), DT)
    sp = copy.deepcopy(space)
    sp["fault_timing"]["onset_window"]["policy"] = "clamp"
    c = _cand(sp, "vehicle_hazard", 0.9)
    assert SC.onset_window_problem(sp, c, ev) is None
    assert SC.onset_time(c, ev, sp) == pytest.approx(40.75)
    assert SC.onset_time(_cand(sp, "vehicle_hazard", -1.0), ev, sp) == pytest.approx(39.5)
    assert SC.onset_time(c, ev) == pytest.approx(40.9)          # without space: plain event + offset
    sp["fault_timing"]["onset_window"]["policy"] = "off"
    assert SC.onset_window_problem(sp, c, ev) is None and SC.onset_time(c, ev, sp) == pytest.approx(40.9)


def test_gp_features_have_one_column_per_event(space):
    x, names = SC.numeric_features(_cand(space, "lead_close", 0.0), space, ROUTES, POOL)
    onset_cols = [n for n in names if n.startswith("onset=")]
    assert onset_cols == [f"onset={e}" for e in SC.ALL_EVENTS]
    assert x[names.index("onset=lead_close")] == 1.0 and x[names.index("onset=curve_apex")] == 0.0


def test_space_filling_samples_new_events_for_risk_faults_and_truth_set_stays_frozen(space):
    cands = SC.space_filling(space, ROUTES, POOL, 60, random.Random(0))
    assert {c["onset_event"] for c in cands} & set(SC.RISK_EVENTS)
    for c in cands:
        assert SC.validate_against_space(space, c, ROUTES) == []
    truth = SC.truth_points(space, ROUTES, POOL, 40, random.Random(1234))
    assert all(c["onset_event"] in SC.CURVE_EVENTS for c in truth)


def test_synthetic_mock_baseline_shows_the_new_events(tmp_path):
    from engine.fixtures.synthetic_sim import write_run_folder
    from engine.monitor import load_av_stack_run
    run = load_av_stack_run(write_run_folder(tmp_path / "b", route="bench2drive:26956", max_speed_kmh=30, fault=None,
                                             record_front=False))
    ev = SC.detect_route_events(run.ticks, run.dt)
    assert all(ev[e] is not None for e in SC.ALL_EVENTS), {e: ev[e] for e in SC.ALL_EVENTS}
