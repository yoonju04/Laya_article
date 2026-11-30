"""v18 part G analysis (research/laya_v18_G_protocol.md §2–§4). Reads saved answers only; no API call."""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
G = ROOT / "results/laya_v18/G"
MENU = json.loads((ROOT / "results/laya_v17/Bprime/menu.json").read_text())["items"]
B1 = {r["spec_id"]: r for r in json.loads((ROOT / "results/laya_v17/B/b1/b1_scores.json").read_text())["rows"]}
BP = ROOT / "results/laya_v17/Bprime/bprime_scores.json"   # written when B' is scored (after v17 A)
BPS = {r["spec_id"]: r for r in json.loads(BP.read_text())["rows"]} if BP.exists() else {}
GATE = {"o3", "o4", "o6"}


def agree(ans_q1, ans_q2, ref_q1, ref_q2):
    ok1 = ans_q1 in (ref_q1 if isinstance(ref_q1, list) else [ref_q1])
    if ref_q2 is None:
        return ok1
    return ok1 and ans_q2 == ref_q2


rows, tot = [], dict(input_tokens=0, output_tokens=0, reasoning_tokens=0, cost_usd=0.0, calls=0)
for it in MENU:
    sid = it["spec_id"]; a = json.loads((G / "menu" / f"{sid}.answer.json").read_text())
    for k in ("input_tokens", "output_tokens", "reasoning_tokens", "cost_usd"):
        tot[k] += a.get(k) or 0
    tot["calls"] += 1
    ok = a["status"] == "ok"
    q1, q2 = (a.get("q1"), a.get("q2")) if ok else (None, None)
    if q1 not in GATE:
        q2 = None
    lb = B1[sid]["laya"]
    grp = "ren" if it["renormalised"] else ("dwell" if it["dwell_s"] else "base")
    rows.append(dict(spec_id=sid, group=grp, section4_label=it.get("section4_label"), status=a["status"],
                     gpt=dict(q1=q1, q2=q2), human=it["human"], rule=it["rule"], laya_b1=lb,
                     laya_bprime_q2=(BPS.get(sid, {}).get("laya", {}) or {}).get("q2", "pending") if BPS else "pending",
                     agrees_human=agree(q1, q2, it["human"]["q1"], it["human"]["q2"]),
                     agrees_rule=agree(q1, q2, it["rule"]["q1"], it["rule"]["q2"]),
                     q1_equals_laya_b1=(q1 == lb["q1"]),
                     laya_b1_agrees_human=B1[sid]["agrees_human"],
                     tokens=dict(i=a.get("input_tokens"), o=a.get("output_tokens"), r=a.get("reasoning_tokens")),
                     cost_usd=a.get("cost_usd"), wall_s=(a.get("attempts") or [{}])[-1].get("wall_s"), n_attempts=len(a.get("attempts") or [])))


def rate(grp, key):
    rs = [r for r in rows if r["group"] == grp]
    return dict(n=len(rs), n_agree=sum(r[key] for r in rs), rate=round(sum(r[key] for r in rs) / len(rs), 3))


summ = {f"{k}_{g}": rate(g, k) for g in ("base", "dwell", "ren") for k in ("agrees_human", "agrees_rule", "q1_equals_laya_b1", "laya_b1_agrees_human")}
q2rows = [r for r in rows if r["human"]["q2"] is not None]
summ["q2_items"] = dict(n=len(q2rows), gpt_q2_eq_human=sum(r["gpt"]["q2"] == r["human"]["q2"] for r in q2rows))
free = []
for sid in ("AT51", "AT54"):
    p = G / "free" / f"{sid}.meta.json"
    if p.exists():
        m = json.loads(p.read_text()); free.append(m)
        for k in ("input_tokens", "output_tokens", "reasoning_tokens", "cost_usd"):
            tot[k] += m.get(k) or 0
        tot["calls"] += 1
json.dump(dict(rows=rows, summary=summ, free=free, totals=tot), open(G / "g_results.json", "w"), indent=1, ensure_ascii=False)


def fmt(q1, q2):
    q1 = "/".join(q1) if isinstance(q1, list) else q1
    return f"{q1}" + (f", {q2}" if q2 else "")


L = ["| Item | GPT Q1, Q2 | Human | Rule | Laya B1 (Q2 with X) | Laya B' Q2 | GPT = human | Laya B1 = human | tokens in/out (reasoning) | USD |",
     "|---|---|---|---|---|---|---|---|---|---|"]
for r in rows:
    lab = r["spec_id"] + (" (4절 사양)" if r["section4_label"] else "")
    bp = r["laya_bprime_q2"] if r["human"]["q2"] else "—"
    L.append(f"| {lab} | {fmt(r['gpt']['q1'], r['gpt']['q2']) if r['status']=='ok' else r['status']} | {fmt(r['human']['q1'], r['human']['q2'])} | "
             f"{fmt(r['rule']['q1'], r['rule']['q2'])} | {fmt(r['laya_b1']['q1'], r['laya_b1']['q2'])} | {bp} | {'✓' if r['agrees_human'] else '✗'} | "
             f"{'✓' if r['laya_b1_agrees_human'] else '✗'} | {r['tokens']['i']}/{r['tokens']['o']} ({r['tokens']['r']}) | {r['cost_usd']:.4f} |")
(G / "g_menu_table.md").write_text("\n".join(L) + "\n")
print("\n".join(L)); print(json.dumps(summ, indent=1)); print(json.dumps(tot))
