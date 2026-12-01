"""Laya v21 family questions and the P / P-fixed combination rule (pure Python + numpy; no laya import, no simulation).

Draft code for v21 step 1/2 (research/laya_v21_plan_draft.md, NOT frozen). Nothing here reads a robustness value.

- 17 family questions per state (user t611u), asked about the overall margin (rho) of the SPEC:
  F1 signal Q1 (1); F2 scale Q2.<sig> (2); F3 position Q3.<sig>.2 and Q4.<sig>.4 (4); F4 statistic Q6.<sig> (2);
  F5 direction Q7.<sig>.<scale>.<loc>.<stat> for the 4 menu cells per signal (8).
  Option sets and wording follow the v5/v6 family questions (results/laya_v6/direct_edit/tables), with the condition
  sentence replaced by the overall-rho question of R7 ("lowers the overall margin (rho)").
- State text = v19 E1 state summary at level 5C + PARENT line (+ SEARCH STATE block when block=on). The block is the
  v19 E1.2 block, unchanged (independence extension approved by the user, t611u; draft section F).
- A_f(i) = L_f(v_f(i)) / sum_j L_f(v_f(j)) over the state's candidates, L = M * p (likelihood ratio vs uniform over the
  question's M options; scale-1 candidates have no position question -> L_F3 = 1, as in v20).
- Floor (fixed in advance, t611u): A_f(i) <- (1 - FLOOR_REL) A_f(i) + FLOOR_REL / K (mixture with uniform; sums to 1,
  A_f >= 0.1/K, so |log A_f(i) - log A_f(j)| <= log(9K + 1) ~= 4.97 for K = 16).
- score(i) = sum_f w_f log A_f(i); pi = (1 - EPS) softmax(score / T) + EPS / K; T = 1, EPS = 0.05; sum_f w_f = 5.
- P update (t610u/t611u): w_f <- max(0, w_f + eta * r * (log A_f(i) - sum_j pi(j) log A_f(j))), then w <- 5 w / sum(w)
  (if all weights hit 0: reset to 1 each).
"""
from __future__ import annotations

import numpy as np

T_HOR = 50.0
SIGNALS = ("throttle", "brake")
CELLS = [(2, 1, "mean"), (4, 1, "mean"), (4, 2, "mean"), (1, 1, "slope")]   # frozen v7 exp-2 menu
TEMPLATES = [dict(id=k, signal=s, scale=sc, location=lo, statistic=st, direction=d,
                  window=(round((lo - 1) * T_HOR / sc, 6), round(lo * T_HOR / sc, 6)))
             for k, (s, (sc, lo, st), d) in enumerate((s, c, d) for s in SIGNALS for c in CELLS for d in (1, -1))]
FAMILIES = ("F1_signal", "F2_size", "F3_position", "F4_statistic", "F5_direction")
FLOOR_REL = 0.1      # A_f >= 0.1 / K: one family can push a candidate at most 10x below uniform
EPS = 0.05           # random floor (starting setting; no evidence yet that it is sufficient)
T = 1.0              # P / P-fixed temperature (product of experts with sum w = 5)
W_SUM = 5.0

LEAD = "From this PARENT, "
SCALE_TXT = {"1": "the whole run as one window", "2": "halves of the run (2 windows)",
             "4": "quarters of the run (4 windows)", "8": "eighths of the run (8 windows)"}
STAT_TXT = {"max": "maximum value of the signal over the window", "min": "minimum value of the signal over the window",
            "mean": "mean value of the signal over the window",
            "slope": "slope: (value at window end - value at window start) / window length"}


def _win(sc: int, lo: int) -> str:
    a, b = (lo - 1) * T_HOR / sc, lo * T_HOR / sc
    return f"[{a:g}, {b:g}] s"


