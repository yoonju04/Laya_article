"""Tests for the three user-specified changes to laya_labels.py (2026-11-22) and the shared Q7 rendering."""
import numpy as np
import pytest

from experiments.laya_ft import laya_labels as L
from experiments.laya_ft import questions as Q

SIGNALS = ["thr", "brk"]


def data(margin_fn, seed=0, split="train", role="violate"):
    rng = np.random.default_rng(seed)
    x = rng.normal(size=(300, len(SIGNALS), 15, 4))
    ids = np.array([f"run{i}" for i in range(300)])
    return dict(features=x, atomic_margin=np.asarray(margin_fn(x, rng), float), feature_run_ids=ids,
                margin_run_ids=ids.copy(), signals=np.array(SIGNALS), system=np.array("syn_test"),
                spec=np.array("S0"), predicate=np.array("p0"), role=np.array(role), split=np.array(split))


def rows(out, q):
    return [r for r in out["questions"] if r["question"] == q]


def test_change1_q2_is_mean_over_locations_then_normalised():
    # signal 0 depends on several cells at different scales so all four scales get weight
    f = lambda x, r: (x[:, 0, 0, 0] + x[:, 0, 1, 2] + x[:, 0, 3, 1] + x[:, 0, 7, 0] + x[:, 0, 8, 0] + x[:, 0, 9, 0]
                      + 0.3 * r.normal(size=300))
    out = L.labels(data(f), seed=37)
    W = np.array(out["scores"])
    for sig_i, r in enumerate(rows(out, "Q2")):
        assert r["context"]["signal"] == SIGNALS[sig_i]
        grid = W[sig_i]
        mean = np.array([grid[n - 1:2 * n - 1].sum(axis=1).mean() for n in (1, 2, 4, 8)])
        exp = mean / mean.sum() if mean.sum() > 0 else np.full(4, 0.25)
        assert np.allclose(r["probabilities"], exp)
        assert r["options"] == [1, 2, 4, 8]
    total = np.array([W[0][n - 1:2 * n - 1].sum() for n in (1, 2, 4, 8)])
    assert not np.allclose(rows(out, "Q2")[0]["probabilities"], total / total.sum())   # differs from the old sum rule


def test_change1_equal_per_location_strength_gives_equal_scale_mass():
    # hand-made weights: scale 1 one cell w, scale 8 all eight cells w -> sum rule would give 8x, mean rule equal
    grid = np.zeros((15, 4)); grid[0, 0] = 1.0; grid[7:15, 0] = 1.0
    mean = [grid[n - 1:2 * n - 1].sum(axis=1).mean() for n in (1, 2, 4, 8)]
    assert L.probabilities(mean) == [0.5, 0.0, 0.0, 0.5]


def test_change2_q7_only_detected_cells_two_options_sign():
    f = lambda x, r: 2 * x[:, 0, 0, 2] - 2 * x[:, 1, 4, 1] + 0.5 * r.normal(size=300)
    out = L.labels(data(f), seed=37)
    W = np.array(out["scores"])
    q7 = rows(out, "Q7")
    assert q7, "expected detected cells"
    cells = {(r["context"]["signal"], L.cell_index(r["context"]["scale"], r["context"]["location"]),
              r["context"]["statistic"]) for r in q7}
    pos = {(SIGNALS[s], w, L.STATS[k]) for s, w, k in zip(*np.nonzero(W > 0))}
    assert cells <= pos and len(cells) == len(q7) == min(len(pos), L.Q7_CAP)
    for r in q7:
        assert r["options"] == ["lower", "higher"]
        assert sorted(r["probabilities"]) == [0.0, 1.0]
    by = {(r["context"]["signal"], r["context"]["scale"], r["context"]["location"], r["context"]["statistic"]): r
          for r in q7}
    assert by[("thr", 1, 1, "mean")]["probabilities"] == [0.0, 1.0]       # margin rises with the feature -> higher
    assert by[("brk", 4, 2, "min")]["probabilities"] == [1.0, 0.0]        # index 4 = quarter 2; falls -> lower
    assert all("no effect" not in r["options"] for r in out["questions"])


