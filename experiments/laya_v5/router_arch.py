"""S1 router + input editor for ARCH first-counterexample search (user t473u steps 2-4; research/laya_v5_arch_ab_prereg.md).

No training. Reads a probability TABLE produced by the six S1 family models on experiments.laya_v5.arch_questions rows
(each family model infers independently). Table row key = (spec, predicate, qid); value = {option: probability}.
Table `source` must be 'S1' for real B runs; 'S0', 'BASE' or 'PLACEHOLDER' tables are for development only.

Candidate = (spec, condition, signal, window, statistic, direction), sampled per call:
  condition ~ uniform over the spec's atomic conditions (rows of different conditions / roles are never mixed);
  signal    ~ F1  P(p.Q1)                         (weights, never argmax)
  scale     ~ F2  P(p.Q2.<sig>)                   (weights)
  location  : scale 1 -> 1 (no position question); 2 -> F3 Q3; 4 -> F3 Q4; 8 -> F3 Q5 (only that scale's table)
  statistic ~ F4  P(p.Q6.<sig>)                   (Q6 is per signal: the same table serves every window of the signal
                                                   and is NOT recorded as a per-window prediction)
  direction : F5  P(p.Q7.<sig>.<scale>.<loc>.<stat>) = P(margin lower | feature up), P(margin higher | feature up).
              Labels (laya_labels._compute) are the sign of the rank correlation of the feature with the ORIGINAL atomic
              margin, not re-oriented by role (specs.py). A violation wants: role 'violate' -> margin DOWN, role
              'preserve' -> margin UP. So P(increase feature) = P(lower) for 'violate', P(higher) for 'preserve';
              direction = +1 (increase) with that probability, else -1 (sampled, not argmax).
F6 (brake-state questions) is OFF: its probabilities are only copied into the candidate log, never used to score.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from ..laya_ft import questions as QR
from ..laya_ft.laya_labels import SCALES, STATS
from ..sf import arch
from . import arch_questions as AQ

LOC_Q = {2: "Q3", 4: "Q4", 8: "Q5"}
VALID_SOURCES = ("S1", "S0", "BASE", "PLACEHOLDER")


class ProbTable:
    def __init__(self, rows, source: str):
        assert source in VALID_SOURCES, source
        self.source = source
        self.p: dict[tuple, dict] = {}
        for r in rows:
            k = (r["spec"], r["predicate"], r["qid"])
            assert k not in self.p, f"duplicate row {k}"
            pr = {str(o): float(v) for o, v in r["probabilities"].items()}
            s = sum(pr.values())
            assert s > 0 and all(v >= 0 for v in pr.values()), k
            self.p[k] = {o: v / s for o, v in pr.items()}

    def get(self, spec, pred, qid) -> dict:
        return self.p[(spec, pred, qid)]

    def has(self, spec, pred, qid) -> bool:
        return (spec, pred, qid) in self.p

    @classmethod
    def from_predictions(cls, q_dir: Path, pred_files: dict, source: str):
        """q_dir = arch_questions output; pred_files = {family: path to ft_eval output in the SAME row order}."""
        rows = []
        for fam, pf in pred_files.items():
            qs = [json.loads(l)["meta"] for l in open(Path(q_dir) / f"{fam}.jsonl", encoding="utf-8")]
            ps = [json.loads(l) for l in open(pf, encoding="utf-8")]
            assert len(qs) == len(ps), (fam, len(qs), len(ps))
            for m, p in zip(qs, ps):
                assert m["qid"] == p["qid"], (m["qid"], p["qid"])
                rows.append(dict(spec=m["spec"], predicate=m["predicate"], qid=m["qid"], probabilities=p["probabilities"]))
        return cls(rows, source)

    @classmethod
    def placeholder(cls, specs, seed=0, kind="dirichlet"):
        """DEVELOPMENT ONLY: same schema as a real table, made-up probabilities (labelled PLACEHOLDER)."""
        rng = np.random.default_rng(seed)
        rows = []
        for spec in specs:
            for c, _fam, qid, qd, _ctx in AQ.questions_for(spec):
                opts = list(qd["criteria"])
                w = np.ones(len(opts)) / len(opts) if kind == "uniform" else rng.dirichlet(np.ones(len(opts)))
                rows.append(dict(spec=spec, predicate=c["predicate"], qid=qid, probabilities=dict(zip(opts, w))))
        return cls(rows, "PLACEHOLDER")


def _draw(rng, probs: dict):
    opts = list(probs)
    w = np.array([probs[o] for o in opts], float)
    return opts[int(rng.choice(len(opts), p=w / w.sum()))]


class Router:
    def __init__(self, spec: str, table: ProbTable, use_f6: bool = False):
        if use_f6:
            raise NotImplementedError("F6 is switched off in the first experiment (pre-registration); later version only")
        self.spec, self.t = spec, table
        self.model = arch.SPECS[spec]["model"]
        self.conds = AQ.conditions(spec)
        self.sigs = AQ.PORTS[self.model]["inputs"]
        self.T = arch.MODELS_I1[self.model]["T"]
        self.q7_cache: dict[tuple, dict] = {}
        self.n_q7_lookups = 0

    def q7(self, cond, sig, scale, loc, stat) -> tuple[dict, dict]:
        """Constructed Q7 question for (condition, signal, window, statistic) + its probabilities (cached)."""
        key = (cond["predicate"], sig, scale, loc, stat)
        self.n_q7_lookups += 1
        if key not in self.q7_cache:
            stl = AQ._ren(arch.SPECS[self.spec]["stl"], self.model)
            qd = QR.render_eval_q7(stl, cond["text"], cond["role"], self.T, sig, scale, loc, stat)
            qid = QR.q_key(cond["predicate"], "Q7", dict(signal=sig, scale=scale, location=loc, statistic=stat))
            self.q7_cache[key] = (qd, self.t.get(self.spec, cond["predicate"], qid))
        return self.q7_cache[key]

    def sample(self, rng) -> dict:
        c = self.conds[int(rng.integers(len(self.conds)))]
        p = c["predicate"]
        g = lambda qid: self.t.get(self.spec, p, qid)
        sig = _draw(rng, g(f"{p}.Q1"))
        scale = int(_draw(rng, g(f"{p}.Q2.{sig}")))
        loc = 1 if scale == 1 else int(_draw(rng, g(f"{p}.{LOC_Q[scale]}.{sig}.{scale}")))
        stat = _draw(rng, g(f"{p}.Q6.{sig}"))
        _qd, pq7 = self.q7(c, sig, scale, loc, stat)
        p_up = pq7["lower"] if c["role"] == "violate" else pq7["higher"]
        direction = 1 if rng.random() < p_up else -1
        a, b = QR.window(self.T, scale, loc)
        f6 = {k: self.t.get(self.spec, p, f"{p}.{k}") for k in AQ.STATE_Q if self.t.has(self.spec, p, f"{p}.{k}")}
        return dict(spec=self.spec, predicate=p, condition=c["text"], role=c["role"], signal=sig,
                    signal_index=self.sigs.index(sig), scale=scale, location=loc, window=(a, b), statistic=stat,
                    stat_table="per-signal (Q6)", direction=direction, p_increase=float(p_up),
                    f6_logged_only=f6, table_source=self.t.source)


# ------------------------------------------------------------------ editor: candidate -> control points
def _block(spec, j):
    m = arch.MODELS_I1[arch.SPECS[spec]["model"]]
    k0 = sum(s[3] for s in m["signals"][:j])
    return k0, m["signals"][j][3], m["T"], m["signals"][j][1], m["signals"][j][2]


def influence_knots(T, k, a, b):
    """Control points whose time lies in [a, b]; if none, the two knots bracketing the window (PCHIP between them
    decides the window). Knot times = linspace(0, T, k) (arch.control_points)."""
    t = np.linspace(0.0, T, k)
    idx = [i for i in range(k) if a - 1e-9 <= t[i] <= b + 1e-9]
    if not idx:
        left = max(i for i in range(k) if t[i] < a)
        idx = [left, left + 1]
    return idx, t


def apply_edit(spec, u, cand, delta):
    """Unit-space edit of ONE signal block (all other coordinates unchanged), magnitude delta (unit = fraction of the
    signal's physical range), sign = cand['direction']:
      mean : every influence knot += s*delta
      max  : s=+1 raise the highest influence knot by delta;  s=-1 lower every influence knot by delta
      min  : s=-1 lower the lowest influence knot by delta;   s=+1 raise every influence knot by delta
      slope: knot nearest the window end += s*delta/2, knot nearest the window start -= s*delta/2 (if they coincide,
             the bracketing pair below/above the window is used)
    then clip to [0, 1] (input bounds)."""
    u2 = np.array(u, float).copy()
    k0, k, T, _lo, _hi = _block(spec, cand["signal_index"])
    a, b = cand["window"]
    idx, t = influence_knots(T, k, a, b)
    s, v = cand["direction"], u2[k0:k0 + k]
    st = cand["statistic"]
    if st == "mean":
        v[idx] += s * delta
    elif st == "max":
        if s > 0:
            v[idx[int(np.argmax(v[idx]))]] += delta
        else:
            v[idx] -= delta
    elif st == "min":
        if s < 0:
            v[idx[int(np.argmin(v[idx]))]] -= delta
        else:
            v[idx] += delta
    elif st == "slope":
        ia, ib = int(np.argmin(np.abs(t - a))), int(np.argmin(np.abs(t - b)))
        if ia == ib:
            ia, ib = max(i for i in range(k) if t[i] <= a + 1e-9), min(i for i in range(k) if t[i] >= b - 1e-9)
            if ia == ib:
                ia, ib = max(ia - 1, 0), min(ib + 1, k - 1)
        v[ib] += s * delta / 2
        v[ia] -= s * delta / 2
    else:
        raise ValueError(st)
    u2[k0:k0 + k] = np.clip(v, 0.0, 1.0)
    return u2


def window_stat(spec, u, j, a, b, stat):
    """Statistic of the ACTUAL simulator input (arch.input_table: PCHIP of the clipped control points, sampled every
    0.05 s, physical units) over [a, b]; definitions as v4_features (slope = (x(b) - x(a)) / (b - a))."""
    tab = arch.input_table(spec, u)
    ts, x = tab[:, 0], tab[:, 1 + j]
    msk = (ts >= a - 1e-9) & (ts <= b + 1e-9)
    if stat == "max":
        return float(x[msk].max())
    if stat == "min":
        return float(x[msk].min())
    if stat == "mean":
        return float(x[msk].mean())
    ia, ib = int(np.argmin(np.abs(ts - a))), int(np.argmin(np.abs(ts - b)))
    return float((x[ib] - x[ia]) / (b - a))


EPS_FRAC = 0.01        # effective change >= 1 % of the signal's physical range (slope: per window length)


def check_edit(spec, u0, u1, cand):
    j = cand["signal_index"]
    _k0, _k, _T, lo, hi = _block(spec, j)
    a, b = cand["window"]
    s0, s1 = window_stat(spec, u0, j, a, b, cand["statistic"]), window_stat(spec, u1, j, a, b, cand["statistic"])
    eps = EPS_FRAC * (hi - lo) / ((b - a) if cand["statistic"] == "slope" else 1.0)
    moved = cand["direction"] * (s1 - s0)
    return dict(stat_before=s0, stat_after=s1, moved=moved, eps=eps, effective=bool(moved >= eps))


def make_edits(spec, router, bases, n, rng, seen, delta_range=(0.1, 0.3), max_tries=5, log=None):
    """n edit candidates; base inputs used round-robin. Each slot: sample candidate -> edit -> check the target
    statistic moved the intended way on the final trajectory and the point is new; else log and resample, at most
    max_tries attempts; a slot that still fails returns None (caller fills it with a regular GP candidate)."""
    out, info = [], []
    for i in range(n):
        base = bases[i % len(bases)]
        got = None
        for att in range(max_tries):
            c = router.sample(rng)
            d = float(rng.uniform(*delta_range))
            u1 = apply_edit(spec, base, c, d)
            chk = check_edit(spec, base, u1, c)
            key = np.round(u1, 12).tobytes()
            reason = None if chk["effective"] else "no_effective_change"
            if reason is None and key in seen:
                reason = "duplicate"
            rec = dict(slot=i, attempt=att, delta=d, reason=reason, **{k: c[k] for k in (
                "predicate", "role", "signal", "scale", "location", "statistic", "direction", "p_increase")}, **chk)
            if log is not None:
                log.append(rec)
            if reason is None:
                seen.add(key); got = (u1, dict(c, delta=d, **chk, attempts=att + 1)); break
        out.append(got)
    return out