def questions() -> dict:
    """The 17 questions (qid -> laya choice question). Same for every state; only the state text changes."""
    q = {"Q1": dict(type="choice", instructions=LEAD + "which input signal (controlled by the tester) most influences "
                    "the overall margin (rho) of the SPEC?",
                    criteria={s: f"input signal {s}" for s in SIGNALS})}
    for s in SIGNALS:
        q[f"Q2.{s}"] = dict(type="choice", instructions=LEAD + f"for input signal {s}: at which time scale does the "
                            "signal most influence the overall margin (rho) of the SPEC (judged per window)?",
                            criteria=dict(SCALE_TXT))
        for sc, qn in ((2, "Q3"), (4, "Q4")):
            q[f"{qn}.{s}.{sc}"] = dict(type="choice", instructions=LEAD + f"for input signal {s}, with the run split into "
                                       f"{sc} equal windows: which window most influences the overall margin (rho) of "
                                       "the SPEC?",
                                       criteria={str(lo): f"window {lo}: {_win(sc, lo)}" for lo in range(1, sc + 1)})
        q[f"Q6.{s}"] = dict(type="choice", instructions=LEAD + f"which property of input signal {s} most influences the "
                            "overall margin (rho) of the SPEC?", criteria=dict(STAT_TXT))
        for sc, lo, st in CELLS:
            q[f"Q7.{s}.{sc}.{lo}.{st}"] = dict(
                type="choice", instructions=LEAD + f"if the {st} of input signal {s} over {_win(sc, lo)} increases, does "
                "the overall margin (rho) of the SPEC get lower or higher?",
                criteria={"lower": "lower: the SPEC gets closer to being violated",
                          "higher": "higher: the SPEC gets further from being violated"})
    assert len(q) == 17
    return q


def value_keys(t: dict) -> dict:
    """For template t: family -> (qid, option) whose probability is that family's support for t (None = no question)."""
    s, sc, lo, st, d = t["signal"], t["scale"], t["location"], t["statistic"], t["direction"]
    pos = None if sc == 1 else ((f"Q3.{s}.2" if sc == 2 else f"Q4.{s}.4"), str(lo))
    return {"F1_signal": ("Q1", s), "F2_size": (f"Q2.{s}", str(sc)), "F3_position": pos,
            "F4_statistic": (f"Q6.{s}", st),
            "F5_direction": (f"Q7.{s}.{sc}.{lo}.{st}", "lower" if d > 0 else "higher")}


def state_text(summary: str, parent_line: str, block: bool) -> str:
    """parent_line = v19 E2/E1 text: '\\nPARENT (...)' + '\\nSEARCH STATE: ...'. block=False drops the SEARCH STATE part."""
    if not block:
        parent_line = parent_line.split("\nSEARCH STATE:")[0]
    return summary + parent_line


def family_A(probs: dict, cand_ids: list[int]) -> np.ndarray:
    """probs: qid -> {option: p}. Returns A[f, i] (5 x K), normalised over candidates, then mixed with uniform."""
    K = len(cand_ids)
    A = np.ones((len(FAMILIES), K))
    for i, c in enumerate(cand_ids):
        vk = value_keys(TEMPLATES[c])
        for f, fam in enumerate(FAMILIES):
            if vk[fam] is None:
                continue                              # L = 1 (no position question for scale 1)
            qid, opt = vk[fam]
            p = probs[qid]
            tot = sum(float(v) for v in p.values())
            A[f, i] = len(p) * float(p[opt]) / tot if tot > 0 else 1.0
    A = A / A.sum(axis=1, keepdims=True)
    return (1.0 - FLOOR_REL) * A + FLOOR_REL / K


def policy(A: np.ndarray, w: np.ndarray, t: float = T, eps: float = EPS) -> np.ndarray:
    s = (w[:, None] * np.log(A)).sum(axis=0) / t
    e = np.exp(s - s.max())
    return (1 - eps) * e / e.sum() + eps / A.shape[1]


def update(w: np.ndarray, A: np.ndarray, pi: np.ndarray, i: int, r: int, eta: float) -> np.ndarray:
    """P's weight update after evaluating candidate i (r = +1 improvement, -1 no improvement; invalid -> no call)."""
    lA = np.log(A)
    w = np.maximum(0.0, w + eta * r * (lA[:, i] - lA @ pi))
    return np.ones_like(w) if w.sum() <= 0 else W_SUM * w / w.sum()


def w0() -> np.ndarray:
    return np.ones(len(FAMILIES))   # sum 5 for P and P-fixed


def entropy(pi: np.ndarray) -> float:
    return float(-(pi * np.log(pi)).sum())


def r7a_policy(scores: np.ndarray, tau: float, eps: float = EPS) -> np.ndarray:
    """R7a: softmax(score / tau) with the same 5% floor; tau matched to P-fixed's mean entropy (dev_eval.match_tau)."""
    s = np.asarray(scores, float) / tau
    e = np.exp(s - s.max())
    return (1 - eps) * e / e.sum() + eps / len(s)
