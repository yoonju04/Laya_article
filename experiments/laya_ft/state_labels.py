"""Brake-state-dependent throttle-effect labels (research/laya_ft_state_labels.md). Added to batch 1; the existing
Q1-Q7 labels (labels_batch1_v2_1, Q7 cap 8) are not touched.

  python -m experiments.laya_ft.state_labels CORPUS_DIR LABEL_DIR OUT_DIR [--check-only]

Why separate replay runs: in the frozen full-label sample (generator.design) only 0-4 of 150 brake-sampled runs per
batch model contain brake-then-release (3-cp PCHIP brake rarely falls back below threshold), so state questions get
their own runs (separate Sobol stream STATE_SOBOL_SEED0 + seed), never mixed into the full-label sample.

Per model, N_BASE base runs: throttle = 7-cp PCHIP as the full-label distribution; brake = one pulse (0 -> level over
RAMP s, hold, -> 0 over RAMP s, then 0 to the end). Per base run, 4 simulations from the same zero initial state:
  base | throttle change only inside the braking window | throttle change only inside the post-release window
  | brake change only inside the braking window (pedal ranking).
Windows have equal duration WIN_S; the change is +/-DELTA pedal units (sign per window from the base level) with
raised-cosine edges; the change actually applied after clipping to [0, 100] is recorded.
Brake state is classified from the actual brake input series: braking = brake > theta, theta = the model's interlock
threshold (RelationalOperator brake > brake_th; on/off thresholds equal, no hysteresis) when an interlock exists,
else theta = BRAKE_EPS (rule recorded per model); post-release = after the brake last falls to <= theta in a run that
had braking. For interlock models the interlock active state (RelOp output) is recorded separately from the brake input.
Observed vs base (answers only, never question input): driver throttle (inport and post-shaping), cruise command (if a
controller exists), final engine input, outputs, atomic margin change. Response window = [window start, T] (covers
lags / delays); the margin is evaluated on the predicate's own [a, b] (only samples >= window start can change).
CRITERIA below are fixed before any batch aggregation (committed first)."""
from __future__ import annotations

import argparse
import gzip
import json
import math
import warnings
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import qmc

from . import blocks as B
from . import generator as GEN
from . import specs as S
from .generator import GENERATOR_VERSION, INPUT_RANGES, N_CP, design, generate
from .graph import make_inputs, pchip_inputs

CRITERIA = dict(
    version="state-v1 (2026-11-22 PST)",
    N_BASE=12, STATE_SOBOL_SEED0=51000,
    brake_pulse=dict(onset_s=[1.0, 30.0], hold_s=[6.0, 12.0], level=[20.0, 80.0], ramp_s=0.5),
    BRAKE_EPS=0.5,               # theta when the model has no interlock: brake input > 0.5 (pedal units 0..100)
    WIN_S=4.0,                   # perturbation window length, both states
    BRAKE_WIN_OFFSET_S=1.0,      # braking window starts 1 s after the brake first exceeds theta
    POST_WIN_OFFSET_S=0.5,       # post-release window starts 0.5 s after the brake last falls to <= theta
    EDGE_S=0.25,                 # raised-cosine edge of the perturbation
    DELTA=20.0,                  # throttle (and brake) change, pedal units; sign + if base window mean <= 50 else -
    MIN_APPLIED=10.0,            # mean |applied change| over the window below this -> throttle did not change -> unmeasurable
    REACHED_ENGINE_EPS=0.2,      # max |delta engine input| over response window > 0.2 pedal units -> reached engine
    effect="e = |delta margin| / s_m * DELTA / mean|applied|, s_m = std of the predicate's atomic margin over the 300 "
           "full-label runs (floor 1e-9)",
    BINS=dict(none=[0.0, 0.01], small=[0.01, 0.10], large=[0.10, math.inf]),
    MIN_VALID=4,                 # valid comparisons per (predicate, state) below this -> unmeasurable
    answer="argmax of option weights; ties -> larger effect",
    rank_options=["throttle", "brake", "neither"], rank_rule="neither if both e < 0.01, else the larger e",
)
OPT = ["no effect", "small effect", "large effect"]
Q_BRAKING = "While braking, how much does changing the driver throttle change the margin of predicate {p}?"
Q_POST = "After brake release, how much does changing the driver throttle change the margin of predicate {p}?"
Q_RANK = "While braking, which pedal change moves the margin of predicate {p} more: the driver throttle or the brake?"


