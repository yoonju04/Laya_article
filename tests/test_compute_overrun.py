"""onset-risk: F-08 compute_overrun (deliberate MPC solve-time overrun) in the mock synthetic sim, the 09 monitor's
planned vs incidental deadline_miss split, the switch_before_fault_onset invalidation, the per-campaign incidental count,
scenario-space wiring and the judge code facts. The av_stack injector itself is tested in av_stack
tests/test_supervisor.py (hold / latency model)."""
import json
import random
from pathlib import Path

import pytest

from engine import code_facts as CF
from engine import fault_args as FA
from engine import scenarios as SC
from engine.config import load_yaml, resolve_scenario_space
from engine.fixtures import synthetic_sim as SIM
from engine.monitor import compute_run_record, incidental_summary, load_av_stack_run

AV = Path("pipeline/08_carla_paired_run/av_stack")
ONSET = 20.0


@pytest.fixture(scope="module")
def space():
    return load_yaml(resolve_scenario_space(False)[0])


def _run(d, name, overrun_ms, start=ONSET, duration=1.0, controller="supervised"):
    fault = None if overrun_ms is None else dict(mode="compute_overrun", start=start, duration=duration, magnitude=overrun_ms)
    return write(d / name, fault, controller)


def write(path, fault, controller="supervised"):
    return SIM.write_run_folder(path, route="town10_long", max_speed_kmh=30, fault=fault, stop_after_fault_s=12,
                                record_front=False, controller=controller)


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    d = tmp_path_factory.mktemp("overrun")
    return {ms: _run(d, f"o{ms}", ms) for ms in (45.0, 50.0, 51.0, 120.0)} | {"base": _run(d, "base", None), "_dir": d}


def _rows(path, name="agent_controls.jsonl"):
    return [json.loads(l) for l in (Path(path) / name).read_text().splitlines()]


# --- mock sim -------------------------------------------------------------------------------------------------------

def test_mock_periods_match_the_av_stack_rule():
    assert [SIM.overrun_periods(ms) for ms in (10, 49, 50, 51, 100, 101, 150)] == [1, 1, 1, 2, 2, 3, 3]
    assert SIM.DEADLINE_MS == pytest.approx(50.0)
    assert all(SIM.nominal_elapsed_ms(t / 10) < SIM.DEADLINE_MS for t in range(600))   # nominal never misses


@pytest.mark.parametrize("ms", [45.0, 50.0])
def test_mock_overrun_at_or_below_the_deadline_does_not_switch(runs, ms):
    rec = compute_run_record(load_av_stack_run(runs[ms]), load_av_stack_run(runs["base"]), run_id=f"o{ms}")
    assert rec["switch_time"] is None
    on = [r for r in _rows(runs[ms]) if r["overrun_injected_ms"] is not None]
    assert on and all(r["primary_elapsed_ms"] == pytest.approx(ms) for r in on)
    assert rec["deadline_miss"]["planned_ticks"] == 0 and rec["deadline_miss"]["incidental_ticks"] == 0


def test_mock_sub_period_overrun_leaves_the_command_unchanged(runs):
    a, b = _rows(runs[45.0]), _rows(runs["base"])
    m = min(len(a), len(b))
    assert m > (ONSET + 5.0) / SIM.DT
    assert [r["steer"] for r in a[:m]] == [r["steer"] for r in b[:m]]


@pytest.mark.parametrize("ms", [51.0, 120.0])
def test_mock_overrun_above_the_deadline_switches_on_deadline_miss_at_onset(runs, ms):
    rec = compute_run_record(load_av_stack_run(runs[ms]), load_av_stack_run(runs["base"]), run_id=f"o{ms}")
    assert rec["trigger_source"] == "deadline_miss"
    assert rec["switch_time"] == pytest.approx(ONSET, abs=SIM.DT / 2 + 1e-9)
    assert rec["invalid_reason"] is None or not rec["invalid_reason"].startswith("switch_before_fault_onset")
    dm = rec["deadline_miss"]
    assert dm["switch_origin"] == "planned" and dm["planned_ticks"] >= 1 and dm["incidental_ticks"] == 0


