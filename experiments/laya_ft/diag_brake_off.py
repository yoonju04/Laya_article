"""Diagnostic (user decision 2026-11-22 22:22 PST): labels batch 1 re-run with the brake held at 0.

  python -m experiments.laya_ft.diag_brake_off BATCH1_DIR CORPUS_DIR OUT_DIR

Same 50 models, same 300-run scrambled-Sobol design (seed 31000+seed); throttle control points as in batch 1, brake
control points all 0. Generator sampling is NOT changed. Specs are the batch-1 specs (re-drawn from the batch-1
brake-on trajectories with the same seed and checked equal to the batch-1 leakage record), evaluated unchanged on
the brake-off trajectories: violation rates are reported, nothing is re-tuned. Labels: current laya_labels
definition (Q7 cap 8), marked purpose='diagnostic_brake_off' -- NOT training data (output outside any training dir).
Python simulator only (Simulink parity pending).
"""
from __future__ import annotations

import gzip
import json
import sys
import warnings
import zlib
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import qmc

from ..sf.v4_features import map_features
from . import laya_labels as L
from . import specs as S
from .generator import INPUT_RANGES, N_CP, generate
from .graph import make_inputs
from .label_batch import SOBOL_SEED0, SPEC_SEED0

SPEED_EFFECT_MPH = 5.0      # meaningful throttle effect: across-run range of run-mean speed >= 5 mph (generator's
                            # degenerate threshold); rpm and gear reported alongside


def reaches(g, src_name):
    """Inports/blocks reachable downstream from src_name (any edge, incl. through states)."""
    down = defaultdict(list)
    for n, ss in g.src.items():
        for s in ss:
            down[s].append(n)
    seen, st = {src_name}, [src_name]
    while st:
        for m in down[st.pop()]:
            if m not in seen:
                seen.add(m); st.append(m)
    return seen


def spread(Y):
    """Y (runs, out, T+1): per output, across-run range of the run mean and run max, and mean across-time std."""
    return {o: dict(range_of_mean=float(np.ptp(Y[:, i].mean(1))), range_of_max=float(np.ptp(Y[:, i].max(1))),
                    mean_std=float(Y[:, i].std(0).mean())) for i, o in enumerate(S.OUT_ROLES)}


def tv(p, q):
    return 0.5 * float(np.abs(np.asarray(p) - np.asarray(q)).sum())