class _RecBuilder(GEN.Builder):
    """Records role -> block name (no rng use; graph identical to generator.generate, checked)."""
    def add(self, role, blk, *ins):
        n = super().add(role, blk, *ins)
        self.roles = getattr(self, "roles", {}); self.roles[role] = n
        return n


def instrumented(seed):
    rng = np.random.default_rng(10_000_003 * 7 + seed)
    slots = GEN.draw_slots(rng)
    b = _RecBuilder(seed, slots); g = b.build()
    assert g.to_mdl() == generate(seed).graph.to_mdl()
    R = getattr(b, "roles", {})
    thr_in, brk_in = g.inports[0], g.inports[1]
    if b.probe:
        driver, cmd, eng = b.probe["driver"], b.probe["cmd"], b.probe["engine_in"]
    else:
        driver = R.get("gate") or R.get("pedal_lag") or R.get("pedal_rl") or thr_in
        if slots["input"] == "driver_input_shaping" and "pedal_lag" in R:
            driver = R["pedal_lag"]
        cmd, eng = None, driver
    inter = None
    if slots["input"] == "throttle_brake_interlock":
        inter = dict(relop=R["brake_on"], theta=float(g.nodes[R["brake_th"]].p["value"]))
    return g, slots, dict(throttle_in=thr_in, brake_in=brk_in, driver=driver, cmd=cmd, engine_in=eng), inter


def _smooth_box(t, t0, t1, e):
    w = np.zeros_like(t)
    m = (t >= t0) & (t <= t1); w[m] = 1.0
    up = (t >= t0) & (t < t0 + e); w[up] = 0.5 - 0.5 * np.cos(np.pi * (t[up] - t0) / e)
    dn = (t > t1 - e) & (t <= t1); w[dn] = 0.5 - 0.5 * np.cos(np.pi * (t1 - t[dn]) / e)
    return w


def base_runs(seed, T, h):
    C = CRITERIA; P = C["brake_pulse"]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        u = qmc.Sobol(N_CP[0] + 3, scramble=True, seed=C["STATE_SOBOL_SEED0"] + seed).random(C["N_BASE"])
    lo, hi = INPUT_RANGES[0]
    thr = pchip_inputs(lo + u[:, :N_CP[0]] * (hi - lo), T, h)
    t = np.arange(thr.shape[1]) * h
    on = P["onset_s"][0] + u[:, 7] * (P["onset_s"][1] - P["onset_s"][0])
    hold = P["hold_s"][0] + u[:, 8] * (P["hold_s"][1] - P["hold_s"][0])
    lev = P["level"][0] + u[:, 9] * (P["level"][1] - P["level"][0])
    r = P["ramp_s"]
    brk = np.stack([lev[i] * np.clip(np.minimum((t - on[i]) / r, (on[i] + 2 * r + hold[i] - t) / r), 0, 1)
                    for i in range(len(on))])
    return t, np.clip(thr, lo, hi), brk, dict(onset=on.tolist(), hold=hold.tolist(), level=lev.tolist())


def classify(brk_row, theta, h):
    act = brk_row > theta
    if not act.any():
        return None
    i_on = int(np.argmax(act)); i_off = len(act) - int(np.argmax(act[::-1]))   # first sample after last active
    if i_off >= len(act):
        return dict(i_on=i_on, i_off=None)
    return dict(i_on=i_on, i_off=i_off)


def _bin(e):
    for k, (lo, hi) in CRITERIA["BINS"].items():
        if lo <= e < hi:
            return k
    return "large"