def test_mock_unprotected_overrun_holds_and_delays_the_command(tmp_path):
    """mpc_unprotected: no switch, so the n-tick zero-order hold is visible in the logged command."""
    p = _run(tmp_path, "u120", 120.0, duration=2.0, controller="mpc_unprotected")
    steer = {round(r["t"], 2): r["steer"] for r in _rows(p)}
    n = SIM.overrun_periods(120.0)
    assert n == 3
    # ticks 0..n-2 after onset repeat the last pre-fault command; tick n-1 delivers the first late answer, held n ticks
    # (logged steer = applied angle after the 60 deg/s actuator limit, so only blocks where it does not bind are exact)
    assert steer[20.0] == steer[20.05] == steer[19.95]
    assert steer[20.1] == steer[20.15] == steer[20.2] != steer[20.05]
    assert steer[20.25] == steer[20.3] == steer[20.35]
    blocks = [[steer[round(20.1 + 0.05 * (i + j), 2)] for j in range(n)] for i in range(0, 36, n)]
    assert sum(len(set(b)) == 1 for b in blocks) >= 0.75 * len(blocks)


# --- monitor: pre-onset switch and incidental deadline misses ----------------------------------------------------------

def test_switch_before_fault_onset_invalidates_the_run(runs, tmp_path):
    """Same 120 ms run, but the planned onset (agent_config fault_start) is put 2 s later than the switch."""
    import shutil
    p = tmp_path / "pre"
    shutil.copytree(runs[120.0], p)
    cfg = json.loads((p / "agent_config.json").read_text())
    cfg["fault_start"] = ONSET + 2.0
    (p / "agent_config.json").write_text(json.dumps(cfg))
    rec = compute_run_record(load_av_stack_run(p), load_av_stack_run(runs["base"]), run_id="pre")
    assert rec["invalid_reason"] == "switch_before_fault_onset:deadline_miss"
    assert rec["sim_status"] == "invalid"


def test_switch_half_a_tick_early_is_not_pre_onset(runs, tmp_path):
    import shutil
    p = tmp_path / "edge"
    shutil.copytree(runs[120.0], p)
    cfg = json.loads((p / "agent_config.json").read_text())
    cfg["fault_start"] = ONSET + SIM.DT / 2 - 1e-6   # t_sw = onset - dt/2 + eps -> still counted as at onset
    (p / "agent_config.json").write_text(json.dumps(cfg))
    rec = compute_run_record(load_av_stack_run(p), load_av_stack_run(runs["base"]), run_id="edge")
    assert not str(rec["invalid_reason"] or "").startswith("switch_before_fault_onset")


