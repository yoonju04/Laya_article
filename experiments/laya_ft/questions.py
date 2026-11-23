"""Question rendering for laya_labels.py rows -> Laya choice questions. ONE renderer for training rows and for
evaluation prompts (user change 2, 2026-11-22): Q7 is always rendered with exactly the options ['lower', 'higher'].

Only spec / condition text, signal names and time windows go into the text. No robustness, margin, score, weight or
simulation result is ever rendered (they exist only as gold probabilities of training rows).
The state (model encoding) is owned by the encoding worker and combined with these questions by the row builder.
"""
from __future__ import annotations

from .laya_labels import Q7_OPTIONS, SCALES, STATS

STAT_TEXT = {"max": "maximum value of the signal over the window", "min": "minimum value of the signal over the window",
             "mean": "mean value of the signal over the window",
             "slope": "slope: (value at window end - value at window start) / window length"}
SCALE_TEXT = {1: "the whole run as one window", 2: "halves of the run (2 windows)", 4: "quarters of the run (4 windows)",
              8: "eighths of the run (8 windows)"}
Q7_TEXT = {"lower": "lower: the condition becomes less well met (closer to failing)",
           "higher": "higher: the condition becomes better met (further from failing)"}
assert list(Q7_TEXT) == Q7_OPTIONS


def window(T, n, loc):
    w = T / n
    return round((loc - 1) * w, 6), round(loc * w, 6)


def _w(a, b):
    return f"[{a:g}, {b:g}] s"


GOAL_STYLE = "short-v2 (2026-11-23)"   # v1 repeated the whole STL, which the state header (SPEC: ...) already carries


def goal(stl, pred_text, role):
    """Question prefix shared by training rows and evaluation prompts. The full requirement `stl` is NOT repeated here:
    it is in the state header (`SPEC: <stl>`, encode.compact_header); only the condition the question is about."""
    want = "hold" if role == "preserve" else "fail"
    return f"Condition {pred_text} of the SPEC: a violation needs it to {want}."


def q_key(pred, q, ctx):
    parts = [pred, q] + [str(ctx[k]) for k in ("signal", "scale", "location", "statistic") if k in ctx]
    return ".".join(parts)


def render_question(q, ctx, options, g, T):
    """One Laya choice question (dict with type/instructions/criteria) for label question q with context ctx."""
    if q == "Q1":
        return dict(type="choice", instructions=f"{g} Which input signal (controlled by the tester) most influences "
                    "how well this condition is met?", criteria={s: f"input signal {s}" for s in options})
    s = ctx["signal"]
    if q == "Q2":
        return dict(type="choice", instructions=f"{g} For input signal {s}: at which time scale does the signal most "
                    "influence this condition (judged per window)?",
                    criteria={str(n): SCALE_TEXT[n] for n in options})
    if q in ("Q3", "Q4", "Q5"):
        n = ctx["scale"]
        return dict(type="choice", instructions=f"{g} For input signal {s}, with the run split into {n} equal windows: "
                    "which window most influences this condition?",
                    criteria={str(k): f"window {k}: {_w(*window(T, n, k))}" for k in options})
    if q == "Q6":
        return dict(type="choice", instructions=f"{g} Which property of input signal {s} most influences this "
                    "condition?", criteria={f: STAT_TEXT[f] for f in options})
    if q == "Q7":
        assert list(options) == Q7_OPTIONS, options
        a, b = window(T, ctx["scale"], ctx["location"])
        return dict(type="choice", instructions=f"{g} If the {ctx['statistic']} of input signal {s} over {_w(a, b)} "
                    "increases, does the margin of this condition (how well it is met) get lower or higher?",
                    criteria={o: Q7_TEXT[o] for o in Q7_OPTIONS})
    raise ValueError(q)


def render_eval_q7(stl, pred_text, role, T, signal, scale, location, statistic):
    """Evaluation-side Q7 (no gold): identical text and options to the training rendering."""
    ctx = dict(signal=signal, scale=scale, location=location, statistic=statistic)
    return render_question("Q7", ctx, Q7_OPTIONS, goal(stl, pred_text, role), T)


def render(label: dict, stl: str, pred_text: str, T: float):
    """label = laya_labels.labels() output. Returns (questions, gold) keyed alike, for Laya JSONL rows."""
    g = goal(stl, pred_text, label["role"])
    qs, gold = {}, {}
    for r in label["questions"]:
        k = q_key(label["predicate"], r["question"], r["context"])
        qs[k] = render_question(r["question"], r["context"], r["options"], g, T)
        gold[k] = {"probabilities": {str(o): float(p) for o, p in zip(r["options"], r["probabilities"])}}
    return qs, gold


# ---- brake-state questions (state_labels.py rows); ONE renderer for training and evaluation
STATE_Q = {"state_braking": "While braking, how much does changing the driver throttle change the margin of this condition?",
           "state_post_release": "After brake release, how much does changing the driver throttle change the margin of this condition?",
           "state_rank_braking": "While braking, which pedal change moves the margin of this condition more: the driver throttle or the brake?"}
STATE_PHRASE = {"state_braking": "while braking", "state_post_release": "after brake release", "state_rank_braking": "while braking"}
STATE_CRIT = {"no effect": "no effect: changing the throttle does not change the margin",
              "small effect": "small effect: the margin changes a little",
              "large effect": "large effect: the margin changes a lot",
              "throttle": "the driver throttle moves the margin more", "brake": "the brake pedal moves the margin more",
              "neither": "neither pedal change moves the margin"}


def render_state_question(qtype, options, stl, pred_text, role):
    return dict(type="choice", instructions=f"{goal(stl, pred_text, role)} {STATE_Q[qtype]}",
                criteria={o: STATE_CRIT[o] for o in options})
