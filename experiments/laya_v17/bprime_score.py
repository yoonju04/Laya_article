"""B': rescore Q2 only, with discrete X removed from the candidate list.

Frozen B1 Q1 is not rescored. Q2 is asked iff that Q1 is o3, o4 or o6.
Model and pairwise method are the same as v17 B1 (untrained base Laya).

Usage on the PC (.venv-laya-gpu, HF_HUB_OFFLINE=1), after the B' protocol and menu are committed:
  python -u -m experiments.laya_v17.bprime_score --i-am-launching
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")

from experiments.laya_v17 import refuse_spec
from experiments.laya_v17.b1_score import (
    audit_tokens,
    rank_options,
    score_menu,
    _q2_changed,
)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--menu", default="results/laya_v17/Bprime/menu.json")
    ap.add_argument("--states", default="results/laya_v17/B/b0/states.json")
    ap.add_argument("--b1", default="results/laya_v17/B/b1/b1_scores.json")
    ap.add_argument("--out", default="results/laya_v17/Bprime")
    ap.add_argument("--chunk", type=int, default=32)
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args(argv)
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")

    menu = json.loads(Path(a.menu).read_text(encoding="utf-8"))
    if menu.get("protocol") != "laya_v17_Bprime":
        raise SystemExit(f"unexpected menu protocol: {menu.get('protocol')}")
    states = json.loads(Path(a.states).read_text(encoding="utf-8"))
    b1 = json.loads(Path(a.b1).read_text(encoding="utf-8"))
    b1_by = {r["spec_id"]: r for r in b1["rows"]}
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
        if sid not in b1_by:
            raise RuntimeError(f"{sid}: missing from committed B1 scores")
        frozen_q1 = b1_by[sid]["laya"]["q1"]
        state = states[sid]
        q2_asked = frozen_q1 in {"o3", "o4", "o6"}
        tok = None
        r2 = None
        usage2 = None
        laya_q2 = None
        if q2_asked:
            if not it.get("q2"):
                raise RuntimeError(f"{sid}: frozen Q1={frozen_q1} but B' menu has no Q2")
            x = it.get("q2_excluded_signal")
            if x and x in it["q2"]["criteria"]:
                raise RuntimeError(f"{sid}: excluded signal {x} is still a Q2 candidate")
            opts = list(it["q2"]["criteria"])
            if len(opts) < 2:
                raise RuntimeError(f"{sid}: Q2 needs at least two candidates, got {opts}")
            q_sample = dict(
                type="choice",
                instructions=it["q2"]["instructions"],
                criteria={"A": it["q2"]["criteria"][opts[0]], "B": it["q2"]["criteria"][opts[1]]},
            )
            tok = audit_tokens(ag, state, q_sample)
            tok["spec_id"] = sid
            audits.append(tok)
            if tok["over_1024"] or tok["truncated"]:
                raise RuntimeError(f"1024-token / truncation check failed for {sid}: {tok}")
            agg2, usage2 = score_menu(ag, state, it["q2"]["instructions"], it["q2"]["criteria"], chunk=a.chunk)
            r2 = rank_options(sid, "Q2", opts, agg2["scores"])
            laya_q2 = r2["top1"]
        agrees_human_q2 = None if not q2_asked else (laya_q2 == it["human"]["q2"])
        agrees_rule_q2 = None if not q2_asked else (laya_q2 == it["rule"]["q2"])
        row = dict(
            spec_id=sid,
            section4=bool(it.get("section4")),
            section4_label="4절 사양" if it.get("section4") else None,
            renormalised=bool(it.get("renormalised")),
            source=it.get("source"),
            dwell_s=it.get("dwell_s"),
            q2_excluded_signal=it.get("q2_excluded_signal"),
            q2_candidates=it.get("q2_candidates"),
            frozen_b1_q1=frozen_q1,
            q2_asked=q2_asked,
            human=it["human"],
            rule=it["rule"],
            laya=dict(q1=frozen_q1, q2=laya_q2),
            q2_rank=r2,
            agrees_human_q2=agrees_human_q2,
            agrees_rule_q2=agrees_rule_q2,
            token_audit=tok,
            usage_q2=usage2,
        )
        rows.append(row)
        print(
            json.dumps(
                {k: row[k] for k in (
                    "spec_id", "frozen_b1_q1", "q2_asked", "laya", "human", "rule",
                    "agrees_human_q2", "agrees_rule_q2", "section4_label",
                )},
                ensure_ascii=False,
            ),
            flush=True,
        )
        (out / "bprime_partial.json").write_text(
            json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    by = {r["spec_id"]: r for r in rows}

    def rate(field, subset):
        xs = [r for r in rows if subset(r) and r[field] is not None]
        if not xs:
            return None
        return dict(n=len(xs), n_agree=sum(1 for r in xs if r[field]), rate=sum(1 for r in xs if r[field]) / len(xs))

    asked = [r for r in rows if r["q2_asked"]]
    # Committed decision rule (protocol §2): base AT51 and AT54 only, not dwell, not _ren.
    at51 = by["AT51"]
    at54 = by["AT54"]
    if not at51["q2_asked"] or not at54["q2_asked"]:
        raise RuntimeError("AT51/AT54 Q2 was not asked; cannot apply the §2 rule")
    pick_51, pick_54 = at51["laya"]["q2"], at54["laya"]["q2"]
    both_speed = pick_51 == "speed" and pick_54 == "speed"
    if both_speed:
        decision = dict(
            rule="if Laya B' Q2 on base AT51 and AT54 is speed, LJ' = human J (01c80fe51acd, o3+speed); no online run",
            at51_q2=pick_51,
            at54_q2=pick_54,
            lj_prime="human J 01c80fe51acd (o3+speed)",
            online="none",
            next_step="none (LJ' equals human J; no GP-LJ' or GP-RJ)",
        )
    else:
        decision = dict(
            rule="if Laya B' Q2 on AT51 or AT54 is not speed, do not start an online run; ask 윤주 님 first",
            at51_q2=pick_51,
            at54_q2=pick_54,
            lj_prime=None,
            online="none (not authorised by this protocol)",
            next_step=(
                "ask 윤주 님 whether to run GP-LJ' vs GP-RJ on AT51 seeds 51–90 "
                "(budget 100, otherwise the v17 B2 GP settings)"
            ),
        )

    summary = dict(
        protocol="laya_v17_Bprime",
        checkpoint="convaiinnovations/laya/multilingual",
        elapsed_s=round(time.time() - t0, 2),
        load_s=round(load_s, 2),
        n_items=len(rows),
        n_q2_asked=len(asked),
        n_q2_not_asked=len(rows) - len(asked),
        agreement_human_q2_asked=rate("agrees_human_q2", lambda r: r["q2_asked"]),
        agreement_rule_q2_asked=rate("agrees_rule_q2", lambda r: r["q2_asked"]),
        agreement_human_q2_base=rate(
            "agrees_human_q2",
            lambda r: r["q2_asked"] and (not r["renormalised"]) and r.get("dwell_s") is None,
        ),
        decision=decision,
        token_audits=audits,
        max_state_tokens=max((t["state_tokens"] for t in audits), default=None),
        max_seq_tokens=max((t["seq_tokens"] for t in audits), default=None),
        any_over_1024=any(t["over_1024"] or t["truncated"] for t in audits) if audits else False,
    )
    payload = dict(summary=summary, rows=rows)
    (out / "bprime_scores.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    _write_table(out / "bprime_table.md", rows, summary)
    if (out / "bprime_partial.json").exists():
        (out / "bprime_partial.json").unlink()
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    print("DONE", out / "bprime_scores.json", flush=True)


def _write_table(path: Path, rows: list, summary: dict) -> None:
    lines = [
        "# Laya v17 B' — Q2 rescore with discrete X excluded",
        "",
        "Untrained base Laya (`convaiinnovations/laya/multilingual`). Q1 is the frozen v17 B1 choice (not rescored).",
        "Q2 is asked only when that Q1 is o3, o4 or o6. AT51 / AT54 rows are **4절 사양**.",
        "",
        "| spec | label | frozen B1 Q1 | Q2 asked | human Q2 | rule Q2 | Laya Q2 | Q2 gap | agrees human Q2 |",
        "|---|---|---|---|---|---|---|---:|---|",
    ]
    for r in rows:
        lab = r["section4_label"] or ""
        asked = "yes" if r["q2_asked"] else "no"
        hq = r["human"]["q2"] if r["human"]["q2"] is not None else "—"
        rq = r["rule"]["q2"] if r["rule"]["q2"] is not None else "—"
        lq = r["laya"]["q2"] if r["laya"]["q2"] is not None else "—"
        gap = r["q2_rank"]["gap_top1_top2"] if r["q2_rank"] else None
        gap_s = "—" if gap is None else json.dumps(gap)
        ag = "—" if r["agrees_human_q2"] is None else ("yes" if r["agrees_human_q2"] else "no")
        lines.append(
            f"| {r['spec_id']} | {lab} | {r['frozen_b1_q1']} | {asked} | {hq} | {rq} | {lq} | {gap_s} | {ag} |"
        )
    ah = summary["agreement_human_q2_asked"]
    lines += [
        "",
        f"Q2 asked on {summary['n_q2_asked']} of {summary['n_items']} items.",
        (
            f"Agreement with human Q2 (items where Q2 is asked): "
            f"{ah['n_agree']}/{ah['n']} = {ah['rate']}" if ah else "Agreement with human Q2: n/a"
        ),
        "",
        "## Decision rule (protocol §2; no online run in B')",
        "",
        json.dumps(summary["decision"], ensure_ascii=False, indent=2),
        "",
        f"Max state tokens: {summary['max_state_tokens']}; max seq tokens: {summary['max_seq_tokens']}; "
        f"any over 1024: {summary['any_over_1024']}",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
