"""v18 part K (research/laya_v18_K_protocol.md): time and cost per counterexample from existing logs only.
No simulation, MATLAB, GPU or LLM call.  python -m experiments.laya_v18.k_analyze [PC_A_CAMPAIGNS_SNAPSHOT]"""
from __future__ import annotations
import glob, json, math, re, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
R = ROOT / "results"
OUT = R / "laya_v18/K"
PIN, POUT = 0.25, 2.00
S4 = {"AT51", "AT54"}


def jl(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


def q(v):
    v = [x for x in v if x is not None and not (isinstance(x, float) and math.isnan(x))]
    if not v:
        return None
    a = np.percentile(v, [25, 50, 75])
    return dict(q1=float(a[0]), med=float(a[1]), q3=float(a[2]), n=len(v))


rows = []


def add(method, spec, source, camps, sims_s=None, dec_s=None, dec_kind="", usd=None, notes=""):
    """camps: list of dict(seed, ok, ttff, attempted, wall_s, sim_s, usd)"""
    n = len(camps); succ = [c for c in camps if c["ok"]]
    tot_wall = sum(c["wall_s"] for c in camps); tot_sims = sum(c["attempted"] for c in camps)
    row = dict(method=method, spec=spec, source=source, label="4절 사양" if spec.split("_")[0] in S4 else "",
               n=n, succ=len(succ), mean_ttff=float(np.mean([c["ttff"] if c["ok"] else 101 for c in camps])) if n else None,
               wall_campaign=q([c["wall_s"] for c in camps]), sim_per=q(sims_s) if sims_s else None,
               decision=q(dec_s) if dec_s else None, decision_kind=dec_kind,
               time_to_ce_success=q([c["wall_s"] for c in succ]),
               time_per_ce=(tot_wall / len(succ)) if succ else None, total_wall_s=tot_wall,
               sims_per_ce=(tot_sims / len(succ)) if succ else None, total_sims=tot_sims, notes=notes)
    if usd is not None or any(c.get("usd") is not None for c in camps):
        tot_usd = sum(c.get("usd") or 0 for c in camps)
        row.update(total_usd=tot_usd, usd_per_ce=(tot_usd / len(succ)) if succ else None,
                   usd_to_ce_success=q([c["usd"] for c in succ]))
    rows.append(row); return row


def evals_stats(files, kind):
    sims, dec = [], []
    for f in files:
        L = jl(f); prev = 0.0
        for r in L:
            if r.get("sim_s") is not None:
                sims.append(r["sim_s"])
            if kind == "gp" and r.get("selected_by") == "gp":
                dec.append((r.get("acq_s") or 0) + (r.get("feat_s") or 0))
            elif kind == "r3" and r.get("r3_score_s") is not None:
                dec.append(r["r3_score_s"])
            elif kind == "u" and r.get("cand_source") not in (None, "init") and r.get("t_wall") is not None:
                dec.append(max(0.0, r["t_wall"] - prev - (r.get("sim_s") or 0)))
            prev = r.get("t_wall", prev)
    return sims, dec


def camp_from(c):
    return dict(seed=c["seed"], ok=c["outcome"] == "falsified", ttff=c.get("ttff"), attempted=c["attempted"],
                wall_s=c["wall_s"], sim_s=c.get("sim_s"))


# ---------- v17 A (U, U-D, R3-D, R3) from the PC snapshot of campaigns.jsonl ----------
snap = Path(sys.argv[1]) if len(sys.argv) > 1 else R / "laya_v18/K/inputs/v17A_campaigns_pc_snapshot_1835CST.jsonl"
A = jl(snap) if snap else jl(R / "laya_v17/A/campaigns.jsonl")
for arm in ("U", "U-D", "R3-D", "R3"):
    for spec in ("AT6b", "AT6c"):
        cs = [camp_from(c) for c in A if c["arm"] == arm and c["property"] == spec]
        exp = 20 if arm != "R3" else 10   # per spec: seeds 21–40 (R3: 21–30)
        if not cs:
            rows.append(dict(method=arm, spec=spec, source="v17 A", n=0, notes=f"pending: 0/{exp} campaigns finished at snapshot")); continue
        files = sorted(glob.glob(str(R / f"laya_v17/A/{spec}_{arm}_s*.jsonl")))
        files = [f for f in files if Path(f).with_suffix(".done").exists()]
        sims, dec = evals_stats(files, "r3" if arm.startswith("R3") else "u")
        note = "" if len(cs) == exp else f"partial: {len(cs)}/{exp} campaigns at snapshot"
        if arm.startswith("R3"):
            note += ("; " if note else "") + f"per-step R3 score time from {len(files)} per-eval logs on the box"
            camp_dec = [(c["wall_s"] - (c["sim_s"] or 0)) / max(1, c["attempted"] - 12) for c in cs]
            dec_kind = "R3 GPU scoring per router step (r3_score_s)"
        else:
            dec_kind = "U/U-D edit generation per step (t_wall increment − sim_s)"
        add(arm, spec, "v17 A s21–40" if arm != "R3" else "v17 A s21–30", cs, sims, dec, dec_kind, notes=note)

# ---------- v13 Stage 3 U, A(=GP-ρ) and R3-s5 (AT6b/AT6c s11–20) ----------
for spec in ("AT6b", "AT6c"):
    st = R / f"laya_v13/stage3/{spec.lower()}"
    C = jl(st / "campaigns.jsonl")
    for arm, name in (("U", "U"), ("A", "GP-ρ")):
        cs = [camp_from(c) for c in C if c["arm"] == arm]
        sims, dec = evals_stats(sorted(glob.glob(str(st / f"{spec}_{arm}_s*.jsonl"))), "gp" if arm == "A" else "u")
        add(name, spec, "v13 Stage 3 s11–20", cs, sims, dec,
            "GP acq_s+feat_s per GP step" if arm == "A" else "U edit generation per step (t_wall increment − sim_s)")
    d = R / f"laya_v13/r3s5_diag/r3s5_stage3_logs/{spec.lower()}"
    cs = [camp_from(c) for c in jl(d / "campaigns.jsonl")]
    sims, dec = evals_stats(sorted(glob.glob(str(d / f"{spec}_R3-s5_s*.jsonl"))), "r3")
    add("R3-s5", spec, "v13 App. A.1 s11–20", cs, sims, dec, "R3 GPU scoring per router step (r3_score_s)")

# ---------- v17 B2 GP-ρ, GP-J (AT51 s11–50, AT54 s11–30) ----------
B2 = jl(R / "laya_v17/B/b2/campaigns.jsonl")
for arm, name in (("GP-rho", "GP-ρ"), ("GP-J", "GP-J")):
    for spec in ("AT51", "AT54"):
        cs = [camp_from(c) for c in B2 if c["arm"] == arm and c["property"] == spec]
        sims, dec = evals_stats(sorted(glob.glob(str(R / f"laya_v17/B/b2/{spec}_{arm}_s*.jsonl"))), "gp")
        add(name, spec, "v17 B2 " + ("s11–50" if spec == "AT51" else "s11–30"), cs, sims, dec, "GP acq_s+feat_s per GP step")

# ---------- LLM-F ----------
def llmf(pattern, source):
    groups = {}
    for f in sorted(glob.glob(str(R / pattern))):
        m = re.search(r"/([^/]+)_B4_llmfals_s(\d+)\.evals\.jsonl$", f)
        groups.setdefault(m.group(1), []).append((int(m.group(2)), f))
    for spec, lst in sorted(groups.items()):
        cs, calls, incomplete = [], [], []
        for seed, f in sorted(lst):
            done = Path(f.replace(".evals.jsonl", ".done"))
            if not done.exists():
                incomplete.append(seed); continue
            wall = float(re.search(r"wall_s=([\d,\.]+)", done.read_text()).group(1).replace(",", ""))
            L = jl(f)
            fi = next((i for i, r in enumerate(L) if r["robustness"] is not None and r["robustness"] < 0), None)
            ti = sum(r.get("input_tokens") or 0 for r in L); to = sum(r.get("output_tokens") or 0 for r in L)
            calls += [r["call_s"] for r in L if r.get("call_s") is not None]
            cs.append(dict(seed=seed, ok=fi is not None, ttff=(fi + 1) if fi is not None else None, attempted=len(L),
                           wall_s=wall, usd=ti * PIN / 1e6 + to * POUT / 1e6, tok_in=ti, tok_out=to))
        note = "LLM-F's own logged ρ; per-sim time not logged"
        if incomplete:
            note += f"; excluded (no .done, incomplete): seeds {incomplete}"
        r = add("LLM-F", spec, source, cs, None, calls, "gpt-5-mini call_s per LLM call", usd=True, notes=note)
        r["tokens_in"] = sum(c["tok_in"] for c in cs); r["tokens_out"] = sum(c["tok_out"] for c in cs)

llmf("raw/v2_b3/*.evals.jsonl", "v2_b3")
llmf("laya_v15/A/a1/raw/*.evals.jsonl", "v15 A1")
llmf("laya_v16/A/llmf/raw/*.evals.jsonl", "v16-A")

# ---------- R3 training cost ----------
orc_n, orc_s, bud_n, bud_s, per = 0, 0.0, 0, 0.0, {}
BUD_NF, TW = [], []
for f in sorted(glob.glob(str(R / "laya_v9/lane*/*_ORBEST_s*.oracle.jsonl"))):
    m = re.search(r"/(AT6[bc])_ORBEST_s(\d+)\.oracle", f); spec, seed = m.group(1), int(m.group(2))
    if seed > 5:
        continue
    n = s = 0
    for st in jl(f):
        for c in st["candidates"]:
            if c.get("sim_s") is not None:
                n += 1; s += c["sim_s"]
    B = jl(f.replace(".oracle.jsonl", ".jsonl"))
    bn = len(B); bs = sum(r.get("sim_s") or 0 for r in B)
    bs_nofirst = sum(r.get("sim_s") or 0 for r in B if r["eval_idx"] != 1)
    tw = max(r.get("t_wall") or 0 for r in B)
    orc_n += n; orc_s += s; bud_n += bn; bud_s += bs; BUD_NF.append(bs_nofirst); TW.append(tw)
    per[f"{spec}_s{seed}"] = dict(oracle_sims=n, oracle_sim_s=round(s, 1), budget_sims=bn, budget_sim_s=round(bs, 1),
                                  first_eval_sim_s=round(B[0].get("sim_s") or 0, 1), campaign_t_wall_s=round(tw, 1))
train_txt = (R / "laya_v13/r3_train_s1_5_mb2.out").read_text()
train = json.loads(re.search(r"RESULT (\{.*\})", train_txt).group(1))
training = dict(checkpoint="results/laya_v13/r3_ckpt_s1_5", rows=train["rows"], gpu_train_s=train["wall_s"],
                gpu_train_h=train["wall_s"] / 3600, gpu="RTX 5070 Laptop 8 GB (peak alloc %.2f GB)" % train["peak_alloc_GB"],
                oracle_source="v9 OR-BEST AT6b/AT6c seeds 1–5", oracle_sims=orc_n, oracle_sim_s=orc_s,
                budget_sims_same_campaigns=bud_n, budget_sim_s=bud_s, total_matlab_sims=orc_n + bud_n,
                budget_sim_s_excl_first_eval=sum(BUD_NF), oracle_campaigns_wall_s=sum(TW), per_campaign=per,
                note="sim_s is MATLAB simulation time only (wall of the oracle campaigns not logged per step); "
                     "training GPU time from the RESULT line of r3_train_s1_5_mb2.out")
train_cost_s = orc_s + bud_s + train["wall_s"]   # protocol §3: oracle + budget sim_s of the v9 seeds 1–5 campaigns + GPU training
for r in rows:
    if r["method"] in ("R3-s5", "R3-D", "R3") and r.get("succ"):
        r["time_per_ce_amortised"] = (r["total_wall_s"] + train_cost_s) / r["succ"]
        r["time_per_ce_amortised_excl_stalls"] = (r["total_wall_s"] + orc_s + sum(BUD_NF) + train["wall_s"]) / r["succ"]
        r["sims_per_ce_amortised"] = (r["total_sims"] + orc_n + bud_n) / r["succ"]

OUT.mkdir(parents=True, exist_ok=True)
json.dump(dict(rows=rows, r3_training=training, train_cost_s_charged=train_cost_s,
               price=dict(model="gpt-5-mini", usd_per_1M_in=PIN, usd_per_1M_out=POUT,
                          source="https://developers.openai.com/api/docs/pricing (standard tier, read 2026-11-29)"),
               snapshot=str(snap) if snap else None), open(OUT / "k_table.json", "w"), indent=1, ensure_ascii=False)


def f1(x, d=1):
    return "—" if x is None else (f"{x:,.{d}f}")


def fq(qq, d=1):
    return "—" if not qq else f"{qq['med']:,.{d}f} ({qq['q1']:,.{d}f}–{qq['q3']:,.{d}f})"


def hm(s):
    return "—" if s is None else (f"{s/60:,.1f} min" if s < 3600 else f"{s/3600:,.2f} h")


L = ["| Method | Spec | Source | n | Succ | Mean TTFF | Campaign wall s, med (IQR) | Sim s, med | Decision s/step, med (IQR) | Time to CE (successes), med (IQR) | **Time per CE** (Σwall/succ) | Sims per CE | **USD per CE** | Notes |",
     "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
order = ["U", "U-D", "GP-ρ", "GP-J", "R3-s5", "R3-D", "R3", "LLM-F"]
for r in sorted(rows, key=lambda r: (r["spec"].split("_")[0], r["spec"], order.index(r["method"]), r["source"])):
    if not r.get("n"):
        L.append(f"| {r['method']} | {r['spec']} | {r['source']} | 0 | — | — | — | — | — | — | — | — | — | {r['notes']} |"); continue
    sp = r["spec"] + (" (4절 사양)" if r.get("label") else "")
    usd = "—" if "usd_per_ce" not in r else ("∞ (0 succ)" if r["usd_per_ce"] is None else f"${r['usd_per_ce']:.3f}")
    tpc = "∞ (0 succ)" if r["time_per_ce"] is None else hm(r["time_per_ce"])
    if r.get("time_per_ce_amortised"):
        tpc += f"; +training on one spec: {hm(r['time_per_ce_amortised'])}"
    spc = "∞" if r["sims_per_ce"] is None else f1(r["sims_per_ce"], 0)
    L.append(f"| {r['method']} | {sp} | {r['source']} | {r['n']} | {r['succ']} | {f1(r['mean_ttff'])} | {fq(r['wall_campaign'], 0)} | "
             f"{f1(r['sim_per']['med'], 2) if r.get('sim_per') else '—'} | {fq(r.get('decision'), 2)} | {fq(r['time_to_ce_success'], 0)} | {tpc} | {spc} | {usd} | {r['notes']} |")
(OUT / "k_table_rows.md").write_text("\n".join(L) + "\n")
print("\n".join(L)); print(json.dumps({k: v for k, v in training.items() if k != "per_campaign"}, indent=1, ensure_ascii=False))