def test_change2_training_and_evaluation_render_same_q7():
    f = lambda x, r: x[:, 0, 0, 2] + 0.5 * r.normal(size=300)
    out = L.labels(data(f), seed=1)
    qs, gold = Q.render(out, "G[0,50] (y < 3)", "G[0,50] (y < 3)", 50.0)
    k7 = [k for k in qs if ".Q7." in k]
    assert k7
    for k in k7:
        assert list(qs[k]["criteria"]) == ["lower", "higher"] and list(gold[k]["probabilities"]) == ["lower", "higher"]
    r = rows(out, "Q7")[0]["context"]
    ev = Q.render_eval_q7("G[0,50] (y < 3)", "G[0,50] (y < 3)", "violate", 50.0, **r)
    assert ev == qs[Q.q_key("p0", "Q7", r)]
    with pytest.raises(AssertionError):
        Q.render_question("Q7", r, ["lower", "higher", "no effect"], "g", 50.0)


def test_change3_all_zero_uniform_q1_q6_and_no_q7():
    out = L.labels(data(lambda x, r: np.full(300, 1.5)), seed=37)
    assert out["all_zero"] is True and not np.array(out["scores"]).any()
    assert not rows(out, "Q7")
    names = {r["question"] for r in out["questions"]}
    assert names == {"Q1", "Q2", "Q3", "Q4", "Q5", "Q6"}
    for r in out["questions"]:
        assert np.allclose(r["probabilities"], 1 / len(r["options"]))
    assert len(out["questions"]) == 1 + len(SIGNALS) * 5


def test_guards_kept():
    with pytest.raises(ValueError):
        L.labels(data(lambda x, r: x[:, 0, 0, 0], split="heldout"), seed=1)
    with pytest.raises(ValueError):
        L.labels(data(lambda x, r: x[:, 0, 0, 0], role="keep"), seed=1)
    assert (L.N_RUNS, L.N_PERM, L.CUTOFF_Q) == (300, 200, 0.95)


def test_change4_q7_cap_keeps_top8_by_weight():
    f = lambda x, r: x[:, 0, :, 2].sum(axis=1) + x[:, 1, :, 0].sum(axis=1) + 0.3 * r.normal(size=300)
    out = L.labels(data(f), seed=5)
    W = np.array(out["scores"])
    assert out["q7_candidates"] == int((W > 0).sum()) > L.Q7_CAP
    q7 = rows(out, "Q7")
    assert len(q7) == L.Q7_CAP == 8
    kept = [W[SIGNALS.index(r["context"]["signal"]), L.cell_index(r["context"]["scale"], r["context"]["location"]),
              L.STATS.index(r["context"]["statistic"])] for r in q7]
    assert min(kept) >= np.sort(W[W > 0])[::-1][L.Q7_CAP - 1]
    # Q1-Q6 still use all weights
    assert np.allclose(rows(out, "Q1")[0]["probabilities"], W.sum(axis=(1, 2)) / W.sum())


def test_change4_tie_break_is_feature_axis_order():
    W = np.zeros((2, 15, 4)); W[1, 3, 0] = 0.5; W[0, 7, 2] = 0.5; W[0, 0, 0] = 0.9
    for (i, w, k) in [(1, 0, 1), (0, 14, 3), (1, 14, 3), (0, 2, 1), (1, 9, 2), (0, 5, 0), (1, 1, 1), (0, 9, 3)]:
        W[i, w, k] = 0.5
    kept, n = L.q7_cells(W)
    assert n == 11 and len(kept) == 8
    assert (0, 0, 0) in kept                                           # highest weight always kept
    ties = sorted((i, w, k) for i, w, k in zip(*np.nonzero(W == 0.5)))
    assert kept == sorted([(0, 0, 0)] + ties[:7])                     # lowest feature-axis positions win ties
    assert L.q7_cells(W) == (kept, n)                                  # deterministic
