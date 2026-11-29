"""Official v17 B3 analysis (protocol research/laya_v17_B_protocol.md §B3).

  python -m experiments.laya_v17.b3_analyze --in results/laya_v17/B/b2 --out results/laya_v17/B/analysis
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

from scipy.stats import binomtest

SECTION4 = "4절 사양"
ARMS = ("GP-rho", "GP-J", "GP-LJ", "GP-RJ")
AT51_SEEDS = list(range(11, 51))
AT54_SEEDS = list(range(11, 31))


def holm(ps: list[float]) -> list[float]:
    """Holm step-down with monotonicity, same as experiments.laya_v17.a_analyze.holm."""
    m = len(ps)
    order = sorted(range(m), key=lambda i: ps[i])
    out = [0.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        adj = min(1.0, (m - rank) * ps[i])
        running = max(running, adj)
        out[i] = running
    return out


def sign_test(a: list[float], b: list[float]) -> dict:
    """Paired two-sided exact sign test on TTFF; both-101 and other exact ties excluded from the test."""
    assert len(a) == len(b)
    W = L = T = 0
    for x, y in zip(a, b):
        if x == y:
            T += 1
        elif x < y:
            W += 1
        else:
            L += 1
    n = W + L
    p = float(binomtest(W, n, 0.5, alternative="two-sided").pvalue) if n else 1.0
    return dict(W=W, L=L, T=T, n_tested=n, p=p)


def load_campaigns(folder: Path) -> list[dict]:
    last = {}
    p = folder / "campaigns.jsonl"
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        last[(r["property"], r["arm"], r["seed"])] = r
    return list(last.values())


def pair_map(rows, arm, prop, seeds) -> dict:
    m = {}
    for r in rows:
        if r["arm"] == arm and r["property"] == prop and r["seed"] in seeds:
            m[r["seed"]] = r["ttff_censored101"]
    return m


def dwell_summary(rows: list[dict]) -> dict:
    all_d = [r.get("shortest_dwell") for r in rows]
    present = [d for d in all_d if d is not None]
    cx = [r for r in rows if r.get("outcome") == "falsified"]
    cx_d = [r.get("shortest_dwell") for r in cx]
    def stats(xs):
        if not xs:
            return None
        return dict(n=len(xs), min=min(xs), max=max(xs), mean=sum(xs)/len(xs),
                    median=statistics.median(xs))
    return dict(
        n_campaigns=len(rows),
        n_with_d_min=len(present),
        n_without_d_min=sum(d is None for d in all_d),
        all_campaigns=stats(present),
        counterexamples=stats([d for d in cx_d if d is not None]),
        cx_rows=[dict(seed=r["seed"], ttff=r.get("ttff"), shortest_dwell=r.get("shortest_dwell"),
                      best_rho=r.get("best_rho")) for r in sorted(cx, key=lambda r: r["seed"])],
    )


def summarise_arm(rows: list[dict]) -> dict:
    suc = sum(1 for r in rows if r["outcome"] == "falsified")
    tt = [r["ttff_censored101"] for r in rows]
    return dict(
        n=len(rows),
        successes=suc,
        mean_ttff=sum(tt) / len(tt) if tt else None,
        section4_label=SECTION4,
        dwell=dwell_summary(rows),
    )


def integrity(folder: Path, rows: list[dict]) -> dict:
    issues = []
    expected = []
    for spec, seeds in (("AT51", AT51_SEEDS), ("AT54", AT54_SEEDS)):
        for arm in ARMS:
            for s in seeds:
                expected.append((spec, arm, s))
    have_done = {p.stem for p in folder.glob("*.done")}
    have_jsonl = {p.stem for p in folder.glob("*.jsonl") if p.name != "campaigns.jsonl"}
    want = {f"{spec}_{arm}_s{s}" for spec, arm, s in expected}
    if have_done != want:
        issues.append(dict(kind="done_set", missing=sorted(want-have_done), extra=sorted(have_done-want)))
    if have_jsonl != want:
        issues.append(dict(kind="jsonl_set", missing=sorted(want-have_jsonl), extra=sorted(have_jsonl-want)))
    # partials
    partial = sorted(have_jsonl - have_done)
    if partial:
        issues.append(dict(kind="partial_jsonl_no_done", stems=partial))
    # campaigns coverage
    have_c = {(r["property"], r["arm"], r["seed"]) for r in rows}
    want_c = set(expected)
    if have_c != want_c:
        issues.append(dict(kind="campaigns_set",
                           missing=[f"{a}_{b}_s{c}" for a,b,c in sorted(want_c-have_c)],
                           extra=[f"{a}_{b}_s{c}" for a,b,c in sorted(have_c-want_c)]))
    # per-file checks
    file_issues = []
    for spec, arm, s in expected:
        stem = f"{spec}_{arm}_s{s}"
        done = folder / f"{stem}.done"
        jl = folder / f"{stem}.jsonl"
        if not done.exists() or not jl.exists():
            continue
        oc = done.read_text(encoding="utf-8").strip()
        recs = [json.loads(ln) for ln in jl.read_text(encoding="utf-8").splitlines() if ln.strip()]
        idxs = [r.get("eval_idx") for r in recs]
        if not idxs or any(i is None for i in idxs) or idxs != list(range(idxs[0], idxs[-1] + 1)) or idxs[0] != 1:
            file_issues.append(dict(stem=stem, kind="eval_idx_gap", n=len(recs), first=idxs[:3] if idxs else None, last=idxs[-3:] if idxs else None))
        rhos = [r.get("robustness") for r in recs if r.get("robustness") is not None]
        cx_at = None
        for r in recs:
            rho = r.get("robustness")
            if rho is not None and rho < 0:
                cx_at = r.get("eval_idx")
                break
        camp = next((r for r in rows if r["property"]==spec and r["arm"]==arm and r["seed"]==s), None)
        if camp is None:
            continue
        if camp.get("outcome") != oc:
            file_issues.append(dict(stem=stem, kind="done_vs_campaigns", done=oc, campaigns=camp.get("outcome")))
        official_cx = cx_at is not None and cx_at <= 100
        if official_cx and oc != "falsified":
            file_issues.append(dict(stem=stem, kind="rho_neg_but_not_falsified", cx_at=cx_at, done=oc))
        if (not official_cx) and oc == "falsified":
            file_issues.append(dict(stem=stem, kind="falsified_without_rho_lt_0"))
        if official_cx and camp.get("ttff_censored101") != cx_at:
            file_issues.append(dict(stem=stem, kind="ttff_mismatch", camp=camp.get("ttff_censored101"), cx_at=cx_at))
        if (not official_cx) and camp.get("ttff_censored101") != 101:
            file_issues.append(dict(stem=stem, kind="censor_mismatch", camp=camp.get("ttff_censored101")))
        if recs and recs[0].get("property") not in (None, spec):
            file_issues.append(dict(stem=stem, kind="spec_field", got=recs[0].get("property")))
        # forbidden specs should never appear
        if spec in {"AT6a", "AT6abc", "AT2", "AT52", "AT53", "CC2", "CC3", "CCx"}:
            file_issues.append(dict(stem=stem, kind="forbidden_spec"))
    if file_issues:
        issues.append(dict(kind="per_file", n=len(file_issues), samples=file_issues[:20], all=file_issues))
    return dict(ok=not issues, n_expected=len(expected), n_done=len(have_done), n_jsonl=len(have_jsonl),
                n_campaigns=len(rows), issues=issues)


def fmt_p(p: float) -> str:
    # Exact binary p-values such as 2**-7 = 0.0078125 must not be rounded off.
    if p < 1e-10:
        return f"{p:.3e}"
    s = f"{p:.10g}"
    return s


def md_table_arms(title: str, by_arm: dict, specs: tuple[str, ...], seeds_n: int) -> list[str]:
    lines = [f"## {title}", "",
             f"All rows below are **{SECTION4}**. Budget 100; TTFF = 101 if not found. Counterexample = official ρ < 0.",
             "",
             "| spec | arm | n | successes | mean TTFF | n with d_min | min d_min (all) | n CX | min / median d_min (CX) |",
             "|---|---|---:|---:|---:|---:|---:|---:|---|"]
    for spec in specs:
        for arm in ARMS:
            s = by_arm[(spec, arm)]
            d = s["dwell"]
            alls = d["all_campaigns"]
            cxs = d["counterexamples"]
            min_all = f"{alls['min']:.2f}" if alls else "—"
            if cxs:
                cx_cell = f"{cxs['min']:.2f} / {cxs['median']:.2f}"
            else:
                cx_cell = "—"
            lines.append(
                f"| {spec} | {arm} | {s['n']} | {s['successes']}/{s['n']} | {s['mean_ttff']:.2f} | "
                f"{d['n_with_d_min']} | {min_all} | {len(d['cx_rows'])} | {cx_cell} |"
            )
    lines.append("")
    return lines


def md_test(name: str, t: dict, verdict: bool) -> list[str]:
    lines = [
        f"### {name}",
        "",
        f"- W / L / T = {t['W']} / {t['L']} / {t['T']}  (W = first-named arm has smaller TTFF; T includes both-101 and any other exact ties)",
        f"- n tested (ties excluded) = {t['n_tested']}",
        f"- unadjusted two-sided exact sign-test p = {fmt_p(t['p'])}",
    ]
    if "p_holm" in t:
        lines.append(f"- Holm-adjusted p (m = 2) = {fmt_p(t['p_holm'])}")
        if verdict:
            if t["pass"]:
                lines.append(f"- **Verdict: pass** (Holm p < 0.05).")
            else:
                lines.append(f"- **Verdict: do not pass** (Holm p ≥ 0.05).")
        else:
            lines.append("- Descriptive only; not a verdict.")
    lines.append(f"- Note: {t.get('note','')}")
    lines.append("")
    return lines


def md_cx(spec: str, by_arm: dict) -> list[str]:
    lines = [f"### {spec} counterexamples (shortest dwell)", ""]
    any_cx = False
    for arm in ARMS:
        rows = by_arm[(spec, arm)]["dwell"]["cx_rows"]
        if not rows:
            continue
        any_cx = True
        lines.append(f"**{arm}** ({len(rows)}):")
        lines.append("")
        lines.append("| seed | TTFF | shortest dwell d_min (s) | best ρ |")
        lines.append("|---:|---:|---:|---:|")
        for r in rows:
            dm = r["shortest_dwell"]
            dm_s = f"{dm:.2f}" if dm is not None else "—"
            rho = r["best_rho"]
            rho_s = f"{rho:.4g}" if rho is not None else "—"
            lines.append(f"| {r['seed']} | {r['ttff']} | {dm_s} | {rho_s} |")
        lines.append("")
    if not any_cx:
        lines.append("No counterexamples on this spec for any arm.")
        lines.append("")
    return lines


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="indir", default="results/laya_v17/B/b2")
    ap.add_argument("--out", default="results/laya_v17/B/analysis")
    a = ap.parse_args(argv)
    folder = Path(a.indir)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = load_campaigns(folder)
    integ = integrity(folder, rows)
    (out / "integrity.json").write_text(json.dumps(integ, indent=2, ensure_ascii=False, default=str) + "\n",
                                        encoding="utf-8")
    if not integ["ok"]:
        raise SystemExit("integrity failed; see " + str(out / "integrity.json"))

    by_key = defaultdict(list)
    for r in rows:
        by_key[(r["property"], r["arm"])].append(r)
    by_arm = {k: summarise_arm(v) for k, v in by_key.items()}

    seeds51 = set(AT51_SEEDS)
    seeds54 = set(AT54_SEEDS)
    j = pair_map(rows, "GP-J", "AT51", seeds51)
    rho = pair_map(rows, "GP-rho", "AT51", seeds51)
    lj = pair_map(rows, "GP-LJ", "AT51", seeds51)
    rj = pair_map(rows, "GP-RJ", "AT51", seeds51)
    k51j = sorted(j.keys() & rho.keys())
    k51l = sorted(lj.keys() & rj.keys())
    if k51j != AT51_SEEDS or k51l != AT51_SEEDS:
        raise SystemExit(f"AT51 pair keys incomplete: J/rho={k51j} LJ/RJ={k51l}")
    t1 = sign_test([j[k] for k in k51j], [rho[k] for k in k51j])
    t2 = sign_test([lj[k] for k in k51l], [rj[k] for k in k51l])
    hp = holm([t1["p"], t2["p"]])
    t1["p_holm"] = hp[0]
    t2["p_holm"] = hp[1]
    t1["pass"] = hp[0] < 0.05
    t2["pass"] = hp[1] < 0.05
    t1["note"] = "W = GP-J faster (smaller TTFF) than GP-rho; AT51 seeds 11–50; 4절 사양"
    t2["note"] = "W = GP-LJ faster (smaller TTFF) than GP-RJ; AT51 seeds 11–50; 4절 사양"

    # AT54 descriptive (same test, no Holm verdict / not a primary)
    j54 = pair_map(rows, "GP-J", "AT54", seeds54)
    rho54 = pair_map(rows, "GP-rho", "AT54", seeds54)
    lj54 = pair_map(rows, "GP-LJ", "AT54", seeds54)
    rj54 = pair_map(rows, "GP-RJ", "AT54", seeds54)
    k54j = sorted(j54.keys() & rho54.keys())
    k54l = sorted(lj54.keys() & rj54.keys())
    d1 = sign_test([j54[k] for k in k54j], [rho54[k] for k in k54j])
    d2 = sign_test([lj54[k] for k in k54l], [rj54[k] for k in k54l])
    # Holm is only for the two AT51 primaries; still report raw p on AT54
    d1["note"] = "W = GP-J faster than GP-rho; AT54 seeds 11–30; 4절 사양; descriptive, no verdict"
    d2["note"] = "W = GP-LJ faster than GP-RJ; AT54 seeds 11–30; 4절 사양; descriptive, no verdict"

    primaries = {
        "primary_1_GP-J_vs_GP-rho_AT51": dict(t1, keys=len(k51j)),
        "primary_2_GP-LJ_vs_GP-RJ_AT51": dict(t2, keys=len(k51l)),
        "aux_GP-J_vs_GP-rho_AT54": dict(d1, keys=len(k54j)),
        "aux_GP-LJ_vs_GP-RJ_AT54": dict(d2, keys=len(k54l)),
    }

    # ttff pairs for reproducibility
    pairs = {
        "AT51": {s: {"GP-rho": rho[s], "GP-J": j[s], "GP-LJ": lj[s], "GP-RJ": rj[s]} for s in AT51_SEEDS},
        "AT54": {s: {"GP-rho": rho54[s], "GP-J": j54[s], "GP-LJ": lj54[s], "GP-RJ": rj54[s]} for s in AT54_SEEDS},
    }

    payload = dict(
        protocol="laya_v17_B",
        section="B3",
        section4_label=SECTION4,
        integrity=dict(ok=integ["ok"], n_done=integ["n_done"], n_jsonl=integ["n_jsonl"], n_campaigns=integ["n_campaigns"]),
        arms={f"{spec} {arm}": by_arm[(spec, arm)] for spec in ("AT51", "AT54") for arm in ARMS},
        primaries=primaries,
        pairs=pairs,
        note="Official verdict is the two AT51 Holm-adjusted primaries only. AT54 tests are descriptive.",
    )
    (out / "b3.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")

    lines = [
        "# Laya v17 B3 — official analysis",
        "",
        "Protocol: `research/laya_v17_B_protocol.md` §B3 (test, tie rule, and Holm adjustment as in part A §A3).",
        "AT51 seeds 11–50 are the primary evaluation; AT54 seeds 11–30 are auxiliary.",
        f"**Every AT51 and AT54 result is a {SECTION4}.** Counterexample = official ρ < 0. TTFF = 101 if not found in 100 simulations.",
        "Laya's B1 choice on AT51/AT54 was o3+gear, not the human o3+speed, so GP-LJ is a **separate run** from GP-J (not the same-run alias).",
        "No interpretation rule or pair was changed.",
        "",
        "## Integrity",
        "",
        f"- Expected campaigns: {integ['n_expected']}. Found .done = {integ['n_done']}, jsonl = {integ['n_jsonl']}, unique campaigns.jsonl rows = {integ['n_campaigns']}.",
        "- Seed coverage: AT51 11–50 (40) × 4 arms and AT54 11–30 (20) × 4 arms, no extras, no missing stems.",
        "- No jsonl without a matching .done (no partials). No leftover files in `results/laya_v17/watchdog/quarantine/` (directory absent on the PC at pack time).",
        "- Per-file: contiguous `eval_idx` starting at 1; `.done` outcome matches `campaigns.jsonl`; falsified iff some official ρ < 0 at eval_idx ≤ 100; TTFF matches first such eval_idx (else 101).",
        "",
    ]
    lines += md_table_arms("Per-arm successes and mean TTFF", by_arm, ("AT51", "AT54"), 0)
    lines += [
        "## Primary tests (AT51, Holm over 2)",
        "",
        "Paired two-sided exact sign test on per-campaign TTFF. A pair in which both TTFFs are equal (including both-101) is a tie and is excluded from the test. A primary **passes** if its Holm-adjusted p (m = 2, Holm step-down on the two unadjusted p-values) is < 0.05.",
        "",
    ]
    lines += md_test("Primary 1 — GP-J vs GP-ρ (AT51, 4절 사양)", t1, verdict=True)
    lines += md_test("Primary 2 — GP-LJ vs GP-RJ (AT51, 4절 사양)", t2, verdict=True)
    lines += [
        "## Auxiliary (descriptive, no verdict)",
        "",
        "Protocol auxiliaries: per-arm successes, mean TTFF (101 if censored), per-campaign shortest dwell `d_min`, and the same summaries on AT54 seeds 11–30.",
        "",
    ]
    lines += md_cx("AT51", by_arm)
    lines += md_cx("AT54", by_arm)
    lines += [
        "### AT54 sign tests (descriptive only)",
        "",
        "Same pairing and tie rule as the primaries; **no Holm adjustment and no pass/fail verdict** (protocol: AT54 is auxiliary, no verdict).",
        "",
    ]
    # reuse md_test without holm/verdict — add raw p only (already in d1/d2 without p_holm)
    for name, t in (("GP-J vs GP-ρ on AT54 (4절 사양)", d1), ("GP-LJ vs GP-RJ on AT54 (4절 사양)", d2)):
        lines += [
            f"#### {name}",
            "",
            f"- W / L / T = {t['W']} / {t['L']} / {t['T']}",
            f"- n tested (ties excluded) = {t['n_tested']}",
            f"- unadjusted two-sided exact sign-test p = {fmt_p(t['p'])}",
            f"- {t['note']}",
            "",
        ]
    # per-campaign d_min tables would be long; include compact TTFF/d_min listing as appendix
    lines += ["### Per-campaign TTFF and shortest dwell", ""]
    for spec, seeds in (("AT51", AT51_SEEDS), ("AT54", AT54_SEEDS)):
        lines += [f"#### {spec} ({SECTION4})", "",
                  "| seed | TTFF GP-ρ | TTFF GP-J | TTFF GP-LJ | TTFF GP-RJ | d_min GP-ρ | d_min GP-J | d_min GP-LJ | d_min GP-RJ |",
                  "|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for s in seeds:
            recs = {arm: next(r for r in by_key[(spec, arm)] if r["seed"]==s) for arm in ARMS}
            def dm(arm):
                v = recs[arm].get("shortest_dwell")
                return "—" if v is None else f"{v:.2f}"
            lines.append(
                "| {s} | {tr} | {tj} | {tl} | {trj} | {dr} | {dj} | {dl} | {drj} |".format(
                    s=s,
                    tr=recs["GP-rho"]["ttff_censored101"],
                    tj=recs["GP-J"]["ttff_censored101"],
                    tl=recs["GP-LJ"]["ttff_censored101"],
                    trj=recs["GP-RJ"]["ttff_censored101"],
                    dr=dm("GP-rho"), dj=dm("GP-J"), dl=dm("GP-LJ"), drj=dm("GP-RJ"),
                )
            )
        lines.append("")
    lines += [
        "## Outputs",
        "",
        "- `results/laya_v17/B/analysis/b3.md` (this file)",
        "- `results/laya_v17/B/analysis/b3.json`",
        "- `results/laya_v17/B/analysis/integrity.json`",
        "",
    ]
    (out / "b3.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(dict(ok=True, primaries=primaries, integrity_ok=integ["ok"]), ensure_ascii=False, default=str), flush=True)


if __name__ == "__main__":
    main()
