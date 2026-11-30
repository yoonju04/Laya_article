"""v20 R1 data preparation (CPU, no simulation, no Laya inference). Protocol: research/laya_v20_R_protocol.md.

Builds results/laya_v20/R1/r1_states.json: per spec the expert support of the 16 menu templates (protocol §3) and the
480-edit A prior, and per oracle state the parent features and the valid children (template id, rho, input hash).
Inputs: S1 table (sha 496c225c...), v9 OR-BEST dataset (results/laya_v13/v9_oracle_dataset.json), v14 crisis features.
"""
from __future__ import annotations

import hashlib
import json
import sys
import types
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
S1_TABLE = ROOT / "results/laya_v6/direct_edit/tables/s1_arch_table.jsonl"
S1_SHA = "496c225c63ae7a0e98ec256bbb12336f694972149745dafe9618930381bd3a43"
DATASET = ROOT / "results/laya_v13/v9_oracle_dataset.json"
FEATS = ROOT / "results/laya_v14/v14_features.json"
OUT = ROOT / "results/laya_v20/R1/r1_states.json"

SPECS = ("AT6b", "AT6c")
CONDS = (("p0", "preserve"), ("p1", "violate"))
SIGNALS = ("throttle", "brake")
SCALES = (1, 2, 4, 8)
STATS = ("max", "min", "mean", "slope")
LOC_Q = {2: "Q3", 4: "Q4", 8: "Q5"}
T_HOR = 50.0
# frozen v7 exp-2 menu, same order as experiments/laya_v7/exp2_candidates.candidates
CELLS = [(2, 1, "mean"), (4, 1, "mean"), (4, 2, "mean"), (1, 1, "slope")]
TEMPLATES = [dict(signal=s, scale=sc, location=lo, statistic=st, direction=d,
                  window=(round((lo - 1) * T_HOR / sc, 6), round(lo * T_HOR / sc, 6)))
             for s in SIGNALS for (sc, lo, st) in CELLS for d in (1, -1)]


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load_table():
    assert sha256(S1_TABLE) == S1_SHA, "S1 table hash mismatch"
    tab = {}
    for line in open(S1_TABLE):
        r = json.loads(line)
        tab[(r["spec"], r["qid"])] = r["probabilities"]
    return tab


def L_of(probs: dict, option) -> float:
    """Report: floor 1e-6, sqrt (temperature 2), renormalise over the M options; L = M * p'."""
    keys = list(probs)
    p = np.array([max(float(probs[k]), 1e-6) for k in keys]) ** 0.5
    p = p / p.sum()
    return float(len(keys) * p[keys.index(str(option))])


def support_cond(tab, spec, pred, role, sig, scale, loc, stat, d):
    """[L_F1, L_F2, L_F3, L_F4, L_F5] for one condition."""
    l1 = L_of(tab[(spec, f"{pred}.Q1")], sig)
    l2 = L_of(tab[(spec, f"{pred}.Q2.{sig}")], scale)
    l3 = 1.0 if scale == 1 else L_of(tab[(spec, f"{pred}.{LOC_Q[scale]}.{sig}.{scale}")], loc)
    l4 = L_of(tab[(spec, f"{pred}.Q6.{sig}")], stat)
    q7 = tab[(spec, f"{pred}.Q7.{sig}.{scale}.{loc}.{stat}")]
    p_up = float(q7["lower"] if role == "violate" else q7["higher"])
    l5 = L_of({"up": p_up, "down": 1 - p_up}, "up" if d > 0 else "down")
    return [l1, l2, l3, l4, l5]


def half(window):
    c = 0.5 * (window[0] + window[1])
    return "back" if c >= T_HOR / 2 else "front"


def group_key(sig, window, d):
    return f"{sig}|{half(window)}|{d:+d}"


