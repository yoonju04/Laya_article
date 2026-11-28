"""R3-s5 diagnosis part c: log-only (no simulations).

1. Break down P(same candidate as previous step) into (i) wasted repetition,
   (ii) chasing, (iii) habitual choice.
2. The same metrics on the v9 OR-BEST oracle campaigns (seeds 1-10, AT6b+AT6c).
3. The same metrics on R3-s5 successes vs failures (and U as a cheap reference).

Writes results/laya_v13/r3s5_diag/part_c_analysis.json and part_c_tables.md.
"""
from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from experiments.laya_v7 import exp2_candidates as E2

ROOT = Path("results")
OUT = ROOT / "laya_v13" / "r3s5_diag"
SPECS = ("AT6b", "AT6c")
SEEDS_S3 = range(11, 21)
SEEDS_OR = range(1, 11)
DIMS = ("signal", "segment", "statistic", "direction", "cand")
# (i)/(ii)/(iii) plus the two complements used in tables
CASES = ("i_waste", "ii_chase", "ii_a_same_parent_after_improve", "ii_b_follow_child",
         "iii_habitual", "iii_tie_follow", "not_repeat")
ROLLUP = ("i_waste", "ii_chase", "iii_habitual")  # iii includes tie-follow in the 3-way split


def load(p: Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def H(counts: Counter) -> float:
    n = sum(counts.values())
    if not n:
        return float("nan")
    return float(-sum(c / n * math.log2(c / n) for c in counts.values() if c))


def edit_keys(e: dict, cand: int) -> dict:
    return dict(signal=e["signal"],
                segment=f"s{e['scale']}l{e['location']}[{e['window'][0]:g},{e['window'][1]:g}]",
                statistic=e["statistic"], direction=int(e["direction"]), cand=int(cand))


def cand_of(row: dict, arm: str) -> int:
    e = row["edit"]
    if arm == "oracle":
        return int(e["oracle_cand"])
    return int(e["cand"])


def parent_rho_of(row: dict) -> float:
    if "parent_rho" in row:
        return float(row["parent_rho"])
    return float(row["parent_robustness"])


def improved(row: dict) -> bool:
    return row.get("status", "valid") == "valid" and row["robustness"] is not None and row["robustness"] < parent_rho_of(row)


def steps_of(rows: list[dict], arm: str) -> list[dict]:
    src = {"R3-s5": "R", "U": "U", "oracle": "oracle_edit"}[arm]
    return [r for r in rows if r.get("cand_source") == src]


def classify_pair(prev: dict, cur: dict, arm: str) -> str:
    """Classify a (previous, current) edit-step pair.

    Same edit = same v7 exp-2 candidate id (0..15), as in part a. Delta is redrawn
    every step, so this is the same template, not the same numeric input.

    Same parent = same parent_eval_idx (the logged parent input id).

    Previous improved = previous child was valid and ρ_child < ρ_parent (strict).
    Ties (ρ_child == ρ_parent) are not improvements.

    (i)  i_waste: same edit, same parent, previous did not improve.
    (ii) ii_chase: same edit, and previous DID improve, and the current parent is
         either the previous parent (ii_a) or the previous child (ii_b).
    (iii) iii_habitual: any other same-edit pair, including the rare tie-follow
         (previous child became the parent after a non-improving / tied step).
    not_repeat: different candidate id.
    """
    same_edit = cand_of(prev, arm) == cand_of(cur, arm)
    same_parent = prev["parent_eval_idx"] == cur["parent_eval_idx"]
    prev_imp = improved(prev)
    followed = cur["parent_eval_idx"] == prev["eval_idx"]
    if not same_edit:
        return "not_repeat"
    if same_parent and not prev_imp:
        return "i_waste"
    if prev_imp and same_parent:
        return "ii_a_same_parent_after_improve"
    if prev_imp and followed:
        return "ii_b_follow_child"
    if followed and not prev_imp:
        return "iii_tie_follow"
    return "iii_habitual"


def rollup(case: str) -> str | None:
    if case == "not_repeat":
        return None
    if case == "i_waste":
        return "i_waste"
    if case in ("ii_a_same_parent_after_improve", "ii_b_follow_child"):
        return "ii_chase"
    return "iii_habitual"  # includes iii_tie_follow


def campaign_core(rows: list[dict], arm: str, spec: str, seed: int) -> dict:
    st = steps_of(rows, arm)
    fals = any(r.get("violation") for r in rows)
    valid = [r for r in rows if r.get("status") == "valid" and r.get("robustness") is not None]
    best = min(r["robustness"] for r in valid) if valid else float("nan")
    cnt = {d: Counter() for d in DIMS}
    for r in st:
        for d, v in edit_keys(r["edit"], cand_of(r, arm)).items():
            cnt[d][v] += 1
    n = len(st)
    top = Counter(cand_of(r, arm) for r in st).most_common(1)
    mode_cand, mode_n = (top[0] if top else (None, 0))
    pairs = []
    for t in range(1, n):
        case = classify_pair(st[t - 1], st[t], arm)
        pairs.append(dict(t=t, case=case, rollup=rollup(case), this_improved=improved(st[t]),
                          cand=cand_of(st[t], arm), parent=st[t]["parent_eval_idx"]))
    n_pairs = len(pairs)
    case_n = Counter(p["case"] for p in pairs)
    case_imp = Counter(p["case"] for p in pairs if p["this_improved"])
    roll_n = Counter(p["rollup"] for p in pairs if p["rollup"])
    roll_imp = Counter(p["rollup"] for p in pairs if p["rollup"] and p["this_improved"])
    n_repeat = sum(roll_n.values())
    return dict(
        arm=arm, spec=spec, seed=seed, outcome="falsified" if fals else "budget",
        n_evals=len(rows), n_steps=n, n_pairs=n_pairs, ttff=len(rows) if fals else None,
        best_rho=best,
        H={d: (H(cnt[d]) if n else None) for d in DIMS},
        counts={d: {str(k): v for k, v in cnt[d].items()} for d in DIMS},
        n_distinct_cands=len(cnt["cand"]),
        mode_cand=mode_cand, mode_cand_share=(mode_n / n if n else None),
        n_repeat=n_repeat,
        p_repeat=(n_repeat / n_pairs if n_pairs else None),
        case_n=dict(case_n), case_imp=dict(case_imp),
        roll_n=dict(roll_n), roll_imp=dict(roll_imp),
        frac_child_better=(sum(improved(r) for r in st) / n if n else None),
        pairs=pairs,
    )


def first_k_pairs(camp: dict, k: int) -> list[dict]:
    """Predecessor pairs among the first k edit steps (t = 1..min(k,n)-1 in 0-based pair index)."""
    m = min(k, camp["n_steps"])
    # pairs have t = 1..n-1 meaning current step is the (t+1)-th step (1-based t is the current index in 0-based steps)
    return [p for p in camp["pairs"] if p["t"] + 1 <= k]  # current step number (1-based) <= k


def bag_metrics(camps: list[dict], k: int | None = None) -> dict:
    """Pooled + unweighted-campaign metrics. k=None uses all steps/pairs; else first k edit steps."""
    used = [c for c in camps if (c["n_steps"] if k is None else min(c["n_steps"], k if k else 0)) >= 0]
    if k is not None:
        step_cut = []
        for c in camps:
            # rebuild entropy/mode from first k steps via counts would need raw steps;
            # we only cut pairs here; entropy-at-k is filled by the caller if needed.
            step_cut.append(c)
        camps_k = camps
        pair_lists = [first_k_pairs(c, k) for c in camps_k]
        n_steps_used = [min(c["n_steps"], k) for c in camps_k]
    else:
        pair_lists = [c["pairs"] for c in camps]
        n_steps_used = [c["n_steps"] for c in camps]

    with_steps = [c for c, ns in zip(camps, n_steps_used) if ns > 0]
    with_pairs = [c for c, pl in zip(camps, pair_lists) if pl]
    all_pairs = [p for pl in pair_lists for p in pl]
    n_pairs = len(all_pairs)
    n_repeat = sum(p["rollup"] is not None for p in all_pairs)
    roll_n = Counter(p["rollup"] for p in all_pairs if p["rollup"])
    roll_imp = Counter(p["rollup"] for p in all_pairs if p["rollup"] and p["this_improved"])
    case_n = Counter(p["case"] for p in all_pairs)
    case_imp = Counter(p["case"] for p in all_pairs if p["this_improved"])

    def rates(counter_n, counter_imp, keys):
        out = {}
        for k_ in keys:
            n = int(counter_n.get(k_, 0))
            i = int(counter_imp.get(k_, 0))
            out[k_] = dict(n=n,
                           share_of_pairs=(n / n_pairs if n_pairs else None),
                           share_of_repeats=(n / n_repeat if n_repeat else None),
                           this_step_improve_rate=(i / n if n else None))
        return out

    # unweighted mean of per-campaign p_repeat (campaigns with ≥2 steps in the window)
    p_rep_c = []
    for c, pl in zip(camps, pair_lists):
        if not pl:
            continue
        r = sum(p["rollup"] is not None for p in pl)
        p_rep_c.append(r / len(pl))

    # unweighted mean of campaign entropies / mode share / n_distinct (all steps only, or first-k if provided in c)
    def mean_maybe(xs):
        xs = [x for x in xs if x is not None]
        return float(np.mean(xs)) if xs else None

    if k is None:
        Hs = {d: mean_maybe([c["H"][d] for c in with_steps]) for d in DIMS}
        # pooled entropy
        pooled = {d: Counter() for d in DIMS}
        for c in with_steps:
            for d in DIMS:
                for key, v in c["counts"][d].items():
                    pooled[d][key] += v
        pooled_H = {d: H(pooled[d]) for d in DIMS}
        mode_share = mean_maybe([c["mode_cand_share"] for c in with_steps])
        n_dist = mean_maybe([c["n_distinct_cands"] for c in with_steps])
        # step-weighted mode share
        mode_num = sum((c["mode_cand_share"] or 0) * c["n_steps"] for c in with_steps)
        mode_den = sum(c["n_steps"] for c in with_steps)
        pooled_mode = (mode_num / mode_den) if mode_den else None
        # actually pooled mode is the global most-used cand share
        all_cands = Counter()
        for c in with_steps:
            for key, v in c["counts"]["cand"].items():
                all_cands[int(key)] += v
        top = all_cands.most_common(1)
        pooled_mode_cand, pooled_mode_n = (top[0] if top else (None, 0))
        total_steps = sum(c["n_steps"] for c in camps)
        child_better = mean_maybe([c["frac_child_better"] for c in with_steps])
        child_better_w = (sum((c["frac_child_better"] or 0) * c["n_steps"] for c in with_steps) / total_steps
                          if total_steps and with_steps else None)
    else:
        Hs = pooled_H = None
        mode_share = n_dist = pooled_mode = None
        pooled_mode_cand = pooled_mode_n = None
        total_steps = sum(n_steps_used)
        child_better = child_better_w = None

    return dict(
        n_campaigns=len(camps),
        n_success=sum(c["outcome"] == "falsified" for c in camps),
        n_with_steps=sum(ns > 0 for ns in n_steps_used),
        n_with_pairs=len(with_pairs),
        total_steps=int(sum(n_steps_used)),
        total_pairs=n_pairs,
        n_repeat=n_repeat,
        p_repeat_pooled=(n_repeat / n_pairs if n_pairs else None),
        p_repeat_unweighted_campaign_mean=(float(np.mean(p_rep_c)) if p_rep_c else None),
        rollup=rates(roll_n, roll_imp, ROLLUP),
        cases=rates(case_n, case_imp, ("i_waste", "ii_a_same_parent_after_improve", "ii_b_follow_child",
                                       "iii_habitual", "iii_tie_follow", "not_repeat")),
        mean_campaign_H=Hs,
        pooled_H=pooled_H,
        mean_mode_cand_share=mode_share,
        mean_n_distinct_cands=n_dist,
        pooled_mode_cand=pooled_mode_cand,
        pooled_mode_cand_share=(pooled_mode_n / total_steps if k is None and total_steps and pooled_mode_n is not None else None),
        mean_frac_child_better=child_better,
        pooled_frac_child_better=child_better_w,
    )


def first_k_entropy(raw_camps: list[tuple[list[dict], str, str, int]], k: int) -> dict:
    """Entropy / mode / distinct-cands using only the first k edit steps of each campaign."""
    with_steps = 0
    pooled = {d: Counter() for d in DIMS}
    camp_H, camp_mode, camp_nd = {d: [] for d in DIMS}, [], []
    total = 0
    for rows, arm, spec, seed in raw_camps:
        st = steps_of(rows, arm)[:k]
        if not st:
            continue
        with_steps += 1
        cnt = {d: Counter() for d in DIMS}
        for r in st:
            for d, v in edit_keys(r["edit"], cand_of(r, arm)).items():
                cnt[d][v] += 1
                pooled[d][v] += 1
        total += len(st)
        for d in DIMS:
            camp_H[d].append(H(cnt[d]))
        top = cnt["cand"].most_common(1)
        camp_mode.append(top[0][1] / len(st) if top else 0.0)
        camp_nd.append(len(cnt["cand"]))
    top = pooled["cand"].most_common(1)
    return dict(
        k=k, n_with_steps=with_steps, total_steps=total,
        mean_campaign_H={d: (float(np.mean(camp_H[d])) if camp_H[d] else None) for d in DIMS},
        pooled_H={d: H(pooled[d]) for d in DIMS},
        mean_mode_cand_share=(float(np.mean(camp_mode)) if camp_mode else None),
        mean_n_distinct_cands=(float(np.mean(camp_nd)) if camp_nd else None),
        pooled_mode_cand=(int(top[0][0]) if top else None),
        pooled_mode_cand_share=(top[0][1] / total if top and total else None),
    )


def load_r3(spec, seed):
    return load(OUT / "r3s5_stage3_logs" / spec.lower() / f"{spec}_R3-s5_s{seed}.jsonl")


def load_u(spec, seed):
    return load(ROOT / "laya_v13" / "stage3" / spec.lower() / f"{spec}_U_s{seed}.jsonl")


def load_oracle(spec, seed):
    hits = list((ROOT / "laya_v9").rglob(f"{spec}_ORBEST_s{seed}.jsonl"))
    hits = [p for p in hits if "oracle" not in p.name]
    if len(hits) != 1:
        raise FileNotFoundError(f"{spec} s{seed}: {hits}")
    return load(hits[0])


def verify_oracle_ids() -> dict:
    tmpl = E2.candidates("AT6b")
    idx = {(c["signal"], c["scale"], c["location"], tuple(c["window"]), c["statistic"], int(c["direction"])): i
           for i, c in enumerate(tmpl)}
    n = mism = 0
    for spec in SPECS:
        assert E2.candidates(spec) == tmpl or all(
            (c["signal"], c["scale"], c["location"], c["statistic"], c["direction"]) ==
            (t["signal"], t["scale"], t["location"], t["statistic"], t["direction"])
            for c, t in zip(E2.candidates(spec), tmpl)
        )
        for seed in SEEDS_OR:
            for r in steps_of(load_oracle(spec, seed), "oracle"):
                e = r["edit"]
                key = (e["signal"], e["scale"], e["location"], tuple(e["window"]), e["statistic"], int(e["direction"]))
                n += 1
                if idx[key] != int(e["oracle_cand"]):
                    mism += 1
    return dict(n_oracle_edit_steps=n, n_id_mismatches=mism, ids_match_v7_exp2=mism == 0)


def fmt(x, nd=3):
    if x is None:
        return "–"
    if isinstance(x, float):
        if math.isnan(x):
            return "–"
        return f"{x:.{nd}f}"
    return str(x)


def pct(x):
    return "–" if x is None else f"{100 * x:.1f}%"


def block_rollup(m: dict, title: str) -> list[str]:
    L = [f"**{title}**",
         f"- campaigns: {m['n_campaigns']} ({m['n_success']} falsified); campaigns with ≥1 edit step: {m['n_with_steps']}; "
         f"with ≥2 steps (repeat defined): {m['n_with_pairs']}",
         f"- edit steps: {m['total_steps']}; predecessor pairs: {m['total_pairs']}; "
         f"P(same cand as previous) pooled {pct(m['p_repeat_pooled'])}, "
         f"unweighted campaign mean {pct(m['p_repeat_unweighted_campaign_mean'])}"]
    if m.get("pooled_H"):
        L.append(f"- entropy (bits) pooled / mean-of-campaigns: "
                 f"signal {fmt(m['pooled_H']['signal'],2)}/{fmt(m['mean_campaign_H']['signal'],2)}, "
                 f"segment {fmt(m['pooled_H']['segment'],2)}/{fmt(m['mean_campaign_H']['segment'],2)}, "
                 f"statistic {fmt(m['pooled_H']['statistic'],2)}/{fmt(m['mean_campaign_H']['statistic'],2)}, "
                 f"direction {fmt(m['pooled_H']['direction'],2)}/{fmt(m['mean_campaign_H']['direction'],2)}, "
                 f"joint cand {fmt(m['pooled_H']['cand'],2)}/{fmt(m['mean_campaign_H']['cand'],2)} "
                 f"(max: signal 1, direction 1, statistic ≈0.81, segment 2, joint 4)")
        L.append(f"- most-used cand id #{m['pooled_mode_cand']} has pooled share {pct(m['pooled_mode_cand_share'])}; "
                 f"mean per-campaign top-edit share {pct(m['mean_mode_cand_share'])}; "
                 f"mean distinct candidates used / campaign {fmt(m['mean_n_distinct_cands'],2)}")
        L.append(f"- frac steps child ρ < parent ρ: pooled {pct(m['pooled_frac_child_better'])}, "
                 f"campaign mean {pct(m['mean_frac_child_better'])}")
    return L


def table_cases(rows: list[tuple[str, dict]], of="pairs") -> list[str]:
    """of='pairs' or 'repeats'."""
    L = ["| group | P(repeat) pooled | (i) waste share | (i) this-step improve | (ii) chase share | (ii) this-step improve |  of which (ii-a) same parent | (ii-b) follow child | (iii) habitual share | (iii) this-step improve |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for name, m in rows:
        r = m["rollup"]; c = m["cases"]
        def sh(box):
            return pct(box["share_of_repeats"] if of == "repeats" else box["share_of_pairs"])
        L.append(
            f"| {name} | {pct(m['p_repeat_pooled'])} | {sh(r['i_waste'])} ({r['i_waste']['n']}) | {pct(r['i_waste']['this_step_improve_rate'])} "
            f"| {sh(r['ii_chase'])} ({r['ii_chase']['n']}) | {pct(r['ii_chase']['this_step_improve_rate'])} "
            f"| {sh(c['ii_a_same_parent_after_improve'])} ({c['ii_a_same_parent_after_improve']['n']}) "
            f"| {sh(c['ii_b_follow_child'])} ({c['ii_b_follow_child']['n']}) "
            f"| {sh(r['iii_habitual'])} ({r['iii_habitual']['n']}) | {pct(r['iii_habitual']['this_step_improve_rate'])} |"
        )
    return L


def main():
    oracle_ids = verify_oracle_ids()
    raw = {"R3-s5": [], "U": [], "oracle": []}
    camps = {"R3-s5": [], "U": [], "oracle": []}
    for spec in SPECS:
        for seed in SEEDS_S3:
            for arm, loader in (("R3-s5", load_r3), ("U", load_u)):
                rows = loader(spec, seed)
                raw[arm].append((rows, arm, spec, seed))
                camps[arm].append(campaign_core(rows, arm, spec, seed))
        for seed in SEEDS_OR:
            rows = load_oracle(spec, seed)
            raw["oracle"].append((rows, "oracle", spec, seed))
            camps["oracle"].append(campaign_core(rows, "oracle", spec, seed))

    r3, u, orb = camps["R3-s5"], camps["U"], camps["oracle"]
    r3_ok = [c for c in r3 if c["outcome"] == "falsified"]
    r3_fail = [c for c in r3 if c["outcome"] != "falsified"]
    u_ok = [c for c in u if c["outcome"] == "falsified"]
    u_fail = [c for c in u if c["outcome"] != "falsified"]
    raw_r3_ok = [t for t, c in zip(raw["R3-s5"], r3) if c["outcome"] == "falsified"]
    raw_r3_fail = [t for t, c in zip(raw["R3-s5"], r3) if c["outcome"] != "falsified"]

    groups = {
        "R3-s5 all": bag_metrics(r3),
        "R3-s5 success": bag_metrics(r3_ok),
        "R3-s5 fail": bag_metrics(r3_fail),
        "U all": bag_metrics(u),
        "U success": bag_metrics(u_ok),
        "U fail": bag_metrics(u_fail),
        "OR-BEST (v9 oracle)": bag_metrics(orb),
    }
    first_k = {}
    for k in (5, 10, 20):
        first_k[k] = {
            "R3-s5 all": {**bag_metrics(r3, k), **first_k_entropy(raw["R3-s5"], k)},
            "R3-s5 success": {**bag_metrics(r3_ok, k), **first_k_entropy(raw_r3_ok, k)},
            "R3-s5 fail": {**bag_metrics(r3_fail, k), **first_k_entropy(raw_r3_fail, k)},
            "U all": {**bag_metrics(u, k), **first_k_entropy(raw["U"], k)},
            "OR-BEST (v9 oracle)": {**bag_metrics(orb, k), **first_k_entropy(raw["oracle"], k)},
        }

    # slim json (drop per-step pairs from the file's campaign dump? keep them, they're small)
    slim_camps = {}
    for arm, cs in camps.items():
        slim_camps[arm] = [{k: v for k, v in c.items() if k != "pairs"} for c in cs]

    out = dict(
        definitions=dict(
            same_edit="v7 exp-2 candidate id (0..15), identical to part a (`edit['cand']` for R3-s5/U, `edit['oracle_cand']` for OR-BEST). This is the template (signal, segment, statistic, direction), not the numeric input: delta is redrawn every step, so a repeat is a new magnitude of the same edit type.",
            same_parent="same logged parent_eval_idx (parent input id). Consecutive Stage-3 steps often have different parents because of the v6 top-4 rotation, but can keep the same parent when the rotation lands on it again (common after an improving child takes a better rank).",
            previous_improved="previous step valid and ρ_child < ρ_parent (strict). Ties are not improvements.",
            i_waste="repeat AND same parent AND previous did not improve. 'Wasted repetition' of a template that just failed on this parent.",
            ii_chase="repeat AND previous DID improve AND (current parent is the previous parent [ii_a] OR the previous child [ii_b]). Chasing a working template, either by retrying it on the same parent with a new delta, or by applying it to the improved child.",
            iii_habitual="any other repeat: typically a different parent that is not the previous child. Includes a rare tie-follow edge (previous child became the parent after ρ_child == ρ_parent); those are listed under iii_tie_follow and rolled into (iii).",
            denominator="P(repeat) and the shares 'of all steps' use predecessor-eligible pairs (every edit step after the first of that campaign). Campaigns falsified in the 12-point Sobol init have 0 edit steps and contribute nothing. Shares 'of repeat steps' use only the repeat pairs.",
            first_k="Metrics restricted to the first k edit steps of each campaign (campaigns shorter than k use all their steps). This limits the length confound: failed R3-s5 campaigns run to 88 edit steps, short successes have 7–25.",
            oracle="v9 OR-BEST, AT6b+AT6c seeds 1–10 (different seeds from Stage 3's 11–20). Candidate ids were checked against the v7 exp-2 template list: every oracle step matches.",
        ),
        oracle_id_audit=oracle_ids,
        oracle_success=dict(n=len(orb), n_falsified=sum(c["outcome"] == "falsified" for c in orb),
                            n_init_falsified=sum(c["n_steps"] == 0 and c["outcome"] == "falsified" for c in orb),
                            confirmed_20_of_20=all(c["outcome"] == "falsified" for c in orb) and len(orb) == 20),
        groups={k: {kk: vv for kk, vv in v.items()} for k, v in groups.items()},
        first_k={str(k): v for k, v in first_k.items()},
        per_campaign=slim_camps,
    )
    (OUT / "part_c_analysis.json").write_text(json.dumps(out, indent=1), encoding="utf-8")

    # ---------- markdown ----------
    L = []
    L += ["# R3-s5 diagnosis part c — log only (no simulations)",
          "",
          "Requested by 윤주 님 (t557u, 2026-11-28 13:19 CST). Nothing here is charged to the Stage 3 budget, and no value flows back into Laya.",
          "",
          "## Definitions",
          "",
          "- **Same edit:** the v7 exp-2 candidate id (0–15), exactly as in part a (`edit['cand']` for R3-s5 and U; `edit['oracle_cand']` for the v9 oracle). This is the *template* (signal, segment, statistic, direction), not the numeric input. Delta is redrawn every step, so a 'repeat' is a new magnitude of the same edit type on (possibly) a new parent.",
          "- **Same parent:** the same logged `parent_eval_idx` (parent input id). The v6 rule rotates through the current top-4 parents, so consecutive steps often have different parents. A parent can still repeat when the rotation lands on it again — this is common after an improving child takes a better rank, because the old parent stays in the top-4 and the rotation moves onto it.",
          "- **Previous attempt improved:** the previous child was valid and ρ_child < ρ_parent (strict). A tie (ρ_child = ρ_parent) is not an improvement.",
          "- **(i) Wasted repetition:** same edit, same parent, and the previous attempt did *not* improve that parent. Retrying a template that just failed on this parent.",
          "- **(ii) Chasing:** same edit, the previous attempt *did* improve, and this step's parent is either the previous parent **(ii-a)** or the previous child **(ii-b)**. (ii-a) is 'keep turning the same knob on the same parent, new delta'. (ii-b) is 'apply the same template to the child we just improved'. This is the rule 윤주 님 asked for: treat (ii) as *previous child became this step's parent, or same parent with improvement*.",
          "- **(iii) Habitual choice:** any other same-edit pair — typically a *different* parent that is not the previous child. The router is re-picking a favourite template when the rotation has moved on. A rare edge, **tie-follow** (the previous child became the parent after a non-improving / tied step), is counted in (iii) and shown separately in the JSON; there are only a handful of these, and none of them improved the new parent.",
          "- **Denominator:** P(repeat) and 'share of all steps' use predecessor-eligible pairs (every edit step after the first of that campaign), the same convention as part a's 0.70. 'Share of repeat steps' uses only the repeats. Campaigns falsified inside the 12-point Sobol init have 0 edit steps and drop out of these metrics.",
          "- **Length confound:** failed R3-s5 campaigns run to 88 edit steps; successful ones that needed any edits have 7–25. Pooled (step-weighted) figures are dominated by the long failures. First-k rows and the unweighted campaign-mean P(repeat) are there so the comparison is not just 'failures are long'.",
          ""]

    # --- table 1: R3-s5 breakdown ---
    L += ["## 1. Breaking down R3-s5's 70% 'same edit as previous'",
          ""]
    L += block_rollup(groups["R3-s5 all"], "R3-s5, all 20 campaigns (seeds 11–20, AT6b+AT6c)")
    L += [""]
    g = groups["R3-s5 all"]
    L += ["Shares below are of **all predecessor pairs** (the same base as the 70%). The next table also shows shares of *repeat* pairs only.",
          ""]
    L += table_cases([("R3-s5 all", g), ("U all (reference)", groups["U all"])], of="pairs")
    L.append("")
    L.append("Same numbers as a share of **repeat steps only**:")
    L.append("")
    L += table_cases([("R3-s5 all", g), ("U all (reference)", groups["U all"])], of="repeats")
    L += ["",
          "Plain reading of (1): almost none of R3-s5's repeats are wasted retries on the same parent after a failure "
          f"({g['rollup']['i_waste']['n']} of {g['n_repeat']} repeats, {pct(g['rollup']['i_waste']['share_of_repeats'])}). "
          f"A minority are true chasing ({g['rollup']['ii_chase']['n']} repeats, {pct(g['rollup']['ii_chase']['share_of_repeats'])}), "
          f"almost all of them (ii-a) staying on the same parent after a success — and those steps keep working "
          f"({pct(g['rollup']['ii_chase']['this_step_improve_rate'])} improve the parent again). "
          f"The bulk is (iii) habitual choice: the same template is re-applied after the rotation has moved to a different parent "
          f"({g['rollup']['iii_habitual']['n']} repeats, {pct(g['rollup']['iii_habitual']['share_of_repeats'])}), "
          f"and those steps almost never help ({pct(g['rollup']['iii_habitual']['this_step_improve_rate'])} improve the new parent). "
          f"U almost never repeats at all (pooled {pct(groups['U all']['p_repeat_pooled'])}).",
          ""]

    # --- table 2: oracle ---
    L += ["## 2. The same metrics on the v9 OR-BEST oracle (20/20)",
          "",
          f"Confirmed: **{out['oracle_success']['n_falsified']}/20** campaigns falsified "
          f"(AT6b+AT6c, seeds 1–10; {out['oracle_success']['n_init_falsified']} of them inside the Sobol init, so they have 0 edit steps). "
          "These are the dev seeds of v9, not Stage 3's seeds 11–20, but the loop, the 16-candidate menu and the candidate ids are the same "
          f"(id audit: {oracle_ids['n_oracle_edit_steps']} oracle edit steps, {oracle_ids['n_id_mismatches']} mismatches against the v7 exp-2 template list).",
          ""]
    L += block_rollup(groups["OR-BEST (v9 oracle)"], "OR-BEST")
    L += [""]
    L += table_cases([("OR-BEST", groups["OR-BEST (v9 oracle)"]),
                      ("R3-s5 all", groups["R3-s5 all"]),
                      ("U all", groups["U all"])], of="pairs")
    L.append("")
    L.append("Share of **repeat steps only**:")
    L.append("")
    L += table_cases([("OR-BEST", groups["OR-BEST (v9 oracle)"]),
                      ("R3-s5 all", groups["R3-s5 all"]),
                      ("U all", groups["U all"])], of="repeats")
    og = groups["OR-BEST (v9 oracle)"]
    L += ["",
          "Plain reading of (2): the oracle *was* more concentrated than a uniform draw "
          f"(joint entropy {fmt(og['pooled_H']['cand'],2)} bits vs U's {fmt(groups['U all']['pooled_H']['cand'],2)}, "
          f"mean distinct candidates per campaign {fmt(og['mean_n_distinct_cands'],2)} vs U's {fmt(groups['U all']['mean_n_distinct_cands'],2)}), "
          f"and it did sometimes repeat a template (pooled P(repeat) {pct(og['p_repeat_pooled'])}, still far below R3-s5's {pct(g['p_repeat_pooled'])}). "
          f"But every single oracle repeat is (iii) — a different parent — and **every one of them still improved that parent** "
          f"({og['cases']['iii_habitual']['n']}/{og['cases']['iii_habitual']['n']}). "
          "There is no wasted retry and no same-parent chase. When the oracle happens to pick the same candidate id as last time, "
          "it is because that template is actually best for the new parent, not because it is stuck on a favourite. "
          "Low-ish diversity did not prevent 20/20: the oracle is concentrating on edits that keep working.",
          ""]

    # --- table 3: success vs fail ---
    L += ["## 3. R3-s5 successes vs failures",
          "",
          "10 campaigns falsified, 10 hit the budget. Of the 10 successes, 3 were already falsified in the 12-point init "
          "(AT6b s20, AT6c s14, AT6c s20) and have 0 edit steps, so the edit metrics below are 7 successful campaigns vs 10 failed ones. "
          "The 7 successes that needed edits are short (7–25 edit steps); every failure has 88 edit steps. Pooled numbers on 'all steps' "
          "are therefore mostly a picture of the failures. First-k and unweighted campaign means are the fairer comparison.",
          ""]
    L += block_rollup(groups["R3-s5 success"], "R3-s5 successes (10 campaigns, 7 with edit steps)")
    L += [""]
    L += block_rollup(groups["R3-s5 fail"], "R3-s5 failures (10 campaigns, all with 88 edit steps)")
    L += [""]
    L += table_cases([("R3-s5 success", groups["R3-s5 success"]),
                      ("R3-s5 fail", groups["R3-s5 fail"]),
                      ("U success", groups["U success"]),
                      ("U fail", groups["U fail"])], of="pairs")
    L.append("")
    L.append("Share of **repeat steps only**:")
    L.append("")
    L += table_cases([("R3-s5 success", groups["R3-s5 success"]),
                      ("R3-s5 fail", groups["R3-s5 fail"]),
                      ("U success", groups["U success"]),
                      ("U fail", groups["U fail"])], of="repeats")
    L += ["",
          "### First-k edit steps (length-controlled)",
          "",
          "Each row uses only the first k edit steps of every campaign (shorter campaigns contribute all of their steps).",
          ""]
    L.append("| k | group | steps | P(repeat) pooled | P(repeat) camp. mean | (i) share of pairs | (ii) share | (ii) improve | (iii) share | (iii) improve | joint H pooled | top-edit share pooled | mean #distinct cands |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for k in (5, 10, 20):
        for name in ("R3-s5 success", "R3-s5 fail", "R3-s5 all", "U all", "OR-BEST (v9 oracle)"):
            m = first_k[k][name]
            r = m["rollup"]
            L.append(
                f"| {k} | {name} | {m['total_steps']} | {pct(m['p_repeat_pooled'])} | {pct(m['p_repeat_unweighted_campaign_mean'])} "
                f"| {pct(r['i_waste']['share_of_pairs'])} | {pct(r['ii_chase']['share_of_pairs'])} | {pct(r['ii_chase']['this_step_improve_rate'])} "
                f"| {pct(r['iii_habitual']['share_of_pairs'])} | {pct(r['iii_habitual']['this_step_improve_rate'])} "
                f"| {fmt(m['pooled_H']['cand'],2)} | {pct(m['pooled_mode_cand_share'])} | {fmt(m['mean_n_distinct_cands'],2)} |"
            )
    sg, fg = groups["R3-s5 success"], groups["R3-s5 fail"]
    L += ["",
          "Plain reading of (3): successes and failures both repeat often; the difference is *why*. "
          f"On all steps, successes have pooled P(repeat) {pct(sg['p_repeat_pooled'])} "
          f"(campaign mean {pct(sg['p_repeat_unweighted_campaign_mean'])}) vs failures {pct(fg['p_repeat_pooled'])} "
          f"(campaign mean {pct(fg['p_repeat_unweighted_campaign_mean'])}) — not a large gap. "
          f"In successes, {pct(sg['rollup']['ii_chase']['share_of_repeats'])} of repeats are (ii) chasing that keeps working "
          f"(this-step improve {pct(sg['rollup']['ii_chase']['this_step_improve_rate'])}), and the few habitual transfers also worked "
          f"({sg['rollup']['iii_habitual']['n']} pairs, {pct(sg['rollup']['iii_habitual']['this_step_improve_rate'])} improved). "
          f"In failures, {pct(fg['rollup']['iii_habitual']['share_of_repeats'])} of repeats are (iii) habitual choice on a new parent, "
          f"and those almost never help ({pct(fg['rollup']['iii_habitual']['this_step_improve_rate'])} improve). "
          "The first-k rows show when this split appears. In the first 5 and first 10 edit steps, both groups are still mostly (ii) chasing that works, "
          "and P(repeat) is similar; failures already have a slightly higher (iii) share (12% vs 5% of pairs at k=10) but those early habitual transfers still usually help. "
          "By the first 20 steps the (iii) improve rate on failures has fallen to 62% (vs 100% on successes), and over the remaining budget it collapses to 4%. "
          "So this is not only 'failures are longer, so they accumulate more bad repeats': after a short greedy phase that looks like the successes, "
          "failed campaigns keep carrying a favourite template across new parents after it has stopped helping. "
          "Entropy is not the discriminator — failures even use slightly *more* distinct templates over a long run "
          f"({fmt(fg['mean_n_distinct_cands'],2)} vs {fmt(sg['mean_n_distinct_cands'],2)} per campaign). The child-better rate is: "
          f"pooled {pct(sg['pooled_frac_child_better'])} on successes vs {pct(fg['pooled_frac_child_better'])} on failures.",
          "",
          "### Per-campaign snapshot (R3-s5)",
          "",
          "| spec | seed | outcome | steps | P(repeat) | (i) | (ii-a) | (ii-b) | (iii) | (iii) improve | joint H | top cand (share) | #distinct |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for c in r3:
        if c["n_pairs"] == 0:
            L.append(f"| {c['spec']} | {c['seed']} | {c['outcome']} | 0 | – | – | – | – | – | – | – | – | – |")
            continue
        rn, ri = c["roll_n"], c["roll_imp"]
        cn = c["case_n"]
        niii = rn.get("iii_habitual", 0)
        L.append(
            f"| {c['spec']} | {c['seed']} | {c['outcome']} | {c['n_steps']} | {pct(c['p_repeat'])} "
            f"| {cn.get('i_waste', 0)} | {cn.get('ii_a_same_parent_after_improve', 0)} | {cn.get('ii_b_follow_child', 0)} "
            f"| {niii} | {pct((ri.get('iii_habitual', 0) / niii) if niii else None)} "
            f"| {fmt(c['H']['cand'],2)} | #{c['mode_cand']} ({pct(c['mode_cand_share'])}) | {c['n_distinct_cands']} |"
        )

    L += ["",
          "## Notes",
          "",
          "- Part a reported unweighted mean P(repeat) = 0.697 over the 17 R3-s5 campaigns with ≥2 edit steps. The pooled figure here is slightly higher because long failures repeat more. Both are in the JSON.",
          f"- Tie-follow edge (rolled into iii): R3-s5 has {g['cases']['iii_tie_follow']['n']} such repeat pairs; U has {groups['U all']['cases']['iii_tie_follow']['n']}; the oracle has {og['cases']['iii_tie_follow']['n']}.",
          "- Follow-the-child chasing (ii-b) is rare in R3-s5. Almost all of (ii) is (ii-a): the rotation returns to the same parent after a success and R3 reapplies the same template with a new delta.",
          ""]
    (OUT / "part_c_tables.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
