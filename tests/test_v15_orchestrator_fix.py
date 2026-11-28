"""v15.1 orchestrator fix (MATLAB-free): newest-log following, micro-batch normalised rate, baseline reset, MATLAB cap, adoption."""
import os
import time
from pathlib import Path

from experiments.laya_v15 import a_orchestrator as O


def _log(p: Path, mb: int, steps, mtime=None):
    head = f"train items 25098\noptimizer budget: effective batch up to 32 (micro_batch {mb} x grad_accum {32 // mb}), 3140 updates\n"
    p.write_text(head + "".join(f"epoch 1/4 step {s} loss 0.1\n" for s in steps), encoding="utf-8")
    if mtime:
        os.utime(p, (mtime, mtime))


def test_newest_log_and_reset(tmp_path):
    old = tmp_path / "s2b_train.out"; new = tmp_path / "s2b_train_restart.out"
    _log(old, 2, [50, 100], mtime=time.time() - 500)
    tr = O.TrainRate(tmp_path)
    assert tr.poll() is False and tr.path == old and tr.mb == 2
    assert tr.samples[-1][1] == 100 * 2                     # items = step x micro_batch
    _log(new, 1, [50], mtime=time.time())
    assert tr.poll() is True and tr.path == new and tr.mb == 1 and tr.samples[-1][1] == 50
    assert tr.first_seen is not None


def test_rate_items_per_s(tmp_path):
    p = tmp_path / "s2b_train_restart.out"
    _log(p, 1, [50])
    tr = O.TrainRate(tmp_path); tr.poll()
    t = time.time()
    tr.samples = [(t - 1000, 100), (t - 500, 600), (t, 1100)]
    assert abs(tr.rate(t - 2000) - 1.0) < 1e-9
    assert tr.rate(t - 2000, min_window=2000) is None      # window too short for the baseline


def test_running_and_done_marker(tmp_path, monkeypatch):
    p = tmp_path / "s2b_train_restart.out"; _log(p, 1, [50])
    done = tmp_path / "DONE"
    monkeypatch.setattr(O, "TRAIN_DONE", done)
    tr = O.TrainRate(tmp_path); tr.poll()
    assert tr.running() is True
    done.write_text("x"); assert tr.running() is False
    done.unlink(); os.utime(p, (time.time() - 3000, time.time() - 3000)); assert tr.running() is False


def test_matlab_cap_and_baseline_reset(tmp_path, monkeypatch):
    p = tmp_path / "s2b_train_restart.out"; _log(p, 1, [50])
    monkeypatch.setattr(O, "TRAIN_DONE", tmp_path / "DONE")
    o = O.Orchestrator.__new__(O.Orchestrator)
    o.tr = O.TrainRate(tmp_path); o.tr.poll()
    assert o.matlab_cap() == O.MAX_MATLAB_TRAINING == 2
    os.utime(p, (time.time() - 3000, time.time() - 3000))
    assert o.matlab_cap() == O.MAX_MATLAB                   # training stopped -> normal cap 5
    # gate G2 uses the cap
    monkeypatch.setattr(O, "OUT", tmp_path / "A"); (tmp_path / "A").mkdir()
    monkeypatch.setattr(O, "CHAIN", tmp_path); (tmp_path / "s1_stage3_r3s5.DONE").write_text("x")
    o.tr = O.TrainRate(tmp_path); o.tr.poll(); os.utime(p, None)
    monkeypatch.setattr(O, "matlab_count", lambda: 2)
    assert o.gate("A1").startswith("G2 MATLAB=2 cap=2")
    (tmp_path / "A" / "PAUSE").write_text("x")
    assert o.gate("A1").startswith("G0")


def test_find_processes():
    procs = [(10, r"C:\x\.venv-llmfals\Scripts\python.exe -W ignore autotrans_contam_specs.py -s AT6b_ren -o LLMGB -l gpt-5-mini -r high -m 100 --seed 11 --output-time-selection 6"),
             (11, r"C:\Python311\python.exe -W ignore autotrans_contam_specs.py -s AT6b_ren -o LLMGB --seed 11 --x"),
             (20, r"C:\x\.venv-bench\Scripts\python.exe -u -m experiments.laya_v15.a2_u_thr --out A\a2 --i-am-launching")]
    assert O.find_a1_process(procs, "AT6b_ren", 11) == 10         # venv launcher only
    assert O.find_a1_process(procs, "AT6b_ren", 1) is None        # --seed 1 must not match seed 11
    assert O.find_a1_process(procs, "AT6b_thr", 11) is None
    assert O.find_a2_process(procs) == 20

def test_ram_floor_g3(tmp_path, monkeypatch):
    """v15.3: G3 uses RAM_FLOOR_MB (4096), not the old 8192 hard-code."""
    assert O.RAM_FLOOR_MB == 4096
    monkeypatch.setattr(O, "OUT", tmp_path / "A")
    (tmp_path / "A").mkdir()
    monkeypatch.setattr(O, "CHAIN", tmp_path)
    (tmp_path / "s1_stage3_r3s5.DONE").write_text("x")
    monkeypatch.setattr(O, "TRAIN_DONE", tmp_path / "DONE")
    (tmp_path / "DONE").write_text("x")  # training stopped: skip G4
    monkeypatch.setattr(O, "matlab_count", lambda: 0)
    o = O.Orchestrator.__new__(O.Orchestrator)
    o.tr = O.TrainRate(tmp_path)
    o.tr.poll()
    o.tr.last_change = time.time() - (O.TRAIN_ACTIVE_S + 10)  # stopped(): skip G4
    # just below the floor after reserving one engine -> G3
    monkeypatch.setattr(O, "mem_mb", lambda: (O.ENGINE_MB + O.RAM_FLOOR_MB - 1, 10_000))
    g = o.gate("A2")
    assert g and g.startswith("G3 RAM")
    # exactly at the floor after reserving one engine -> pass (commit headroom also OK)
    monkeypatch.setattr(O, "mem_mb", lambda: (O.ENGINE_MB + O.RAM_FLOOR_MB, 10_000))
    assert o.gate("A2") is None
    # old 8 GB threshold must no longer block a 4.0–7.9 GB-after-engine reading
    monkeypatch.setattr(O, "mem_mb", lambda: (O.ENGINE_MB + 4096, 10_000))
    assert o.gate("A2") is None

def test_stopped_follows_running(tmp_path, monkeypatch):
    """A finished ② log (DONE present) must count as stopped on a fresh start, even if poll() just stamped last_change."""
    p = tmp_path / "s2b_train_restart.out"
    _log(p, 1, [3700])
    done = tmp_path / "DONE"
    monkeypatch.setattr(O, "TRAIN_DONE", done)
    tr = O.TrainRate(tmp_path)
    tr.poll()
    assert tr.last_change > time.time() - 5  # just stamped
    assert tr.running() is True
    assert tr.stopped() is False
    done.write_text("x")
    assert tr.running() is False
    assert tr.stopped() is True
    # G4 must not block a new orchestrator after ② has a DONE marker
    monkeypatch.setattr(O, "OUT", tmp_path / "A"); (tmp_path / "A").mkdir()
    monkeypatch.setattr(O, "CHAIN", tmp_path); (tmp_path / "s1_stage3_r3s5.DONE").write_text("x")
    monkeypatch.setattr(O, "matlab_count", lambda: 0)
    monkeypatch.setattr(O, "mem_mb", lambda: (O.ENGINE_MB + O.RAM_FLOOR_MB + 100, 10_000))
    o = O.Orchestrator.__new__(O.Orchestrator)
    o.tr = tr
    o.base_rate = None
    assert o.gate("A2") is None
