"""v19 E4 analysis (CPU only; no GPU, no simulation). Reads the scorer's jsonl files and the labels, writes
results/laya_v19/E4/e4_results.json, e4_results.md and r7a_scores_for_v21.json (sid -> R7a scores, val + A3).

  python -m experiments.laya_v19.e4_analyze [--e4 results/laya_v19/E4] [--a3 results/laya_v19/A3]

Metrics (protocol E4 + deviations [13], [13d], [15]); R7a alone, R3 reused from r3_scores_s6_10.json (val) and from the
logged R3 top-5 order (A3):
  per model and set: mean true rank of the top-1 under rho1 (and under V2, val only; average ranks for ties, 1 = best),
  top-1 / top-3 hit, mean rank on true dead-end states; A2 (i) normalised improvement capture
  max(0, rho_p - rho_top) / (rho_p - min rho) (states with an improving candidate), (ii) fraction of those states where the
  top-1 improves on the parent, #states without an improving candidate, expected (ii) under A_R7 sampling.
  A_R7(i) = score_i / sum_j score_j (the model's win-probability distribution over the candidates; [15]).
  A4: entropy of A_R7, base-option vs all-pairs (val). Scoring-speed rule: base-option scoring is used iff
  mean V2-rank(base top-1) - mean V2-rank(all-pairs top-1) < 0.3.
  Gate, literal reading of [11]+[13]+[13d] fixed in [15] BEFORE any E4 result: G_capture = R7a capture(i) > R3 capture(i) on
  the 120 val states; G_direct = R7a mean top-1 rho1-rank < R3's on the 101 A3 states; gate passes iff both. Reported with
  the A3 campaign-level bootstrap CI (stream 19500, 10,000 resamples) and sign tests (descriptive).
"""
from __future__ import annotations

import argparse
import ast
import json
import math
import re
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
BOOT_STREAM = 19500
N_BOOT = 10000
SPEED_DIFF = 0.3


def avg_rank(x: np.ndarray, i: int) -> float:
    return 1.0 + float((x < x[i]).sum()) + 0.5 * float((x == x[i]).sum() - 1)


def lit(v):
    return ast.literal_eval(v) if isinstance(v, str) else v


def jl(p: Path) -> dict:
    return {r["sid"]: r for r in (json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip())}


def campaign_of(sid: str) -> str:
    m = re.fullmatch(r"(?:A3_)?(.+)_e\d+", sid)
    assert m, sid
    return m.group(1)


def state_row(order, cand_n, rho, rho_p, v2=None, dead=None, probs=None):
    """order: local indices best-first. rho: array (inf = invalid)."""
    i = order[0]
    r = dict(rank1=avg_rank(rho, i), hit1=float(rho[i] == rho.min()), hit3=float(rho.min() in {rho[j] for j in order[:3]}),
             eligible=bool((rho < rho_p).any()))
    if v2 is not None:
        r.update(rank2=avg_rank(v2, i), hit1_v2=float(v2[i] == v2.min()), hit3_v2=float(v2.min() in {v2[j] for j in order[:3]}))
    if dead is not None:
        r["dead"] = bool(dead)
    if r["eligible"]:
        r["capture"] = max(0.0, rho_p - rho[i]) / (rho_p - rho.min())
        r["top1_imp"] = float(rho[i] < rho_p)
        if probs is not None:
            r["exp_imp"] = float((probs * (rho < rho_p)).sum())
    return r


def summarize(rows: list[dict]) -> dict:
    el = [r for r in rows if r["eligible"]]
    out = dict(n=len(rows), n_no_improving=len(rows) - len(el), mean_rank1=float(np.mean([r["rank1"] for r in rows])),
               top1_hit=float(np.mean([r["hit1"] for r in rows])), top3_hit=float(np.mean([r["hit3"] for r in rows])),
               capture=float(np.mean([r["capture"] for r in el])) if el else None,
               top1_improves_rate=float(np.mean([r["top1_imp"] for r in el])) if el else None)
    if "exp_imp" in (el[0] if el else {}):
        out["expected_improves_rate_under_A"] = float(np.mean([r["exp_imp"] for r in el]))
    if rows and "rank2" in rows[0]:
        out.update(mean_rank2=float(np.mean([r["rank2"] for r in rows])), top1_hit_v2=float(np.mean([r["hit1_v2"] for r in rows])),
                   top3_hit_v2=float(np.mean([r["hit3_v2"] for r in rows])))
    de = [r for r in rows if r.get("dead")]
    out["n_dead_end"] = len(de)
    if de:
        out["dead_end_mean_rank1"] = float(np.mean([r["rank1"] for r in de]))
        if "rank2" in de[0]:
            out["dead_end_mean_rank2"] = float(np.mean([r["rank2"] for r in de]))
    return out


