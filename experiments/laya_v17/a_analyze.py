"""v17 part A analysis: per-arm success/mean TTFF, primary sign tests (Holm m=2), auxiliaries.

  python -m experiments.laya_v17.a_analyze --in results/laya_v17/A --out results/laya_v17/A/analysis
"""
from __future__ import annotations

import argparse
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from scipy.stats import binomtest


def entropy_bits(ids: list[int]) -> float | None:
    if not ids:
        return None
    n = len(ids)
    c = Counter(ids)
    return float(-sum((v / n) * math.log2(v / n) for v in c.values()))


def same_as_prev(ids: list[int]) -> float | None:
    if len(ids) < 2:
        return None
    return float(sum(ids[i] == ids[i - 1] for i in range(1, len(ids))) / (len(ids) - 1))


def holm(ps: list[float]) -> list[float]:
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
    rows = []
    p = folder / "campaigns.jsonl"
    seen = set()
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        key = (r["property"], r["arm"], r["seed"])
        seen.discard(key)  # last write wins if rerun
        rows.append(r)
        seen.add(key)
    # keep last per key
    last = {}
    for r in rows:
        last[(r["property"], r["arm"], r["seed"])] = r
    return list(last.values())


def edit_ids(jsonl: Path) -> list[int]:
    ids = []
    if not jsonl.exists():
        return ids
    for line in jsonl.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        src = r.get("cand_source")
        if src in {"init", "fresh_sobol", "fallback_sobol"}:
            continue
        ed = r.get("edit") or {}
        if "cand" in ed:
            ids.append(int(ed["cand"]))
    return ids


def aux_from_jsonl(jsonl: Path) -> dict:
    n_fresh = n_exh = 0
    if jsonl.exists():
        for line in jsonl.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("cand_source") == "fresh_sobol":
                n_fresh += 1
            if r.get("exhaust_reason"):
                n_exh += 1
    ids = edit_ids(jsonl)
    return dict(n_fresh=n_fresh, n_exhausted_events=n_exh, edit_ids=ids,
                entropy=entropy_bits(ids), same_prev=same_as_prev(ids))


def summarise_arm(rows: list[dict], folder: Path) -> dict:
    suc = sum(1 for r in rows if r["outcome"] == "falsified")
    tt = [r["ttff_censored101"] for r in rows]
    auxs = [aux_from_jsonl(folder / f"{r['property']}_{r['arm']}_s{r['seed']}.jsonl") for r in rows]
    ids_all = [i for a in auxs for i in a["edit_ids"]]
    return dict(
        n=len(rows),
        successes=suc,
        mean_ttff=sum(tt) / len(tt) if tt else None,
        n_fresh=sum(a["n_fresh"] for a in auxs),
        n_exhausted_events=sum(a["n_exhausted_events"] for a in auxs),
        entropy_pooled=entropy_bits(ids_all),
        entropy_campaign_mean=(
            sum(a["entropy"] for a in auxs if a["entropy"] is not None)
            / max(1, sum(a["entropy"] is not None for a in auxs))
        ),
        same_prev_pooled=same_as_prev(ids_all),
        same_prev_campaign_mean=(
            sum(a["same_prev"] for a in auxs if a["same_prev"] is not None)
            / max(1, sum(a["same_prev"] is not None for a in auxs))
        ),
        n_edit_steps=len(ids_all),
    )