def main(b1: Path, corpus: Path, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    man = json.loads((b1 / "leakage" / "manifest.json").read_text())
    rows = {json.loads(l)["model"]: json.loads(l) for l in (corpus / "scores.jsonl").read_text().splitlines()}
    b1lab = {(x["system"], x["spec"], x["predicate"]): x for x in
             (json.loads(l) for l in gzip.open(b1 / "labels.jsonl.gz", "rt", encoding="utf-8"))}
    models, labs, specs_out = [], [], []
    for srec in man["systems"]:
        name = srec["system_id"]; rec = json.loads((b1 / "leakage" / f"{name}.json").read_text())
        seed = rec["seed"]; assert rows[name]["accepted"]
        Gm = generate(seed); g = Gm.graph
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            Uu = qmc.Sobol(sum(N_CP), scramble=True, seed=SOBOL_SEED0 + seed).random(L.N_RUNS)
        sig = [(nm, lo, hi, k) for nm, (lo, hi), k in zip(g.inports, INPUT_RANGES, N_CP)]
        cps_on, k0 = [], 0
        for _n, lo, hi, k in sig:
            cps_on.append(lo + Uu[:, k0:k0 + k] * (hi - lo)); k0 += k
        cps_off = [cps_on[0], np.zeros_like(cps_on[1])]
        Uoff = Uu.copy(); Uoff[:, N_CP[0]:] = 0.0
        Y_on = g.simulate(make_inputs(cps_on, g.stop, g.h))
        Y_off = g.simulate(make_inputs(cps_off, g.stop, g.h))
        specs, _ = S.draw_specs(Y_on, g.h, g.stop, list(g.outports), np.random.default_rng(SPEC_SEED0 + seed))
        assert [s["stl"] for s in specs] == [s["stl"] for s in rec["specs"]], name
        thr = g.inports[0]
        reach = reaches(g, thr)
        structural = [o for o in g.outports if o in reach]
        sp_off, sp_on = spread(Y_off), spread(Y_on)
        effect = sp_off["speed"]["range_of_mean"] >= SPEED_EFFECT_MPH
        inert_practice = all(v["mean_std"] < 1e-9 for v in sp_off.values())
        X = map_features(sig, g.stop, Uoff).reshape(L.N_RUNS, len(sig), 15, 4)
        ids = np.array([f"{name}:sobol{SOBOL_SEED0 + seed}:brakeoff:{i:03d}" for i in range(L.N_RUNS)])
        for sp in specs:
            atoms = sp["predicates"]
            m = [S.atom_margin(Y_off[:, a["out"]], g.h, a["op"], a["a"], a["b"], a["rel"], a["c"]) for a in atoms]
            rate = float((S.spec_rho(m, len(atoms)) < 0).mean())
            specs_out.append(dict(system=name, spec=sp["spec"], template=sp["template"], stl=sp["stl"],
                                  violation_rate_batch1=sp["violation_rate"], violation_rate_brake_off=rate,
                                  in_range_5_50=bool(S.VIOL_RANGE[0] <= rate <= S.VIOL_RANGE[1])))
            for a, mm in zip(atoms, m):
                d = dict(features=X, atomic_margin=mm, feature_run_ids=ids, margin_run_ids=ids,
                         signals=np.array(g.inports), system=np.array(name), spec=np.array(sp["spec"]),
                         predicate=np.array(a["predicate"]), role=np.array(a["role"]), split=np.array("train"))
                d = {k: np.asarray(v) for k, v in d.items()}
                lseed = zlib.crc32(f"{name}|{sp['spec']}|{a['predicate']}".encode()) & 0x7FFFFFFF
                lab = L.labels(d, lseed)
                lab.update(purpose="diagnostic_brake_off", template=sp["template"], stl=sp["stl"], op=a["op"],
                           rel=a["rel"], output_role=a["output_role"], families=Gm.families, slots=Gm.slots,
                           margin_constant=bool(np.ptp(mm) == 0))
                labs.append(lab)
        models.append(dict(system=name, families=Gm.families, input_slot=Gm.slots["input"],
                           brake_slot=Gm.slots["brake"], throttle_reaches_outputs=structural,
                           structurally_inert=not structural, practically_inert=inert_practice,
                           meaningful_throttle_effect=bool(effect), spread_brake_off=sp_off, spread_batch1=sp_on))
        print(name, "reach", len(structural), "speed range-of-mean off/on %.1f/%.1f" % (
            sp_off["speed"]["range_of_mean"], sp_on["speed"]["range_of_mean"]), flush=True)
    with gzip.open(out / "labels_diag.jsonl.gz", "wt", encoding="utf-8") as fh:
        for x in labs:
            fh.write(json.dumps(x, allow_nan=False) + "\n")
    (out / "models.json").write_text(json.dumps(models, indent=1))
    (out / "specs.json").write_text(json.dumps(specs_out, indent=1))
    (out / "stats.json").write_text(json.dumps(summarise(models, labs, specs_out, b1lab), indent=1))


def summarise(models, labs, specs_out, b1lab):
    tpos = lambda x: x["questions"][0]["options"][0]              # throttle = first signal
    def top(x):
        q1 = x["questions"][0]
        return "(all zero)" if x["all_zero"] else ("throttle" if int(np.argmax(q1["probabilities"])) == 0 else "brake")
    def thr_zero(x):
        return float(np.array(x["scores"])[0].sum()) == 0.0
    def qd(x, q):
        return {r["context"].get("scale"): r["probabilities"] for r in x["questions"]
                if r["question"] == q and r["context"].get("signal") == tpos(x)}
    pairs = [(b1lab[(x["system"], x["spec"], x["predicate"])], x) for x in labs]
    # Q2-Q6 for throttle: argmax agreement and total-variation distance, on predicates where batch 1 throttle != 0
    comp = defaultdict(list)
    for a, b in pairs:
        if thr_zero(a) or thr_zero(b):
            continue
        for q in ("Q2", "Q3", "Q4", "Q5", "Q6"):
            for k, pa in qd(a, q).items():
                pb = qd(b, q)[k]
                comp[q].append((tv(pa, pb), int(np.argmax(pa)) == int(np.argmax(pb))))
    argmax = lambda labset, q: dict(Counter(
        str(r["options"][int(np.argmax(r["probabilities"]))]) for x in labset if not thr_zero(x)
        for r in x["questions"] if r["question"] == q and r["context"]["signal"] == tpos(x)))
    def fam_table(key):
        g = defaultdict(lambda: [[], []])
        for a, b in pairs:
            for k in key(b):
                g[k][0].append(a); g[k][1].append(b)
        return {k: dict(n_pred=len(v[1]), throttle_top_batch1=sum(top(x) == "throttle" for x in v[0]),
                        throttle_top_brake_off=sum(top(x) == "throttle" for x in v[1]),
                        throttle_zero_batch1=sum(thr_zero(x) for x in v[0]),
                        throttle_zero_brake_off=sum(thr_zero(x) for x in v[1]))
                for k, v in sorted(g.items())}
    mfam = defaultdict(lambda: [0, 0])
    for m in models:
        for f in m["families"]:
            mfam[f][0] += 1; mfam[f][1] += m["meaningful_throttle_effect"]
    q7 = [r for x in labs for r in x["questions"] if r["question"] == "Q7"]
    sp_t = defaultdict(list)
    for s in specs_out:
        sp_t[s["template"]].append(s)
    return dict(
        models=len(models),
        throttle_structurally_inert=sum(m["structurally_inert"] for m in models),
        throttle_practically_inert_brake_off=sum(m["practically_inert"] for m in models),
        meaningful_throttle_effect_brake_off=sum(m["meaningful_throttle_effect"] for m in models),
        meaningful_effect_rule=f"across-run range of run-mean speed >= {SPEED_EFFECT_MPH} mph with brake off",
        speed_range_of_mean_mph=dict(
            brake_off=np.quantile([m["spread_brake_off"]["speed"]["range_of_mean"] for m in models], [0, .25, .5, .75, 1]).round(2).tolist(),
            batch1=np.quantile([m["spread_batch1"]["speed"]["range_of_mean"] for m in models], [0, .25, .5, .75, 1]).round(2).tolist()),
        speed_range_of_max_mph=dict(
            brake_off=np.quantile([m["spread_brake_off"]["speed"]["range_of_max"] for m in models], [0, .25, .5, .75, 1]).round(2).tolist(),
            batch1=np.quantile([m["spread_batch1"]["speed"]["range_of_max"] for m in models], [0, .25, .5, .75, 1]).round(2).tolist()),
        rpm_range_of_mean=dict(
            brake_off=np.quantile([m["spread_brake_off"]["rpm"]["range_of_mean"] for m in models], [0, .25, .5, .75, 1]).round(1).tolist(),
            batch1=np.quantile([m["spread_batch1"]["rpm"]["range_of_mean"] for m in models], [0, .25, .5, .75, 1]).round(1).tolist()),
        models_without_meaningful_effect=[dict(system=m["system"], input=m["input_slot"], brake=m["brake_slot"],
            speed_range_of_mean=round(m["spread_brake_off"]["speed"]["range_of_mean"], 2),
            rpm_range_of_mean=round(m["spread_brake_off"]["rpm"]["range_of_mean"], 1))
            for m in models if not m["meaningful_throttle_effect"]],
        meaningful_effect_by_input_slot={k: f"{sum(m['meaningful_throttle_effect'] for m in models if m['input_slot'] == k)}"
            f"/{sum(m['input_slot'] == k for m in models)}" for k in sorted({m['input_slot'] for m in models})},
        meaningful_effect_by_family={k: f"{v[1]}/{v[0]}" for k, v in sorted(mfam.items())},
        predicates=len(labs),
        q1_top=dict(batch1=dict(Counter(top(a) for a, _ in pairs)), brake_off=dict(Counter(top(b) for _, b in pairs))),
        throttle_all_zero=dict(batch1=sum(thr_zero(a) for a, _ in pairs), brake_off=sum(thr_zero(b) for _, b in pairs)),
        all_zero_predicates=dict(batch1=sum(a["all_zero"] for a, _ in pairs), brake_off=sum(b["all_zero"] for _, b in pairs)),
        margin_constant_brake_off=sum(b["margin_constant"] for _, b in pairs),
        throttle_q2_q6_vs_batch1={q: dict(n=len(v), mean_tv=round(float(np.mean([t for t, _ in v])), 3),
                                          argmax_agree=round(float(np.mean([s for _, s in v])), 3)) for q, v in comp.items()},
        throttle_argmax=dict(Q2=dict(batch1=argmax([a for a, _ in pairs], "Q2"), brake_off=argmax([b for _, b in pairs], "Q2")),
                             Q6=dict(batch1=argmax([a for a, _ in pairs], "Q6"), brake_off=argmax([b for _, b in pairs], "Q6"))),
        q7_brake_off=dict(n=len(q7), lower=sum(r["probabilities"][0] == 1.0 for r in q7),
                          higher=sum(r["probabilities"][1] == 1.0 for r in q7)),
        by_input_slot=fam_table(lambda x: [x["slots"]["input"]]),
        by_family=fam_table(lambda x: x["families"]),
        spec_violation_brake_off=dict(
            n_specs=len(specs_out), in_5_50=sum(s["in_range_5_50"] for s in specs_out),
            zero=sum(s["violation_rate_brake_off"] == 0 for s in specs_out),
            above_50=sum(s["violation_rate_brake_off"] > 0.5 for s in specs_out),
            by_template={t: dict(n=len(v), zero=sum(s["violation_rate_brake_off"] == 0 for s in v),
                                 in_5_50=sum(s["in_range_5_50"] for s in v),
                                 above_50=sum(s["violation_rate_brake_off"] > 0.5 for s in v),
                                 median_batch1=round(float(np.median([s["violation_rate_batch1"] for s in v])), 3),
                                 median_brake_off=round(float(np.median([s["violation_rate_brake_off"] for s in v])), 3))
                         for t, v in sorted(sp_t.items())}))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
