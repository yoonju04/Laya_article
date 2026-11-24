"""Offline label calculator. Requires NumPy, SciPy and threadpoolctl.

THE label definition of exp-laya-ft (research/laya_ft_plan.md §2, adopted 2026-11-22). User-provided file
(sha256 cbce2824bb07a80a359afcd7339221eefaf667728ac1962b769a3bb8364baae2), with three user-specified changes,
each marked [change N] below:
  1. Q2: per scale n in {1,2,4,8}, the MEAN over the n locations of the per-location score (weights summed over the
     four statistics), then normalised across the four scales. (Original: raw sum over locations.)
  2. Q7: only for cells (signal, scale, location, statistic) whose permutation-corrected weight > 0; options are only
     ['lower', 'higher'] = direction of change of the ORIGINAL atomic margin when the feature increases (sign of the
     rank correlation). (Original: every cell, plus a 'no effect' option.) Rendering: experiments/laya_ft/questions.py,
     shared by training and evaluation.
  3. All weights 0 for a predicate: Q1-Q6 keep uniform labels, Q7 is omitted entirely (follows from change 2).
  4. (user decision 2026-11-22 22:22 PST, after labels batch 1) Q7 cap: per predicate at most Q7_CAP = 8 Q7 cells,
     those with the highest positive weights; ties broken by feature-axis position (signal, window, statistic),
     lowest first (q7_cells). Q1-Q6 still use all weights. Evaluation targets: laya_labels_eval.py (separate entry).

python -m experiments.laya_ft.laya_labels predicate.npz labels.json --seed 37
Input is one training system/spec/predicate only. Fields (no pickled objects):
features: [300, signals, 15, 4] from the existing PCHIP feature extractor,
  in whole/halves/quarters/eighths time order, then max/min/mean/slope.
atomic_margin: [300] temporal atomic margin, larger = condition better met.
feature_run_ids, margin_run_ids: aligned unique Sobol trajectory identifiers.
signals: unique input identifiers in feature-axis order.
system, spec, predicate, role, split: scalar strings. role is preserve
  (implication antecedent) or violate (consequent/ordinary positive predicate).
Assign roles upstream according to the parsed STL and the falsification goal.
Split/filter systems and similar models upstream. This module is downstream
of simulation and upstream of question rendering, token checks and shuffling.
Output is an intermediate target file, not Laya's serialized training format.

Source: preview.pdf Table 1 and Method; research_task_v4(1).md §2.1;
signal conditioning and role distinctions per accompanying project update.
Implementation choices: cellwise permutation quantiles; per-location mean for
scale probabilities [change 1]. Q7 conditions on signal/window/statistic and is
asked only where an association was detected [change 2].
Its target describes change in the original atomic margin as asked in Table 1.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.stats import rankdata
from threadpoolctl import threadpool_limits

N_RUNS = 300
N_PERM = 200
CUTOFF_Q = 0.95
STATS = ['max', 'min', 'mean', 'slope']
SCALES = [1, 2, 4, 8]
Q7_OPTIONS = ['lower', 'higher']          # [change 2] no 'no effect' option
Q7_CAP = 8                                # [change 4] at most 8 Q7 cells per predicate


def unit_ranks(values):
    ranks = rankdata(values, axis=0)
    ranks -= ranks.mean(axis=0)
    lengths = np.linalg.norm(ranks, axis=0)
    return ranks / np.where(lengths > 0, lengths, 1)


def probabilities(weights):
    weights = np.asarray(weights, dtype=float)
    total = weights.sum()
    if total == 0:
        return np.full(weights.shape, 1 / weights.size).tolist()
    return (weights / total).tolist()


def cell_index(n, loc):
    """Window-axis index of location loc (1-based) at scale n: 0 | 1,2 | 3..6 | 7..14."""
    return n + loc - 2


def _check(data):
    meta = {k: str(data[k].item()) for k in
            ('system', 'spec', 'predicate', 'role', 'split')}
    if meta['role'] not in ('preserve', 'violate'):
        raise ValueError('Expected explicit predicate role')
    signals = data['signals'].tolist()
    if not isinstance(signals, list) or not signals or not all(
            isinstance(s, str) and s for s in signals) or len(set(signals)) != len(signals):
        raise ValueError('Expected unique signal names')
    x = np.asarray(data['features'], dtype=float)
    y = np.asarray(data['atomic_margin'], dtype=float)
    ids = data['feature_run_ids']
    if (ids.shape != (N_RUNS,) or np.unique(ids).size != N_RUNS or
            not np.array_equal(ids, data['margin_run_ids'])):
        raise ValueError('Expected 300 aligned unique trajectory IDs')
    shape = (len(signals), 15, 4)
    if x.shape != (N_RUNS, *shape) or y.shape != (N_RUNS,):
        raise ValueError('Unexpected feature or margin shape')
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError('Nonfinite features or margins')
    return meta, signals, x, y


def q7_cells(weights, cap=Q7_CAP):
    """[change 4] Cells (signal i, window idx, statistic k) with weight > 0, top `cap` by weight.
    Tie-break: equal weights are ordered by feature-axis position (signal, window idx, statistic), lowest first.
    Returned in feature-axis order."""
    cand = [(-float(weights[i, w, k]), i, w, k) for i, w, k in zip(*np.nonzero(weights > 0))]
    kept = sorted(cand)[:cap]
    return sorted((i, w, k) for _, i, w, k in kept), len(cand)


def _compute(meta, signals, x, y, seed):
    shape = (len(signals), 15, 4)
    xr = unit_ranks(x.reshape(N_RUNS, -1))
    yr = unit_ranks(y)
    rng = np.random.default_rng(seed)
    permuted = np.column_stack([rng.permutation(yr) for _ in range(N_PERM)])
    with threadpool_limits(limits=1, user_api='blas'):
        corr = (xr.T @ yr).reshape(shape)
        null = np.abs(xr.T @ permuted)
    cutoff = np.quantile(null, CUTOFF_Q, axis=1).reshape(shape)
    weights = np.maximum(0, np.abs(corr) - cutoff)
    rows = []

    def add(q, options, values, **context):
        rows.append(dict(question=q, context=context, options=options,
                         probabilities=probabilities(values)))

    loc_of = {cell_index(n, loc): (n, loc) for n in SCALES for loc in range(1, n+1)}
    kept, n_cand = q7_cells(weights)
    add('Q1', signals, weights.sum(axis=(1, 2)))
    for i, (signal, grid, correlations) in enumerate(zip(signals, weights, corr)):
        # per-location scores at each scale (weights summed over the four statistics)
        groups = [grid[n-1:2*n-1].sum(axis=1) for n in SCALES]
        add('Q2', SCALES, [g.mean() for g in groups], signal=signal)     # [change 1] mean, not sum
        for q, n, group in zip(['Q3', 'Q4', 'Q5'], SCALES[1:], groups[1:]):
            add(q, list(range(1, n+1)), group, signal=signal, scale=n)
        add('Q6', STATS, grid.sum(axis=0), signal=signal)
        for (_i, idx, k) in (c for c in kept if c[0] == i):           # [change 2]/[3]/[4] detected, capped
            n, loc = loc_of[idx]
            sign = np.sign(correlations[idx, k])
            add('Q7', Q7_OPTIONS, [sign < 0, sign > 0], signal=signal,
                scale=n, location=loc, statistic=STATS[k])
    return dict(**meta, seed=seed, direction_target='atomic_margin',
                all_zero=bool(not weights.any()), scores=weights.tolist(),
                q7_candidates=n_cand, q7_cap=Q7_CAP, questions=rows)


def labels(data, seed):
    """Training targets. Refuses every split except 'train' (evaluation: laya_labels_eval.eval_labels)."""
    meta, signals, x, y = _check(data)
    if meta['split'] != 'train':
        raise ValueError('Expected training split and explicit predicate role')
    return _compute(meta, signals, x, y, seed)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--seed', type=int, required=True)
    args = parser.parse_args()
    with np.load(args.input, allow_pickle=False) as data:
        result = labels(data, args.seed)
    with args.output.open('x', encoding='utf-8') as handle:
        json.dump(result, handle, ensure_ascii=False, allow_nan=False)
