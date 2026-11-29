"""v16-A selection (pure, box): applies protocol §2 to results/laya_v16/A/select/{cx.jsonl, sobol_*.jsonl}."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from experiments.laya_v15 import a_common as C15

from . import a_common as C


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", type=Path, default=Path("results/laya_v16/A/select"))
    a = ap.parse_args(argv)
    cx = [r for r in C15.read_jsonl(a.dir / "cx.jsonl")]
    missing = [r for r in cx if r.get("missing")]
    cx = [r for r in cx if not r.get("missing")]
    assert all(r["rho_orig"] < 0 for r in cx), "an original counterexample does not falsify in our SUT"
    sob = {}
    for p in sorted(a.dir.glob("sobol_*of*.jsonl")):
        for r in C15.read_jsonl(p):
            sob[r["i"]] = r
    assert sorted(sob) == list(range(C.SOBOL_N)), f"Sobol set incomplete: {len(sob)}"
    sob = [sob[i] for i in range(C.SOBOL_N)]
    out = dict(protocol="research/laya_v16A_protocol.md", n_cx=len(cx), missing_cx=missing,
               max_formula_check_diff=max(r["max_check_diff"] for r in cx + sob), specs={})
    lines = ["# v16-A selection table (protocol §2)", ""]
    for b in C.BASES:
        res = C.select(b, cx, sob)
        out["specs"][b] = res
        ch = res["choice"]
        lines += [f"## {b}  N0 = {res['N0']} / {C.SOBOL_N}; eligible {res['n_eligible']} / {len(res['table'])}; {res['status']}",
                  (f"**chosen: W = {ch['W']:.0f} rpm, V = {ch['V']:.0f} mph; T_own = {ch['T_own']:.3f}, T_all = {ch['T_all']:.3f}, "
                   f"N = {ch['N']} (N/N0 = {ch['ratio']:.3f}), d = {ch['d']:.4f}**" if ch else "**no choice**"), "",
                  "| W | V | T_own | T_all | N | N/N0 | d | eligible |", "|---|---|---|---|---|---|---|---|"]
        for r in res["table"]:
            lines.append(f"| {r['W']:.0f} | {r['V']:.0f} | {r['T_own']:.3f} | {r['T_all']:.3f} | {r['N']} | "
                         f"{'' if r['ratio'] is None else format(r['ratio'], '.3f')} | {r['d']:.4f} | {'yes' if r['eligible'] else ''} |")
        lines.append("")
    (a.dir / "selection.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    (a.dir / "selection_table.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for b, res in out["specs"].items():
        print(b, res["status"], res["N0"], res["n_eligible"], {k: res["choice"][k] for k in ("W", "V", "T_own", "T_all", "N", "ratio", "d")} if res["choice"] else None)


if __name__ == "__main__":
    main()