def _with_incidental(src, dst, at=(10.0, 10.05)):
    """Copy a run and give some MPC ticks a real wall-time miss (primary_elapsed_ms 80, no overrun injected)."""
    import shutil
    shutil.copytree(src, dst)
    rows = _rows(dst)
    for r in rows:
        if any(abs(r["t"] - a) < 1e-6 for a in at):
            r["primary_elapsed_ms"] = 80.0
            r["overrun_injected_ms"] = None
    (Path(dst) / "agent_controls.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    return dst


def test_incidental_ticks_are_split_from_planned(runs, tmp_path):
    p = _with_incidental(runs[120.0], tmp_path / "inc")
    rec = compute_run_record(load_av_stack_run(p), load_av_stack_run(runs["base"]), run_id="inc")
    dm = rec["deadline_miss"]
    assert dm["incidental_ticks"] == 2 and dm["first_incidental_t"] == pytest.approx(10.0)
    assert dm["switch_origin"] == "planned"   # the switch itself came from the planned overrun at 20 s


def test_incidental_summary_counts_runs(runs, tmp_path):
    inc = _with_incidental(runs[45.0], tmp_path / "inc45")
    recs = [compute_run_record(load_av_stack_run(runs[120.0]), run_id="planned"),
            compute_run_record(load_av_stack_run(inc), run_id="incidental"),
            compute_run_record(load_av_stack_run(runs["base"]), run_id="base"),
            {"run_id": "pre", "invalid_reason": "switch_before_fault_onset:deadline_miss", "switch_time": 3.0,
             "planned_fault_onset": 5.0, "deadline_miss": {"switch_origin": "incidental", "incidental_ticks": 1,
                                                           "first_incidental_t": 3.0}}]
    s = incidental_summary(recs)
    assert s["n_runs"] == 4
    assert s["switch_before_fault_onset"]["count"] == 1 and s["switch_before_fault_onset"]["runs"][0]["run_id"] == "pre"
    assert s["switch_before_fault_onset"]["runs"][0]["trigger_source"] == "deadline_miss"
    assert s["incidental_deadline_miss_switch"] == {"count": 1, "runs": ["pre"]}
    assert {r["run_id"] for r in s["runs_with_incidental_deadline_miss_ticks"]["runs"]} == {"incidental", "pre"}
    assert s["planned_deadline_miss_switch"] == 1
    json.dumps(s)   # goes into loop_stats.json


def test_incidental_line_in_report():
    from run import _incidental_line
    line = _incidental_line({"n_runs": 3, "switch_before_fault_onset": {"count": 1, "runs": [{"run_id": "r1"}]},
                             "incidental_deadline_miss_switch": {"count": 0, "runs": []},
                             "runs_with_incidental_deadline_miss_ticks": {"count": 1, "runs": [{"run_id": "r2"}]},
                             "planned_deadline_miss_switch": 2})
    assert "r1" in line and "r2" in line and "2개" in line


# --- scenario space ----------------------------------------------------------------------------------------------------

def test_f08_in_space_and_range_straddles_the_supervisor_deadline(space):
    f = SC.faults_by_id(space)["F-08"]
    assert f["injector_mode"] == "compute_overrun" and f["implemented"]
    lo, hi = f["params"]["overrun_ms"]["range"]
    deadline_ms = 1000.0 * float(space["supervisor"]["period_s"])
    assert lo < deadline_ms < hi
    assert f["params"]["duration_s"]["range"][0] > 0
    pool = load_yaml(Path("pipeline/07_orchestrator/orchestrator.yaml"))["fault_pool"]
    assert "F-08" in pool


def test_f08_candidate_validates_and_maps_to_the_cli(space):
    routes = ["town10_long"]
    for event in ("curve_entry", "peak_lateral", "vehicle_hazard", "junction_entry", "lead_close"):
        if event not in space["fault_timing"]["onset_event"]["values"]:
            continue
        c = SC.make_candidate(space, route_id="town10_long", speed=30, fault_id="F-08",
                              params={"overrun_ms": 120.0, "duration_s": 1.0}, onset_event=event, offset=0.0, source="t")
        assert SC.validate_against_space(space, c, routes, check_exclusions=False) == []
    bad = SC.make_candidate(space, route_id="town10_long", speed=30, fault_id="F-08",
                            params={"overrun_ms": 400.0, "duration_s": 1.0}, onset_event="curve_entry", offset=0.0, source="t")
    assert any("overrun_ms" in p for p in SC.validate_against_space(space, bad, routes, check_exclusions=False))
    args = SC.fault_cli_local(space, c, 21.5)
    assert args[:2] == ["--mpc-fault", "compute_overrun"]
    assert args[args.index("--fault-magnitude") + 1] == "120.0000"
    assert args[args.index("--fault-duration") + 1] == "1.00"
    sim = SC.fault_dict_for_sim(space, c, 21.5)
    assert sim["mode"] == "compute_overrun" and sim["magnitude"] == pytest.approx(120.0)
    cli = FA.to_cli(space, {"fault_id": "F-08", "params": c["fault"]["params"]}, 21.5)
    assert cli[:2] == ["--mpc-fault", "compute_overrun"] and cli[cli.index("--fault-magnitude") + 1] == "120.0000"


def test_f08_is_sampled_with_the_global_onset_events(space):
    rng = random.Random(3)
    cands = SC.space_filling(space, ["town10_long", "bench2drive:28035"], ["F-08"], 40, rng)
    assert cands and all(c["fault"]["fault_id"] == "F-08" for c in cands)
    ms = [c["fault"]["params"]["overrun_ms"] for c in cands]
    assert min(ms) < 50.0 < max(ms)
    assert {c["onset_event"] for c in cands} & set(SC.RISK_EVENTS)


# --- judge code facts ----------------------------------------------------------------------------------------------------

def test_code_facts_describe_the_overrun_model():
    ctx = {"fault_mode": "compute_overrun", "fault_params": {"overrun_ms": 120.0, "duration_s": 1.0},
           "onset_event": "curve_entry", "supervisor": "tight"}
    s = CF.short(AV, ctx)
    assert "compute_overrun" in s and "120" in s and "ceil" in s
    d = CF.digest(AV, ctx, ["fault"])
    assert "_overrun" in d and "elapsed_ms = max" in d and len(d) < 4000