def pair_map(rows, arm, seeds) -> dict:
    m = {}
    for r in rows:
        if r["arm"] == arm and r["seed"] in seeds:
            m[(r["property"], r["seed"])] = r["ttff_censored101"]
    return m


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="indir", default="results/laya_v17/A")
    ap.add_argument("--out", default="results/laya_v17/A/analysis")
    a = ap.parse_args(argv)
    folder = Path(a.indir)
    rows = load_campaigns(folder)
    expected = {
        "U": ("AT6b", "AT6c", range(21, 41), 40),
        "U-D": ("AT6b", "AT6c", range(21, 41), 40),
        "R3-D": ("AT6b", "AT6c", range(21, 41), 40),
        "R3": ("AT6b", "AT6c", range(21, 31), 20),
    }
    complete = True
    by_arm = defaultdict(list)
    for r in rows:
        by_arm[r["arm"]].append(r)
    missing = []
    for arm, (s1, s2, seeds, nexp) in expected.items():
        have = {(r["property"], r["seed"]) for r in by_arm.get(arm, [])}
        want = {(s, seed) for s in (s1, s2) for seed in seeds}
        miss = sorted(want - have)
        if miss:
            complete = False
            missing.append(dict(arm=arm, missing=miss[:20], n_missing=len(miss)))

    arms_summ = {arm: summarise_arm(by_arm[arm], folder) for arm in expected if arm in by_arm}

    seeds_40 = set(range(21, 41))
    seeds_30 = set(range(21, 31))
    primaries = {}
    if complete:
        r3d = pair_map(rows, "R3-D", seeds_40)
        ud = pair_map(rows, "U-D", seeds_40)
        u = pair_map(rows, "U", seeds_40)
        keys = sorted(r3d)
        t1 = sign_test([r3d[k] for k in keys], [ud[k] for k in keys])
        t2 = sign_test([r3d[k] for k in keys], [u[k] for k in keys])
        hp = holm([t1["p"], t2["p"]])
        t1["p_holm"] = hp[0]
        t2["p_holm"] = hp[1]
        t1["pass"] = hp[0] < 0.05
        t2["pass"] = hp[1] < 0.05
        primaries = {
            "primary_1_R3-D_vs_U-D": dict(t1, keys=len(keys), note="W = R3-D faster (smaller TTFF)"),
            "primary_2_R3-D_vs_U": dict(t2, keys=len(keys), note="W = R3-D faster (smaller TTFF)"),
        }
        # auxiliaries descriptive sign tests (no holm verdict)
        r3 = pair_map(rows, "R3", seeds_30)
        r3d30 = pair_map(rows, "R3-D", seeds_30)
        k30 = sorted(r3.keys() & r3d30.keys())
        aux_r = sign_test([r3d30[k] for k in k30], [r3[k] for k in k30])
        ud40 = pair_map(rows, "U-D", seeds_40)
        u40 = pair_map(rows, "U", seeds_40)
        k40 = sorted(ud40.keys() & u40.keys())
        aux_u = sign_test([ud40[k] for k in k40], [u40[k] for k in k40])
        primaries["aux_R3-D_vs_R3_s21_30"] = dict(aux_r, keys=len(k30), note="W = R3-D faster; descriptive")
        primaries["aux_UD_vs_U_s21_40"] = dict(aux_u, keys=len(k40), note="W = U-D faster; descriptive")

    out = dict(protocol="laya_v17_A3", complete=complete, missing=missing,
               arms=arms_summ, primaries=primaries, n_campaign_rows=len(rows),
               section4_note="AT51/AT54 are not part of A")
    outp = Path(a.out)
    outp.mkdir(parents=True, exist_ok=True)
    (outp / "a_summary.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    lines = ["# Laya v17 part A results", "", "AT6b / AT6c only. Counterexample = official ρ < 0; TTFF = 101 if none in 100.", ""]
    lines += ["## Per-arm successes and mean TTFF", "",
              "| arm | n | successes | mean TTFF | fresh-start sims | exhausted-parent events | entropy (pooled, bits) | same-as-prev edit |",
              "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for arm in ("U", "U-D", "R3-D", "R3"):
        if arm not in arms_summ:
            continue
        s = arms_summ[arm]
        lines.append(
            f"| {arm} | {s['n']} | {s['successes']} | {s['mean_ttff']:.2f} | {s['n_fresh']} | {s['n_exhausted_events']} | "
            f"{s['entropy_pooled'] if s['entropy_pooled'] is not None else '—'} | "
            f"{s['same_prev_pooled'] if s['same_prev_pooled'] is not None else '—'} |"
        )
    if primaries:
        def fmt(d, title):
            return (f"- **{title}**: W/L/T = {d['W']}/{d['L']}/{d['T']} (n_tested={d['n_tested']}), "
                    f"p = {d['p']:.6g}" + (f", Holm p = {d['p_holm']:.6g}, pass = {d['pass']}" if "p_holm" in d else "")
                    + f". {d.get('note','')}")
        lines += ["", "## Primaries (Holm over 2, paired two-sided sign test on TTFF; both-101 ties excluded)", ""]
        lines.append(fmt(primaries["primary_1_R3-D_vs_U-D"], "Primary 1  R3-D vs U-D"))
        lines.append(fmt(primaries["primary_2_R3-D_vs_U"], "Primary 2  R3-D vs U"))
        lines += ["", "## Auxiliary (descriptive)", ""]
        lines.append(fmt(primaries["aux_R3-D_vs_R3_s21_30"], "R3-D vs R3 (seeds 21–30)"))
        lines.append(fmt(primaries["aux_UD_vs_U_s21_40"], "U-D vs U (seeds 21–40)"))
    else:
        lines += ["", "Analysis is incomplete; missing campaigns:", json.dumps(missing, indent=2)]
    (outp / "a_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(dict(complete=complete, missing=missing, arms={k: {kk: vv for kk, vv in s.items() if kk != 'n_edit_steps'} for k,s in arms_summ.items()}, primaries=primaries), indent=2))


if __name__ == "__main__":
    main()