def spec_tables(tab, spec):
    tmpl = []
    for t in TEMPLATES:
        per_c = {p: support_cond(tab, spec, p, role, t["signal"], t["scale"], t["location"], t["statistic"],
                                 t["direction"]) for p, role in CONDS}
        Lf = [0.5 * (per_c["p0"][f] + per_c["p1"][f]) for f in range(5)]
        J = 0.5 * sum(np.prod([per_c[p][f] for f in (0, 1, 2, 4)]) for p, _ in CONDS)
        tmpl.append(dict(**t, L_cond=per_c, L=Lf, J=float(J), group=group_key(t["signal"], t["window"], t["direction"])))
    # A prior over the 480 edits (2 cond x 2 sig x 15 intervals x 4 stats x 2 dir), pooled per group
    gm = {}
    n480 = 0
    for p, role in CONDS:
        for sig in SIGNALS:
            for sc in SCALES:
                for lo in range(1, sc + 1):
                    w = (round((lo - 1) * T_HOR / sc, 6), round(lo * T_HOR / sc, 6))
                    for st in STATS:
                        for d in (1, -1):
                            Ls = support_cond(tab, spec, p, role, sig, sc, lo, st, d)
                            gm.setdefault(group_key(sig, w, d), []).append(float(np.exp(np.mean(np.log(Ls)))))
                            n480 += 1
    assert n480 == 480
    groups = sorted(gm)
    means = np.array([np.mean(gm[g]) for g in groups])
    # mid-rank percentile in [0,1]
    order = means.argsort()
    ranks = np.empty(len(means))
    i = 0
    while i < len(means):
        j = i
        while j + 1 < len(means) and means[order[j + 1]] == means[order[i]]:
            j += 1
        ranks[order[i:j + 1]] = 0.5 * (i + j)
        i = j + 1
    u = np.full(len(means), 0.5) if np.all(means == means[0]) else ranks / (len(means) - 1)
    prior = {g: dict(gm_mean=float(means[k]), u=float(u[k]), m=float(0.25 + 0.5 * u[k]), n_edits=len(gm[g]))
             for k, g in enumerate(groups)}
    return dict(templates=tmpl, groups=groups, prior=prior)


def child_inputs(spec, parent_u, delta, cand_ids):
    """Realised child inputs via the frozen apply_edit (for duplicate statistics only)."""
    if "threadpoolctl" not in sys.modules:
        try:
            import threadpoolctl  # noqa: F401
        except ImportError:  # box has no threadpoolctl; apply_edit does not use it
            m = types.ModuleType("threadpoolctl")
            m.threadpool_limits = lambda *a, **k: None
            sys.modules["threadpoolctl"] = m
    sys.path.insert(0, str(ROOT))
    from experiments.laya_v5.router_arch import apply_edit
    from experiments.laya_v7 import exp2_candidates as E2
    tm = E2.candidates(spec)
    out = []
    for c in cand_ids:
        u1 = np.clip(apply_edit(spec, np.array(parent_u, float), tm[c], delta), 0, 1)
        out.append(hashlib.sha256(np.round(u1, 12).tobytes()).hexdigest()[:16])
    return out


def main():
    tab = load_table()
    ds = json.load(open(DATASET))
    fe = {s["step_id"]: s for s in json.load(open(FEATS))["steps"]}
    from experiments.laya_v7 import exp2_candidates as E2  # noqa: F401  (import check after stub)
    res = dict(protocol="laya_v20_R1_prep", s1_sha=S1_SHA, dataset_sha=sha256(DATASET), feats_sha=sha256(FEATS),
               spec_tables={s: spec_tables(tab, s) for s in SPECS}, states=[])
    for s in ds["steps"]:
        f = fe[s["step_id"]]["crisis"]
        ids = [c["cand"] for c in s["valid_cands"]]
        assert len(set(ids)) == len(ids)
        for c in s["valid_cands"]:
            t = TEMPLATES[c["cand"]]
            assert (c["signal"], c["scale"], c["location"], c["statistic"], c["direction"]) == \
                   (t["signal"], t["scale"], t["location"], t["statistic"], t["direction"]), (s["step_id"], c)
        res["states"].append(dict(
            step_id=s["step_id"], spec=s["spec"], seed=s["seed"], eval_idx=s["eval_idx"],
            parent_eval_idx=s["parent_eval_idx"], parent_rho=s["parent_rho"], m0=s["parent_p0"], m1=s["parent_p1"],
            t0=f["p0"]["t_star"], t1=f["p1"]["t_star"], delta=s["delta"], parent_u=s["parent_u"],
            cands=ids, rho=[c["robustness"] for c in s["valid_cands"]],
            child_hash=child_inputs(s["spec"], s["parent_u"], s["delta"], ids)))
    res["states"].sort(key=lambda r: (r["spec"], r["seed"], r["eval_idx"]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res))
    print("states", len(res["states"]), "->", OUT)


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    m = types.ModuleType("threadpoolctl"); m.threadpool_limits = lambda *a, **k: None
    try:
        import threadpoolctl  # noqa: F401
    except ImportError:
        sys.modules["threadpoolctl"] = m
    main()
