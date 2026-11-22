"""Generate N candidates, score each with at_similarity (threshold fixed there), check stability, log everything.
  python -m experiments.laya_ft.build_corpus N OUTDIR [--seed0 0] [--save-accepted]
Writes OUTDIR/scores.jsonl (every candidate), OUTDIR/summary.json, and OUTDIR/accepted/<name>.mdl if requested."""
from __future__ import annotations

import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

import numpy as np

from . import at_similarity as AS
from .generator import generate, test_inputs
from ..sf.code_context import code_context


def evaluate(seed: int, ref):
    G = generate(seed)
    g = G.graph
    mdl = g.to_mdl()
    with tempfile.NamedTemporaryFile("w", suffix=".mdl", delete=False) as f:
        f.write(mdl); p = Path(f.name)
    text = code_context(p); p.unlink()
    sc = AS.score_text(text, ref)
    Y = g.simulate(test_inputs(g, 6, np.random.default_rng(seed)))
    finite = bool(np.isfinite(Y).all())
    big = bool(finite and np.abs(Y).max() > 1e7)
    spd_rng = float(np.ptp(Y[:, 0], axis=1).max()) if finite else float("nan")
    reason = "ok"
    if sc["exclude"]:
        reason = "similarity"
    elif not finite or big:
        reason = "unstable"
    elif spd_rng < 5.0:
        reason = "degenerate"
    row = {"seed": seed, "name": g.name, "accepted": reason == "ok", "reason": reason, **{k: sc[k] for k in
           ("type_cos", "wl_cos", "struct", "name", "n_nodes", "exclude")}, "name_score": sc["name"],
           "families": G.families, "slots": G.slots, "n_blocks": len(g.nodes), "speed_range_mph": spd_rng}
    row.pop("name", None)
    row["model"] = g.name
    return row, mdl


def main():
    n, out = int(sys.argv[1]), Path(sys.argv[2])
    seed0 = int(sys.argv[sys.argv.index("--seed0") + 1]) if "--seed0" in sys.argv else 0
    save = "--save-accepted" in sys.argv
    out.mkdir(parents=True, exist_ok=True)
    (out / "accepted").mkdir(exist_ok=True)
    ref = AS.reference()
    rows = []
    with open(out / "scores.jsonl", "w") as fh:
        for s in range(seed0, seed0 + n):
            row, mdl = evaluate(s, ref)
            rows.append(row); fh.write(json.dumps(row) + "\n")
            if save and row["accepted"]:
                (out / "accepted" / f"{row['model']}.mdl").write_text(mdl)
    st = np.array([r["struct"] for r in rows]); nm = np.array([r["name_score"] for r in rows])
    acc = [r for r in rows if r["accepted"]]
    q = lambda a: {k: round(float(np.quantile(a, v)), 4) for k, v in (("min", 0), ("p10", .1), ("median", .5), ("p90", .9), ("p99", .99), ("max", 1))}
    summ = {"n": len(rows), "accepted": len(acc), "acceptance_rate": len(acc) / len(rows),
            "reasons": dict(Counter(r["reason"] for r in rows)), "struct": q(st), "name": q(nm),
            "tau_struct": AS.TAU_STRUCT, "tau_name": AS.TAU_NAME,
            "family_coverage_accepted": dict(Counter(f for r in acc for f in r["families"])),
            "family_coverage_all": dict(Counter(f for r in rows for f in r["families"])),
            "struct_hist": np.histogram(st, bins=np.linspace(0, 1, 21))[0].tolist()}
    (out / "summary.json").write_text(json.dumps(summ, indent=1))
    print(json.dumps({k: summ[k] for k in ("n", "accepted", "acceptance_rate", "reasons", "struct", "name")}, indent=1))


if __name__ == "__main__":
    main()
