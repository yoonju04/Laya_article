"""Python-vs-Simulink parity.
  prepare:  python -m experiments.laya_ft.parity prepare OUTDIR [--hand] [--n N --dir MODELS_DIR]
            writes OUTDIR/<m>.mdl, <m>_U.csv (t,u1..), <m>_Ypy.csv (t,y1..) from the Python simulator, and models.txt
  compare:  python -m experiments.laya_ft.parity compare OUTDIR   (reads <m>_Ysl.csv written by parity_sim.m)
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np


def prepare(outdir: Path, graphs: list, seed=0, ranges=((0, 100), (0, 325)), ncp=(7, 3)):
    from .graph import make_inputs
    outdir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    names = []
    for g in graphs:
        (outdir / f"{g.name}.mdl").write_text(g.to_mdl())
        U = make_inputs([rng.uniform(lo, hi, (1, n)) for (lo, hi), n in zip(ranges, ncp)][:len(g.inports)], g.stop)
        Y = g.simulate(U)[0]
        t = np.arange(U.shape[2]) * g.h
        np.savetxt(outdir / f"{g.name}_U.csv", np.column_stack([t, U[0].T]), delimiter=",", fmt="%.17g")
        np.savetxt(outdir / f"{g.name}_Ypy.csv", np.column_stack([t, Y.T]), delimiter=",", fmt="%.17g")
        names.append(g.name)
    (outdir / "models.txt").write_text("\n".join(names) + "\n")


def compare(outdir: Path):
    rows = []
    for m in (outdir / "models.txt").read_text().split():
        f = outdir / f"{m}_Ysl.csv"
        if not f.exists():
            rows.append((m, None, None, "NO_SIMULINK_OUTPUT")); continue
        a = np.loadtxt(outdir / f"{m}_Ypy.csv", delimiter=",")[:, 1:]
        b = np.loadtxt(f, delimiter=",")
        b = b[:, -a.shape[1]:] if b.shape[1] > a.shape[1] else b
        if a.shape != b.shape:
            rows.append((m, None, None, f"SHAPE {a.shape} vs {b.shape}")); continue
        d = np.abs(a - b)
        rel = d / np.maximum(np.abs(a), 1e-9 + 1e-6 * np.abs(a).max(axis=0))
        per = d.max(axis=0)
        rows.append((m, float(d.max()), float(rel.max()), "OK" if (d.max(axis=0) <= 1e-6 * np.maximum(1, np.abs(a).max(axis=0))).all() else "MISMATCH"))
        print(m, "per-output max abs:", per)
    print(f"{'model':28s} {'max_abs':>12s} {'max_rel':>12s} status")
    for r in rows:
        print(f"{r[0]:28s} {r[1] if r[1] is not None else float('nan'):12.3e} {r[2] if r[2] is not None else float('nan'):12.3e} {r[3]}")
    return rows


def stratified(rows: list[dict], n: int) -> list[dict]:
    """Pick n accepted candidates greedily maximising coverage of the rarest families (then slot variety)."""
    from collections import Counter
    pool = [r for r in rows if r["accepted"]]
    freq = Counter(f for r in pool for f in r["families"])
    seen, slotseen, chosen = Counter(), Counter(), []
    for _ in range(min(n, len(pool))):
        def gain(r):
            fam = sum(1.0 / (1 + seen[f]) / freq[f] ** 0.5 for f in r["families"])
            sl = sum(1.0 / (1 + slotseen[(k, v)]) for k, v in r["slots"].items() if k != "modifiers")
            return fam + 0.05 * sl
        best = max((r for r in pool if r not in chosen), key=gain)
        chosen.append(best)
        for f in best["families"]:
            seen[f] += 1
        for k, v in best["slots"].items():
            if k != "modifiers":
                slotseen[(k, v)] += 1
    return chosen


def prepare_generated(corpus: Path, outdir: Path, n: int = 50):
    import json
    from .generator import generate, INPUT_RANGES, N_CP
    rows = [json.loads(l) for l in (corpus / "scores.jsonl").read_text().splitlines()]
    ch = stratified(rows, n)
    graphs = [generate(r["seed"]).graph for r in ch]
    prepare(outdir, graphs, ranges=INPUT_RANGES, ncp=N_CP)
    (outdir / "selection.json").write_text(json.dumps([{k: r[k] for k in ("seed", "model", "families", "slots", "struct", "name_score")} for r in ch], indent=1))
    from collections import Counter
    return Counter(f for r in ch for f in r["families"])


if __name__ == "__main__":
    cmd, out = sys.argv[1], Path(sys.argv[2])
    if cmd == "prepare":
        from .hand_graphs import throttle_chain
        prepare(out, [throttle_chain("hand_chain")])
    elif cmd == "prepare-generated":   # parity prepare-generated OUTDIR CORPUS_DIR [N]
        c = prepare_generated(Path(sys.argv[3]), out, int(sys.argv[4]) if len(sys.argv) > 4 else 50)
        print(len(c), "families covered;", dict(c))
    elif cmd == "compare":
        compare(out)
