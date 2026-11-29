"""B1: untrained base Laya (L0 multilingual) scores the B0 Q1/Q2 menus pairwise, both orders.

Must not run until the B0 menu / states / this scorer are committed.

Usage on the PC (.venv-laya-gpu, HF_HUB_OFFLINE=1):
  python -u -m experiments.laya_v17.b1_score --menu results/laya_v17/B/b0/menu.json \\
      --states results/laya_v17/B/b0/states.json --out results/laya_v17/B/b1 --i-am-launching
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")

from experiments.laya_v17 import refuse_spec, SECTION4_SPECS


def tie_key(spec_id: str, qid: str, option_id: str) -> str:
    return hashlib.sha256(f"{spec_id}|{qid}|{option_id}".encode("utf-8")).hexdigest()


def aggregate_pairwise_scores(pair_probs: dict[tuple[int, int], tuple[float, float]], n: int) -> dict:
    """Same formula as experiments.laya_v10.prompts.aggregate_pairwise_scores (inlined: GPU venv has no scipy)."""
    win = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            pA_ij, pB_ij = pair_probs[(i, j)]
            pA_ji, pB_ji = pair_probs[(j, i)]
            p_i = 0.5 * (float(pA_ij) + float(pB_ji))
            p_j = 0.5 * (float(pB_ij) + float(pA_ji))
            tot = p_i + p_j
            if tot > 0:
                p_i /= tot
                p_j /= tot
            win[i][j] = p_i
            win[j][i] = p_j
    scores = [float(sum(win[i]) / (n - 1)) for i in range(n)]
    return dict(scores=scores, win_matrix=win)



def rank_options(spec_id: str, qid: str, option_ids: list[str], scores: list[float]) -> dict:
    n = len(option_ids)
    keys = [tie_key(spec_id, qid, o) for o in option_ids]
    order = sorted(range(n), key=lambda i: (-scores[i], keys[i]))
    top1, top2 = order[0], (order[1] if n > 1 else order[0])
    gap = float(scores[top1] - scores[top2]) if n > 1 else None
    return dict(
        option_ids=option_ids,
        scores=[float(s) for s in scores],
        order=[option_ids[i] for i in order],
        top1=option_ids[top1],
        top2=option_ids[top2] if n > 1 else None,
        gap_top1_top2=gap,
        tie_keys=keys,
    )


def score_menu(ag, state: str, instructions: str, criteria: dict, chunk: int = 32) -> tuple[dict, dict]:
    """Pairwise both orders; returns (pair_probs keyed by option id pair, usage audit)."""
    ids = list(criteria)
    n = len(ids)
    pair_list = [(i, j) for i in range(n) for j in range(n) if i != j]
    pair_probs_idx = {}
    max_seq = 0
    n_trunc = 0
    for start in range(0, len(pair_list), chunk):
        batch = pair_list[start:start + chunk]
        qdict = {
            f"q{k}": {
                "type": "choice",
                "instructions": instructions,
                "criteria": {"A": criteria[ids[i]], "B": criteria[ids[j]]},
            }
            for k, (i, j) in enumerate(batch)
        }
        res = ag.system_one(state, qdict)
        usage = res.get("usage") or {}
        if usage.get("truncated") or usage.get("options"):
            n_trunc += 1
            raise RuntimeError(f"truncation/collapse in system_one: {usage}")
        max_seq = max(max_seq, int(usage.get("max_seq") or usage.get("seq_len") or 0))
        for k, (i, j) in enumerate(batch):
            p = res["answers"][f"q{k}"]["probabilities"]
            pair_probs_idx[(i, j)] = (float(p["A"]), float(p["B"]))
    agg = aggregate_pairwise_scores(pair_probs_idx, n=n)
    return agg, dict(n_pairs=len(pair_list), max_seq=max_seq, n_truncation=n_trunc)


def audit_tokens(ag, state: str, qdef: dict) -> dict:
    from laya.common import build_head, build_sequence
    tok, cfg = ag.tok, ag.cfg
    ML, HM = int(cfg["max_len"]), int(cfg["head_max_len"])
    q_int = ag._to_internal(qdef)
    h_ids, *_ = build_head(tok, q_int, HM)
    sids = tok(state.replace(tok.mask_token, " "), add_special_tokens=False)["input_ids"]
    seq_ids, *rest = build_sequence(tok, state, q_int, ML, HM, state_ids=sids,
                                    return_stats=True, return_truncation_stats=True)
    tr = rest[-1] if rest else {}
    return dict(
        max_len=ML,
        head_max_len=HM,
        state_tokens=len(sids),
        head_tokens=len(h_ids),
        seq_tokens=len(seq_ids),
        truncated=bool((tr or {}).get("truncated") or len(seq_ids) > ML),
        over_1024=len(sids) > 1024 or len(seq_ids) > 1024,
    )


def agrees_human(laya_q1: str, laya_q2, human: dict) -> bool:
    if laya_q1 not in human["q1"]:
        return False
    if human.get("q2") is None:
        return True
    return laya_q2 == human["q2"]


def agrees_rule(laya_q1: str, laya_q2, rule: dict) -> bool:
    if laya_q1 != rule["q1"]:
        return False
    if rule.get("q2") is None:
        return True
    return laya_q2 == rule["q2"]


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--menu", required=True)
    ap.add_argument("--states", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--chunk", type=int, default=32)
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args(argv)
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")

    menu = json.loads(Path(a.menu).read_text(encoding="utf-8"))
    states = json.loads(Path(a.states).read_text(encoding="utf-8"))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    import laya
    t_load = time.time()
    ag = laya.load("convaiinnovations/laya", subfolder="multilingual", device="cuda")
    load_s = time.time() - t_load
    print(f"loaded L0 in {load_s:.1f}s", flush=True)

    rows = []
    audits = []
    t0 = time.time()
    for it in menu["items"]:
        sid = it["spec_id"]
        refuse_spec(sid)
        state = states[sid]
        # token audit: state + a single representative pairwise Q1 head (first two options)
        opts = list(it["q1"]["criteria"])
        q_sample = dict(type="choice", instructions=it["q1"]["instructions"],
                        criteria={"A": it["q1"]["criteria"][opts[0]], "B": it["q1"]["criteria"][opts[1]]})
        tok = audit_tokens(ag, state, q_sample)
        tok["spec_id"] = sid
        audits.append(tok)
        if tok["over_1024"] or tok["truncated"]:
            raise RuntimeError(f"1024-token / truncation check failed for {sid}: {tok}")

        agg, usage = score_menu(ag, state, it["q1"]["instructions"], it["q1"]["criteria"], chunk=a.chunk)
        r1 = rank_options(sid, "Q1", list(it["q1"]["criteria"]), agg["scores"])
        laya_q1 = r1["top1"]
        laya_q2 = None
        r2 = None
        usage2 = None
        if laya_q1 in {"o3", "o4", "o6"}:
            if not it.get("q2"):
                raise RuntimeError(f"{sid}: Laya picked {laya_q1} but Q2 is absent")
            agg2, usage2 = score_menu(ag, state, it["q2"]["instructions"], it["q2"]["criteria"], chunk=a.chunk)
            r2 = rank_options(sid, "Q2", list(it["q2"]["criteria"]), agg2["scores"])
            laya_q2 = r2["top1"]
        row = dict(
            spec_id=sid,
            section4=bool(it.get("section4")),
            section4_label="4절 사양" if it.get("section4") else None,
            renormalised=bool(it.get("renormalised")),
            source=it.get("source"),
            dwell_s=it.get("dwell_s"),
            human=it["human"],
            rule=it["rule"],
            laya=dict(q1=laya_q1, q2=laya_q2),
            q1_rank=r1,
            q2_rank=r2,
            agrees_human=agrees_human(laya_q1, laya_q2, it["human"]),
            agrees_rule=agrees_rule(laya_q1, laya_q2, it["rule"]),
            token_audit=tok,
            usage_q1=usage,
            usage_q2=usage2,
        )
        rows.append(row)
        print(json.dumps({k: row[k] for k in ("spec_id", "laya", "human", "rule", "agrees_human", "agrees_rule",
                                               "section4_label")}, ensure_ascii=False), flush=True)
        (out / "b1_partial.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")

    # _ren change: compare Q1 (and Q2 if both asked) of X vs X_ren
    by = {r["spec_id"]: r for r in rows}

    def pair_key(sid: str) -> str | None:
        return sid[:-4] if sid.endswith("_ren") else None

    ren_changes = []
    for r in rows:
        if not r["renormalised"]:
            continue
        base_id = pair_key(r["spec_id"])
        if base_id not in by:
            continue
        b = by[base_id]
        # map _ren Q2 back to original names via the menu ports order (same slot)
        changed_q1 = r["laya"]["q1"] != b["laya"]["q1"]
        # Q2: compare underlying signal by mapping sigNN <-> original via human/rule maps in menu
        # We compare after mapping r's q2 through the inverse of io names recorded on both rows' menus.
        changed_q2 = False
        if r["laya"]["q2"] is not None or b["laya"]["q2"] is not None:
            # map: use menu items' ports lists — same index is the same signal
            # find menu items
            changed_q2 = _q2_changed(menu, b, r)
        ren_changes.append(dict(spec_id=base_id, changed_q1=changed_q1, changed_q2=changed_q2,
                                base=b["laya"], ren=r["laya"]))

    def rate(pred, subset):
        xs = [r for r in rows if subset(r)]
        if not xs:
            return None
        return dict(n=len(xs), n_agree=sum(1 for r in xs if r[pred]), rate=sum(1 for r in xs if r[pred]) / len(xs))

    def is_base(r):
        return (not r["renormalised"]) and r.get("dwell_s") is None

    summary = dict(
        protocol="laya_v17_B1",
        checkpoint="convaiinnovations/laya/multilingual",
        elapsed_s=round(time.time() - t0, 2),
        load_s=round(load_s, 2),
        n_items=len(rows),
        agreement_human_base8=rate("agrees_human", is_base),
        agreement_rule_base8=rate("agrees_rule", is_base),
        agreement_human_dwell=rate("agrees_human", lambda r: (not r["renormalised"]) and r.get("dwell_s") is not None),
        agreement_rule_dwell=rate("agrees_rule", lambda r: (not r["renormalised"]) and r.get("dwell_s") is not None),
        agreement_human_ren=rate("agrees_human", lambda r: r["renormalised"]),
        agreement_rule_ren=rate("agrees_rule", lambda r: r["renormalised"]),
        ren_changes=ren_changes,
        n_ren_q1_changed=sum(1 for x in ren_changes if x["changed_q1"]),
        n_ren_q2_changed=sum(1 for x in ren_changes if x["changed_q2"]),
        token_audits=audits,
        max_state_tokens=max(t["state_tokens"] for t in audits),
        max_seq_tokens=max(t["seq_tokens"] for t in audits),
        any_over_1024=any(t["over_1024"] or t["truncated"] for t in audits),
    )
    (out / "b1_scores.json").write_text(json.dumps(dict(summary=summary, rows=rows), indent=2, ensure_ascii=False),
                                        encoding="utf-8")
    _write_table(out / "b1_table.md", rows, ren_changes, summary)
    if (out / "b1_partial.json").exists():
        (out / "b1_partial.json").unlink()
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    print("DONE", out / "b1_scores.json", flush=True)


def _q2_changed(menu, base_row, ren_row) -> bool:
    if base_row["laya"]["q2"] is None and ren_row["laya"]["q2"] is None:
        return False
    if (base_row["laya"]["q2"] is None) != (ren_row["laya"]["q2"] is None):
        return True
    by_item = {it["spec_id"]: it for it in menu["items"]}
    b_ports = by_item[base_row["spec_id"]]["ports"]
    r_ports = by_item[ren_row["spec_id"]]["ports"]
    try:
        bi = b_ports.index(base_row["laya"]["q2"])
        ri = r_ports.index(ren_row["laya"]["q2"])
    except ValueError:
        return True
    return bi != ri


def _write_table(path: Path, rows: list, ren_changes: list, summary: dict) -> None:
    ch = {c["spec_id"]: c for c in ren_changes}
    lines = [
        "# Laya v17 B1 offline scoring",
        "",
        "Untrained base Laya (`convaiinnovations/laya/multilingual`). AT51 / AT54 rows are **4절 사양**.",
        "",
        "| spec | label | human | rule | Laya | top1–top2 gap | _ren Laya | _ren changes choice |",
        "|---|---|---|---|---|---:|---|---|",
    ]
    for r in rows:
        if r["renormalised"]:
            continue
        lab = r["section4_label"] or ""
        human = r["human"]["q1"] if r["human"]["q2"] is None else f"{r['human']['q1']}+{r['human']['q2']}"
        # pretty human list
        if isinstance(r["human"]["q1"], list):
            hq = "/".join(r["human"]["q1"])
            human = hq if r["human"]["q2"] is None else f"{hq}+{r['human']['q2']}"
        rule = r["rule"]["q1"] if r["rule"]["q2"] is None else f"{r['rule']['q1']}+{r['rule']['q2']}"
        laya = r["laya"]["q1"] if r["laya"]["q2"] is None else f"{r['laya']['q1']}+{r['laya']['q2']}"
        gap = r["q1_rank"]["gap_top1_top2"]
        gap_s = "" if gap is None else f"{gap:.4f}"
        c = ch.get(r["spec_id"])
        if c:
            ren = c["ren"]["q1"] if c["ren"]["q2"] is None else f"{c['ren']['q1']}+{c['ren']['q2']}"
            changed = "yes" if (c["changed_q1"] or c["changed_q2"]) else "no"
        else:
            ren, changed = "—", "—"
        lines.append(f"| {r['spec_id']} | {lab} | {human} | {rule} | {laya} | {gap_s} | {ren} | {changed} |")
    lines += [
        "",
        f"Agreement with human (8 base specs): {summary['agreement_human_base8']}",
        f"Agreement with rule selector (8 base specs): {summary['agreement_rule_base8']}",
        f"Max state tokens: {summary['max_state_tokens']}; max seq tokens: {summary['max_seq_tokens']}; "
        f"any over 1024: {summary['any_over_1024']}",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
