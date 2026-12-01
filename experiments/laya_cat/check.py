"""Pre-simulation shape check for the 32 categories (EXPLORATORY, user t605u step 1). No simulation, no MATLAB, no
spec, no robustness: only the PCHIP input waveforms the simulator would receive (arch.input_table; the spec argument
"AT1" only selects the AT model's input format, which is identical for every AT spec).

Rules (fixed in the same commit as categories.py v1, before this check was ever run):
  * 20 samples per category from stream 20700 (categories.STREAM_CHECK), sample i = 0..19.
  * Waveforms on the 0.05 s grid, normalised per signal (throttle / 100, brake / 325).
    Distance = RMS over the grid (combined categories: over the concatenated throttle and brake curves).
  * Levels compared: throttle shapes (8; 80 samples each, pooled over brake), brake shapes (4; 160 each, pooled over
    throttle), and the 32 combined categories (20 each).
  * Metrics: centroid (mean-waveform) RMS distance for every pair; within-category spread (mean RMS distance from the
    samples to their own centroid); mean pairwise sample distance within vs between; leave-one-out nearest-centroid
    confusion (fraction of A's samples nearer to B's centroid than to A's own leave-one-out centroid).
  * NEAR-IDENTICAL flag for a pair: centroid distance < 0.10 OR confusion > 0.10 in either direction.
    A flagged pair is fixed by changing boundaries (preferred) or merging, documented, and committed as a new version;
    the v1 commit stays untouched.
  * Description check: every one-line description must hold, as written, for every one of the 20 samples (predicates
    below). A failing description is reworded (the generator is not changed for wording) and committed as a new version.

  python -m experiments.laya_cat.check           # writes results/laya_cat/check_<ver>.json and check_overlay_<ver>.png
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

from . import categories as C

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "laya_cat"
N_CHECK = 20
D_MIN, CONF_MAX = 0.10, 0.10


def waveforms(U):
    from experiments.sf import arch
    tabs = [arch.input_table("AT1", u) for u in U]
    ts = tabs[0][:, 0]
    return ts, np.stack([t[:, 1] for t in tabs]), np.stack([t[:, 2] for t in tabs])


def rms(a, b):
    return float(np.sqrt(np.mean((a - b) ** 2)))


def level_metrics(X, labels, names):
    """X: (n, g) normalised curves; labels: int level per row."""
    L = len(names)
    cent = np.stack([X[labels == k].mean(0) for k in range(L)])
    D = np.array([[rms(cent[a], cent[b]) for b in range(L)] for a in range(L)])
    W = [float(np.mean([rms(x, cent[k]) for x in X[labels == k]])) for k in range(L)]
    # LOO nearest-centroid confusion
    conf = np.zeros((L, L))
    for k in range(L):
        idx = np.where(labels == k)[0]
        for i in idx:
            own = (cent[k] * len(idx) - X[i]) / (len(idx) - 1)
            d = [rms(X[i], own) if j == k else rms(X[i], cent[j]) for j in range(L)]
            conf[k, int(np.argmin(d))] += 1
        conf[k] /= len(idx)
    # mean pairwise sample distance within vs between (subsample at most 40 per level to bound cost)
    rng = np.random.default_rng(0)
    sub = {k: rng.choice(np.where(labels == k)[0], min(40, int((labels == k).sum())), replace=False) for k in range(L)}
    pw = np.zeros((L, L))
    for a in range(L):
        for b in range(a, L):
            ds = [rms(X[i], X[j]) for i in sub[a] for j in sub[b] if not (a == b and j <= i)]
            pw[a, b] = pw[b, a] = float(np.mean(ds))
    flags = []
    for a in range(L):
        for b in range(a + 1, L):
            if D[a, b] < D_MIN or conf[a, b] > CONF_MAX or conf[b, a] > CONF_MAX:
                flags.append(dict(a=names[a], b=names[b], centroid_rms=D[a, b], conf_ab=conf[a, b], conf_ba=conf[b, a]))
    off = D[~np.eye(L, dtype=bool)]
    within = np.diag(pw); between = pw[~np.eye(L, dtype=bool)]
    a_min, b_min = np.unravel_index(np.argmin(np.where(np.eye(L, dtype=bool), np.inf, D)), D.shape)
    return dict(names=names, centroid_rms=D.round(4).tolist(), within_spread=np.round(W, 4).tolist(),
                pairwise_within=within.round(4).tolist(), pairwise_between_mean=float(between.mean()),
                pairwise_within_mean=float(within.mean()), centroid_rms_min=float(off.min()),
                closest_pair=[names[a_min], names[b_min]], centroid_rms_mean=float(off.mean()),
                loo_accuracy=np.diag(conf).round(4).tolist(), confusion=conf.round(4).tolist(), flags=flags)


# ---------------------------------------------------------------- description predicates (same facts as the text)
def _q(ts):
    return [(ts >= a - 1e-9) & (ts <= b + 1e-9) for a, b in ((0, 12.5), (12.5, 25), (25, 37.5), (37.5, 50))]


def _slope(ts, x, a, b):
    ia, ib = int(np.argmin(np.abs(ts - a))), int(np.argmin(np.abs(ts - b)))
    return (x[ib] - x[ia]) / (b - a)


def _in(x, lo, hi, tol=1e-6):
    return bool(np.all(x >= lo - tol) and np.all(x <= hi + tol))


def _seg(ts, a, b):
    return (ts >= a - 1e-9) & (ts <= b + 1e-9)


K = C.T_KNOTS


def check_t(kind, ts, x):
    Q = _q(ts); lo, mi, hi = C.T_BAND["low"], C.T_BAND["mid"], C.T_BAND["high"]
    qs = [_slope(ts, x, a, b) for a, b in ((0, 12.5), (12.5, 25), (25, 37.5), (37.5, 50))]
    if kind.startswith("const_"):
        band = {"const_low": lo, "const_mid": mi, "const_high": hi}[kind]
        return all(band[0] - 1e-6 <= x[q].mean() <= band[1] + 1e-6 for q in Q) and np.ptp(x) < 7 and max(map(abs, qs)) <= 0.5
    if kind == "ramp_up":    # v2 wording: 0-33 at 0s, 67-100 at 50s (v1 said 0-30 / 70-100)
        return all(s > 0 for s in qs) and _in(x[:1], 0, 33) and _in(x[-1:], 67, 100)
    if kind == "ramp_down":
        return all(s < 0 for s in qs) and _in(x[:1], 67, 100) and _in(x[-1:], 0, 33)
    if kind == "high_early":
        m = _seg(ts, K[1], K[2])
        return _in(x[_seg(ts, 0, K[1])], *hi) and _in(x[_seg(ts, K[2], 50)], *lo) and bool(np.all(np.diff(x[m]) <= 1e-9))
    if kind == "high_late":
        m = _seg(ts, K[4], K[5])
        return _in(x[_seg(ts, 0, K[4])], *lo) and _in(x[_seg(ts, K[5], 50)], *hi) and bool(np.all(np.diff(x[m]) >= -1e-9))
    if kind == "high_middle":
        return (_in(x[_seg(ts, 0, K[1])], *lo) and _in(x[_seg(ts, K[2], K[4])], *hi) and _in(x[_seg(ts, K[5], 50)], *lo)
                and bool(np.all(np.diff(x[_seg(ts, K[1], K[2])]) >= -1e-9)) and bool(np.all(np.diff(x[_seg(ts, K[4], K[5])]) <= 1e-9)))
    raise ValueError(kind)


def check_b(kind, ts, x):
    Q = _q(ts)
    if kind == "off":
        return float(np.abs(x).max()) == 0.0
    if kind == "early":
        a = _seg(ts, 0, 25)
        return (_in(x[:1], *C.B_ON) and int(np.argmax(x)) == 0 and bool(np.all(np.diff(x[a]) <= 1e-9))
                and float(np.abs(x[_seg(ts, 25, 50)]).max()) < 1e-9 and _slope(ts, x, 0, 12.5) < 0)
    if kind == "late":
        a = _seg(ts, 25, 50)
        return (float(np.abs(x[_seg(ts, 0, 25)]).max()) < 1e-9 and bool(np.all(np.diff(x[a]) >= -1e-9))
                and _in(x[-1:], *C.B_ON) and int(np.argmax(x)) == len(x) - 1)
    if kind == "weak":
        return all(C.B_WEAK[0] - 1e-6 <= x[q].mean() <= C.B_WEAK[1] + 1e-6 for q in Q) and np.ptp(x) < 11 and x.min() > 0
    raise ValueError(kind)


def plot(ts, T, B, cats, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axs = plt.subplots(8, 4, figsize=(16, 22), sharex=True)
    for c in cats:
        ax = axs[c["t_idx"], c["b_idx"]]; ax2 = ax.twinx()
        sl = slice(c["idx"] * N_CHECK, (c["idx"] + 1) * N_CHECK)
        for x in T[sl]:
            ax.plot(ts, x, color="tab:blue", lw=0.7, alpha=0.6)
        for x in B[sl]:
            ax2.plot(ts, x, color="tab:red", lw=0.7, alpha=0.6)
        ax.set_ylim(-3, 103); ax2.set_ylim(-10, 335)
        for k in (12.5, 25, 37.5):
            ax.axvline(k, color="0.85", lw=0.6, zorder=0)
        ax.set_title(f"{c['idx']}: {c['t']} | {c['b']}", fontsize=9)
        ax.tick_params(labelsize=7, colors="tab:blue"); ax2.tick_params(labelsize=7, colors="tab:red")
    fig.suptitle(f"laya_cat categories {C.VERSION}: 20 samples each (stream {C.STREAM_CHECK}); "
                 "blue = throttle [0,100] (left), red = brake [0,325] (right); PCHIP 0.05 s", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.98)); fig.savefig(path, dpi=90); plt.close(fig)


def main():
    sys.path.insert(0, str(ROOT))
    ver = C.VERSION.split()[0]
    cats = C.categories()
    U = np.concatenate([C.samples(c["idx"], N_CHECK, C.STREAM_CHECK) for c in cats])
    ts, T, B = waveforms(U)
    cat_lab = np.repeat(np.arange(32), N_CHECK)
    t_lab, b_lab = cat_lab // 4, cat_lab % 4
    Tn, Bn = T / C.T_MAX, B / C.B_MAX
    res = dict(version=C.VERSION, n_per_category=N_CHECK, stream=C.STREAM_CHECK, rule=dict(centroid_rms_min=D_MIN, confusion_max=CONF_MAX),
               inputs_sha256=hashlib.sha256(np.round(U, 12).tobytes()).hexdigest(),
               throttle=level_metrics(Tn, t_lab, [k for k, _, _ in C.THROTTLE]),
               brake=level_metrics(Bn, b_lab, [k for k, _, _ in C.BRAKE]),
               combined=level_metrics(np.concatenate([Tn, Bn], 1), cat_lab, [c["key"] for c in cats]))
    # combined distance = RMS over the concatenated curves (each signal normalised): sqrt((dT^2 + dB^2) / 2)
    desc = {}
    for c in cats:
        sl = range(c["idx"] * N_CHECK, (c["idx"] + 1) * N_CHECK)
        ft = [i - sl.start for i in sl if not check_t(c["t"], ts, T[i])]
        fb = [i - sl.start for i in sl if not check_b(c["b"], ts, B[i])]
        desc[c["key"]] = dict(throttle_fail=ft, brake_fail=fb)
    res["description_check"] = desc
    res["description_failures"] = {k: v for k, v in desc.items() if v["throttle_fail"] or v["brake_fail"]}
    # quarter stats per category (min-max over the 20 samples), for the record
    qs = {}
    for c in cats:
        sl = slice(c["idx"] * N_CHECK, (c["idx"] + 1) * N_CHECK)
        row = {}
        for nm, X in (("throttle", T[sl]), ("brake", B[sl])):
            row[nm] = [dict(mean=[round(float(min(x[q].mean() for x in X)), 1), round(float(max(x[q].mean() for x in X)), 1)],
                            max=[round(float(min(x[q].max() for x in X)), 1), round(float(max(x[q].max() for x in X)), 1)],
                            min=[round(float(min(x[q].min() for x in X)), 1), round(float(max(x[q].min() for x in X)), 1)])
                       for q in _q(ts)]
        qs[c["key"]] = row
    res["quarter_stats_range"] = qs
    OUT.mkdir(parents=True, exist_ok=True)
    png = OUT / f"check_overlay_{ver}.png"
    plot(ts, T, B, cats, png)
    (OUT / f"check_{ver}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    summ = dict(version=C.VERSION, png=str(png.relative_to(ROOT)),
                **{f: dict(centroid_rms_min=res[f]["centroid_rms_min"], closest_pair=res[f]["closest_pair"],
                           within_mean=round(res[f]["pairwise_within_mean"], 4), between_mean=round(res[f]["pairwise_between_mean"], 4),
                           loo_acc_min=min(res[f]["loo_accuracy"]), flags=res[f]["flags"]) for f in ("throttle", "brake", "combined")},
                description_failures=res["description_failures"])
    print(json.dumps(summ, indent=1, ensure_ascii=False, default=float))


if __name__ == "__main__":
    main()