def aggregate(comps, models):
    """Fixed before batch aggregation (CRITERIA). One row per (system, spec, predicate, question) with >= MIN_VALID
    valid comparisons; otherwise an 'unmeasurable' record (excluded from training rows, never 'no effect')."""
    C = CRITERIA; by = defaultdict(list)
    for c in comps:
        by[(c["system"], c["spec"], c["predicate"], c["state"])].append(c)
    rows, unmeas = [], []
    keys = sorted({k[:3] for k in by})
    for sysn, spec, pred in keys:
        M = models[sysn]
        for st, q in (("braking", Q_BRAKING), ("post_release", Q_POST)):
            v = [c for c in by[(sysn, spec, pred, st)] if c["valid"]]
            base = dict(system=sysn, spec=spec, predicate=pred, brake_state=st, target_signal="throttle",
                        split=M["split"], parity=M["parity"])
            if len(v) < C["MIN_VALID"]:
                unmeas.append(dict(base, question_type=f"state_{st}", n_valid=len(v),
                                   reasons=dict(Counter(c["why"] for c in by[(sysn, spec, pred, st)] if not c["valid"]))))
                continue
            cnt = Counter(_bin(c["effect"]) for c in v)
            wts = [cnt["none"] / len(v), cnt["small"] / len(v), cnt["large"] / len(v)]
            ans = max(range(3), key=lambda j: (wts[j], j))
            rows.append(dict(base, question_type=f"state_{st}", question_template=q, options=OPT, weights=wts,
                             answer=OPT[ans], n_valid=len(v), median_effect=float(np.median([c["effect"] for c in v])),
                             reached_engine_frac=float(np.mean([c["reached_engine"] for c in v]))))
        tb = {c["run"]: c for c in by[(sysn, spec, pred, "braking")] if c["valid"]}
        bb = {c["run"]: c for c in by[(sysn, spec, pred, "braking_brake")] if c["valid"]}
        pairs = [(tb[r], bb[r]) for r in sorted(set(tb) & set(bb))]
        base = dict(system=sysn, spec=spec, predicate=pred, brake_state="braking", target_signal="throttle_vs_brake",
                    split=M["split"], parity=M["parity"])
        if len(pairs) < C["MIN_VALID"]:
            unmeas.append(dict(base, question_type="state_rank_braking", n_valid=len(pairs), reasons={"too few paired runs": 1}))
            continue
        lo = C["BINS"]["small"][0]
        pick = ["neither" if max(x["effect"], y["effect"]) < lo else ("throttle" if x["effect"] >= y["effect"] else "brake")
                for x, y in pairs]
        cnt = Counter(pick); opts = C["rank_options"]
        wts = [cnt[o] / len(pairs) for o in opts]
        rows.append(dict(base, question_type="state_rank_braking", question_template=Q_RANK, options=opts, weights=wts,
                         answer=opts[int(np.argmax(wts))], n_valid=len(pairs)))
    return rows, unmeas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus"); ap.add_argument("labels"); ap.add_argument("out")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    C = CRITERIA; out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    man = json.loads((Path(a.labels) / "leakage" / "manifest.json").read_text())
    systems = [x["system_id"] for x in man["systems"]][: a.limit or None]
    full = defaultdict(list)
    for x in map(json.loads, gzip.open(Path(a.labels) / "labels.jsonl.gz", "rt")):
        full[x["system"]].append(x)
    parity = json.loads(Path("results/laya_ft/parity_v2_1/parity_status.json").read_text())["batch1_coverage"]
    comps, rows, unmeas, models = [], [], [], {}
    for name in systems:
        seed = int(name[4:])
        rec = json.loads((Path(a.labels) / "leakage" / f"{name}.json").read_text())
        g, slots, nodes, inter = instrumented(seed)
        T, h = g.stop, g.h
        # full-label trajectories (for specs / margin scale only)
        _, cps = design(seed)
        Yf = g.simulate(make_inputs(cps, T, h))
        specs, _ = S.draw_specs(Yf, h, T, list(g.outports), np.random.default_rng(41000 + seed))
        assert [s["stl"] for s in specs] == [s["stl"] for s in rec["specs"]], name
        theta = inter["theta"] if inter else C["BRAKE_EPS"]
        t, thr, brk, pulse = base_runs(seed, T, h)
        nb = thr.shape[0]
        e = C["EDGE_S"]; D = C["DELTA"]
        runs = {"base": (thr, brk)}
        meta = []
        Tb, Tp, Bb = thr.copy(), thr.copy(), brk.copy()
        for i in range(nb):
            cl = classify(brk[i], theta, h)
            m = dict(run=i, theta=theta, theta_rule="interlock brake_th" if inter else f"brake > BRAKE_EPS={C['BRAKE_EPS']}",
                     pulse=dict(onset=pulse["onset"][i], hold=pulse["hold"][i], level=pulse["level"][i]))
            if cl is None:
                m.update(valid_braking=False, valid_post=False, why="no braking"); meta.append(m); continue
            tb0 = cl["i_on"] * h + C["BRAKE_WIN_OFFSET_S"]; tb1 = tb0 + C["WIN_S"]
            okb = cl["i_off"] is not None and tb1 <= (cl["i_off"] - 1) * h
            m.update(t_on=cl["i_on"] * h, t_release=None if cl["i_off"] is None else cl["i_off"] * h)
            wins = {}
            if okb:
                wins["braking"] = (tb0, tb1)
            if cl["i_off"] is not None:
                tp0 = cl["i_off"] * h + C["POST_WIN_OFFSET_S"]; tp1 = tp0 + C["WIN_S"]
                if tp1 <= T and (brk[i][(t >= tp0) & (t <= tp1)] <= theta).all() and not (brk[i][(t >= tp0)] > theta).any():
                    wins["post_release"] = (tp0, tp1)
            for st, (w0, w1) in wins.items():
                box = _smooth_box(t, w0, w1, e); msk = (t >= w0) & (t <= w1)
                sgn = 1.0 if thr[i][msk].mean() <= 50 else -1.0
                new = np.clip(thr[i] + sgn * D * box, *INPUT_RANGES[0])
                (Tb if st == "braking" else Tp)[i] = new
                applied = new - thr[i]
                m[st] = dict(window=[w0, w1], sign=sgn, applied_mean=float(np.abs(applied[msk]).mean()),
                             clipped=bool(np.abs(applied - sgn * D * box).max() > 1e-9),
                             brake_state_ok=bool((brk[i][msk] > theta).all() if st == "braking" else (brk[i][msk] <= theta).all()))
                if st == "braking":
                    bs = 1.0 if brk[i][msk].mean() <= 50 else -1.0
                    nb_ = np.clip(brk[i] + bs * D * box, *INPUT_RANGES[1]); Bb[i] = nb_
                    m["brake_change"] = dict(sign=bs, applied_mean=float(np.abs((nb_ - brk[i])[msk]).mean()),
                                             clipped=bool(np.abs(nb_ - brk[i] - bs * D * box).max() > 1e-9),
                                             stays_braking=bool((nb_[msk] > theta).all()))
            m.update(valid_braking="braking" in wins, valid_post="post_release" in wins); meta.append(m)
        probes = [n for n in (nodes["driver"], nodes["cmd"], nodes["engine_in"], inter and inter["relop"]) if n]
        sims = {}
        for k, (Th, Br) in dict(base=(thr, brk), thr_braking=(Tb, brk), thr_post=(Tp, brk), brk_braking=(thr, Bb)).items():
            sims[k] = g.simulate(np.stack([Th, Br], axis=1), probe=probes) + (Th, Br)
        Y0, P0, _, _ = sims["base"]
        n_valid = Counter()
        for sp in specs:
            for p, mf in zip(sp["predicates"], sp["margins"]):
                s_m = max(float(np.std(mf)), 1e-9)
                mb = S.atom_margin(Y0[:, p["out"]], h, p["op"], p["a"], p["b"], p["rel"], p["c"])
                for i, m in enumerate(meta):
                    for st, key in (("braking", "thr_braking"), ("post_release", "thr_post"), ("braking_brake", "brk_braking")):
                        w = m.get("braking" if st != "post_release" else "post_release")
                        cid = dict(system=name, spec=sp["spec"], predicate=p["predicate"], run=i, state=st)
                        if w is None:
                            comps.append(dict(cid, valid=False, why=m.get("why", f"no valid {st} window"))); continue
                        w0 = w["window"][0]
                        Y1, P1, Th1, Br1 = sims[key]
                        m1 = S.atom_margin(Y1[:, p["out"]], h, p["op"], p["a"], p["b"], p["rel"], p["c"])
                        dm = float(m1[i] - mb[i])
                        r0 = t >= w0
                        applied = m["brake_change"]["applied_mean"] if st == "braking_brake" else w["applied_mean"]
                        rec_c = dict(cid, window=w["window"], margin_range=[max(p["a"], w0), p["b"]],
                                     applied_mean=applied, clipped=(m["brake_change"] if st == "braking_brake" else w)["clipped"], delta_margin=dm,
                                     margin_scale=s_m,
                                     d_driver=float(np.abs(P1[nodes["driver"]][i, r0] - P0[nodes["driver"]][i, r0]).max()),
                                     d_cmd=None if not nodes["cmd"] else float(np.abs(P1[nodes["cmd"]][i, r0] - P0[nodes["cmd"]][i, r0]).max()),
                                     d_engine=float(np.abs(P1[nodes["engine_in"]][i, r0] - P0[nodes["engine_in"]][i, r0]).max()),
                                     d_out={o: float(np.abs(Y1[i, j, r0] - Y0[i, j, r0]).max()) for j, o in enumerate(S.OUT_ROLES)},
                                     interlock_active_frac=None if not inter else float(P0[inter["relop"]][i][(t >= w0) & (t <= w["window"][1])].mean()))
                        why = None
                        if w0 >= p["b"]:
                            why = "predicate window ends before perturbation"
                        elif applied < C["MIN_APPLIED"]:
                            why = "pedal did not actually change (clipped)"
                        elif st == "braking_brake" and not m["brake_change"]["stays_braking"]:
                            why = "brake change left braking state"
                        elif st != "braking_brake" and not w["brake_state_ok"]:
                            why = "window not in classified brake state"
                        rec_c["reached_engine"] = None if st == "braking_brake" else rec_c["d_engine"] > C["REACHED_ENGINE_EPS"]
                        rec_c["effect"] = abs(dm) / s_m * D / max(applied, 1e-9)
                        rec_c["valid"] = why is None; rec_c["why"] = why
                        rec_c["affected_requirement"] = rec_c["effect"] >= C["BINS"]["small"][0]
                        comps.append(rec_c)
        models[name] = dict(slots=slots, pi_variant=generate(seed).meta.get("pi_variant"), interlock=inter, nodes=nodes,
                            theta=theta, runs=meta, parity=parity.get(name, "NOT_RUN"), split=rec["split"])
        print(name, "runs valid braking", sum(m["valid_braking"] for m in meta), "post", sum(m["valid_post"] for m in meta), flush=True)
    with gzip.open(out / "comparisons.jsonl.gz", "wt") as fh:
        for c in comps:
            fh.write(json.dumps(c) + "\n")
    (out / "models.json").write_text(json.dumps(dict(criteria=CRITERIA, generator_version=GENERATOR_VERSION, models=models), indent=1, default=str))
    rows, unmeas = aggregate(comps, models)
    with gzip.open(out / "state_rows.jsonl.gz", "wt") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    with gzip.open(out / "unmeasurable.jsonl.gz", "wt") as fh:
        for r in unmeas:
            fh.write(json.dumps(r) + "\n")
    print("wrote", len(comps), "comparisons", len(rows), "rows", len(unmeas), "unmeasurable")


if __name__ == "__main__":
    main()