def sign_test(a: list[float], b: list[float]) -> dict:
    """Exact two-sided sign test on paired lower-is-better values; ties excluded. W = a lower."""
    w = sum(x < y - 1e-12 for x, y in zip(a, b)); l = sum(x > y + 1e-12 for x, y in zip(a, b)); t = len(a) - w - l
    n = w + l
    p = 1.0 if n == 0 else min(1.0, 2 * sum(math.comb(n, k) for k in range(0, min(w, l) + 1)) / 2 ** n)
    return dict(W=w, L=l, T=t, p=p)


def by_campaign(rows_by_sid: dict, key="rank1") -> dict:
    g = defaultdict(list)
    for sid, r in rows_by_sid.items():
        g[campaign_of(sid)].append(r[key])
    return {k: float(np.mean(v)) for k, v in g.items()}


def entropy(p: np.ndarray) -> float:
    p = p[p > 0]
    return float(-(p * np.log(p)).sum())


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--e4", default=str(ROOT / "results/laya_v19/E4"))
    ap.add_argument("--a3", default=str(ROOT / "results/laya_v19/A3"))
    ap.add_argument("--root", default=str(ROOT))
    a = ap.parse_args(argv)
    root, E4, A3 = Path(a.root), Path(a.e4), Path(a.a3)
    lab = {s["sid"]: s for s in json.loads((root / "results/laya_v19/E2/labels.json").read_text(encoding="utf-8"))["states"] if s["split"] == "val"}
    r3 = {s["step_id"]: s for s in json.loads((root / "results/laya_v13/r3_scores_s6_10.json").read_text(encoding="utf-8"))["steps"]}
    r7 = jl(E4 / "r7a_val.jsonl"); r7b = jl(E4 / "r7a_base_val.jsonl"); r35 = jl(E4 / "r3_5c_val.jsonl"); r7a3 = jl(E4 / "r7a_a3.jsonl")
    assert set(r7) == set(r7b) == set(r35) == set(lab) and len(lab) == 120, "val scoring incomplete"
    a3st = json.loads((A3 / "a3_states.json").read_text(encoding="utf-8"))["states"]
    assert set(r7a3) == {s["sid"] for s in a3st} and len(a3st) == 101, "A3 scoring incomplete"

    rows = defaultdict(dict)           # (model, set) -> sid -> state row
    ent = dict(all_pairs=[], base=[]); scores_v21 = {}
    for sid, s in lab.items():
        rho, v2 = np.array(s["rho1"], float), np.array(s["V2"], float)
        rp, dead = float(s["parent_rho"]), s["true_dead_end"]
        n = len(rho)
        for name, rec in (("R7a", r7[sid]), ("R7a-base", r7b[sid])):
            assert rec["cand_ids"] == s["cand_ids"]
            sc = np.array(rec["scores"], float); A = sc / sc.sum()
            rows[(name, "val")][sid] = state_row(rec["order_local"], n, rho, rp, v2, dead, A)
            ent["all_pairs" if name == "R7a" else "base"].append(entropy(A) / math.log(n))
        scores_v21[sid] = r7[sid]["scores"]
        assert r35[sid]["cand_ids"] == s["cand_ids"] and r3[sid]["cand_ids"] == s["cand_ids"]
        rows[("R3-5C", "val")][sid] = state_row(r35[sid]["order_local"], n, rho, rp, v2, dead)
        rows[("R3", "val")][sid] = state_row(r3[sid]["order_local"], n, rho, rp, v2, dead)
    a3res = {}
    a3_extra = dict(invalid_cands=0, r3_top1_is_logged_child=0)
    for st in a3st:
        sid = st["sid"]
        res = json.loads((A3 / "states" / f"{int(st['idx']):04d}.json").read_text(encoding="utf-8"))
        cs = lit(res["cands"]); cids = [int(c["cand"]) for c in cs]
        assert r7a3[sid]["cand_ids"] == cids
        rho = np.array([np.inf if c["rho1"] is None else float(c["rho1"]) for c in cs], float)
        a3_extra["invalid_cands"] += int(np.isinf(rho).sum())
        rp = float(st["parent_rho"]); dead = bool(rho.min() >= rp)
        sc = np.array(r7a3[sid]["scores"], float); A = sc / sc.sum()
        rows[("R7a", "a3")][sid] = state_row(r7a3[sid]["order_local"], len(rho), rho, rp, None, dead, A)
        o3 = list(lit(st["r3_order_local"]))
        rows[("R3", "a3")][sid] = state_row(o3, len(rho), rho, rp, None, dead)
        a3_extra["r3_top1_is_logged_child"] += int(cids[o3[0]] == int(st["logged_choice_tpl"]))
        scores_v21[sid] = r7a3[sid]["scores"]

    res = dict(protocol="laya_v19_E4", model="R7a only (deviations [13d])", n_val=120, n_a3=101, summary={}, a3_extra=a3_extra)
    for (m, s), d in sorted(rows.items(), key=lambda x: (x[0][1], x[0][0])):
        res["summary"][f"{m}|{s}"] = summarize(list(d.values()))
        # per spec, descriptive
        for sp in ("AT6b", "AT6c"):
            sub = [r for sid, r in d.items() if (lab[sid]["spec"] if s == "val" else next(x["spec"] for x in a3st if x["sid"] == sid)) == sp]
            res["summary"][f"{m}|{s}|{sp}"] = summarize(sub)
    # scoring-speed rule
    d_speed = res["summary"]["R7a-base|val"]["mean_rank2"] - res["summary"]["R7a|val"]["mean_rank2"]
    res["scoring_speed_rule"] = dict(mean_v2_rank_all_pairs=res["summary"]["R7a|val"]["mean_rank2"],
                                     mean_v2_rank_base=res["summary"]["R7a-base|val"]["mean_rank2"], diff=d_speed,
                                     threshold=SPEED_DIFF, online_scoring="base-option" if d_speed < SPEED_DIFF else "all-pairs")
    res["A4_entropy_over_log_K"] = dict(all_pairs=float(np.mean(ent["all_pairs"])), base_option=float(np.mean(ent["base"])))
    # gate (literal reading, [15])
    cap_r7, cap_r3 = res["summary"]["R7a|val"]["capture"], res["summary"]["R3|val"]["capture"]
    rk_r7, rk_r3 = res["summary"]["R7a|a3"]["mean_rank1"], res["summary"]["R3|a3"]["mean_rank1"]
    res["gate"] = dict(G_capture=dict(r7a=cap_r7, r3=cap_r3, pass_=bool(cap_r7 > cap_r3)),
                       G_direct=dict(r7a_mean_rank1_a3=rk_r7, r3_mean_rank1_a3=rk_r3, pass_=bool(rk_r7 < rk_r3)),
                       gate_pass=bool(cap_r7 > cap_r3 and rk_r7 < rk_r3),
                       note="literal reading of [11]+[13]+[13d], fixed in [15] before any result; a verdict is the user's/parent's to state")
    # campaign-level comparisons (descriptive)
    cmp = {}
    for s in ("val", "a3"):
        c7, c3 = by_campaign(rows[("R7a", s)]), by_campaign(rows[("R3", s)])
        ks = sorted(c7); cmp[f"R7a_vs_R3|{s}"] = dict(n_campaigns=len(ks), **sign_test([c7[k] for k in ks], [c3[k] for k in ks]),
                                                      mean_diff=float(np.mean([c7[k] - c3[k] for k in ks])))
    c5, c3 = by_campaign(rows[("R3-5C", "val")]), by_campaign(rows[("R3", "val")])
    ks = sorted(c5)
    cmp["R3-5C_vs_R3|val (t584u addendum; descriptive)"] = dict(n_campaigns=len(ks), **sign_test([c5[k] for k in ks], [c3[k] for k in ks]),
                                                              mean_diff=float(np.mean([c5[k] - c3[k] for k in ks])))
    for k, t in (("rank1", "rho1"), ("rank2", "V2")):
        c5k, c3k = by_campaign(rows[("R3-5C", "val")], k), by_campaign(rows[("R3", "val")], k)
        cmp[f"R3-5C_vs_R3|val|mean_{k}_{t}"] = dict(r3_5c=float(np.mean(list(c5k.values()))), r3=float(np.mean(list(c3k.values()))))
    # bootstrap CI R7a - R3 mean top-1 rho1 rank, A3, resampling campaigns
    c7, c3 = by_campaign(rows[("R7a", "a3")]), by_campaign(rows[("R3", "a3")])
    g7, g3 = defaultdict(list), defaultdict(list)
    for sid in rows[("R7a", "a3")]:
        g7[campaign_of(sid)].append(rows[("R7a", "a3")][sid]["rank1"]); g3[campaign_of(sid)].append(rows[("R3", "a3")][sid]["rank1"])
    ks = sorted(g7); rng = np.random.default_rng(np.random.SeedSequence([BOOT_STREAM, 0]))
    diffs = []
    for _ in range(N_BOOT):
        pick = rng.integers(0, len(ks), len(ks))
        x7 = np.concatenate([g7[ks[i]] for i in pick]); x3 = np.concatenate([g3[ks[i]] for i in pick])
        diffs.append(x7.mean() - x3.mean())
    res["A3_bootstrap_R7a_minus_R3_mean_rank1"] = dict(stream=BOOT_STREAM, n_boot=N_BOOT, n_campaigns=len(ks),
        point=float(np.mean(np.concatenate([g7[k] for k in ks])) - np.mean(np.concatenate([g3[k] for k in ks]))),
        ci95=[float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))])
    res["comparisons"] = cmp
    res["uniform_reference"] = {}
    for s, src in (("val", None), ("a3", None)):
        caps, imps, ranks = [], [], []
        for sid in rows[("R7a", s)]:
            if s == "val":
                rho, rp = np.array(lab[sid]["rho1"], float), float(lab[sid]["parent_rho"])
            else:
                st = next(x for x in a3st if x["sid"] == sid)
                rj = json.loads((A3 / "states" / f"{int(st['idx']):04d}.json").read_text(encoding="utf-8"))
                rho = np.array([np.inf if c["rho1"] is None else float(c["rho1"]) for c in lit(rj["cands"])], float); rp = float(st["parent_rho"])
            ranks.append(np.mean([avg_rank(rho, i) for i in range(len(rho))]))
            if (rho < rp).any():
                caps.append(np.mean(np.maximum(0, rp - rho) / (rp - rho.min()))); imps.append(float((rho < rp).mean()))
        res["uniform_reference"][s] = dict(mean_rank1=float(np.mean(ranks)), capture=float(np.mean(caps)), improves_rate=float(np.mean(imps)))
    (E4 / "e4_results.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    (E4 / "r7a_scores_for_v21.json").write_text(json.dumps(scores_v21), encoding="utf-8")
    md = ["# v19 E4 results (R7a only; analysis code e4_analyze.py)", "", "| model | set | n | mean rank rho1 | top1 | top3 | capture | top-1 improves | exp. improves (A_R7) | no-improving states | mean rank V2 | dead-end n / rank rho1 |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    f = lambda v: "" if v is None else f"{v:.3f}"
    for k, v in res["summary"].items():
        if k.count("|") != 1:
            continue
        m, s = k.split("|")
        md.append(f"| {m} | {s} | {v['n']} | {f(v['mean_rank1'])} | {f(v['top1_hit'])} | {f(v['top3_hit'])} | {f(v['capture'])} | {f(v['top1_improves_rate'])} | {f(v.get('expected_improves_rate_under_A'))} | {v['n_no_improving']} | {f(v.get('mean_rank2'))} | {v['n_dead_end']} / {f(v.get('dead_end_mean_rank1'))} |")
    md += ["", "Scoring-speed rule: " + json.dumps(res["scoring_speed_rule"]), "", "A4 entropy/log K: " + json.dumps(res["A4_entropy_over_log_K"]),
           "", "Gate: " + json.dumps(res["gate"]), "", "A3 bootstrap: " + json.dumps(res["A3_bootstrap_R7a_minus_R3_mean_rank1"]), "",
           "Campaign-level comparisons: " + json.dumps(res["comparisons"], indent=1), "", "Uniform reference: " + json.dumps(res["uniform_reference"])]
    (E4 / "e4_results.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
