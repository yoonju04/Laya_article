"""LLM cost ledger: gpt-5-mini hint generation (usage.jsonl) + B3 LLM-Falsifier (token counts in *.evals.jsonl).
Price assumption gpt-5-mini: $0.25 / 1M input, $2.00 / 1M output (reasoning billed as output; included in output_tokens)."""
import glob, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
PI, PO = 0.25e-6, 2.0e-6
u = [json.loads(l) for l in open(ROOT / "results/hint_functions/usage.jsonl")]
hint = sum(x["cost_usd_est"] for x in u)
rows = []
for f in sorted(glob.glob(str(ROOT / "results/raw/v2_b3/*.evals.jsonl"))):
    ev = [json.loads(l) for l in open(f)]
    ti = sum(e.get("input_tokens", 0) for e in ev); to = sum(e.get("output_tokens", 0) for e in ev)
    rows.append((Path(f).name.replace(".evals.jsonl", ""), len(ev), Path(f.replace(".evals.jsonl", ".done")).exists(), ti, to, ti * PI + to * PO))
b3 = sum(r[-1] for r in rows)
with open(ROOT / "results/cost_ledger_v2.csv", "w") as fh:
    fh.write("item,n_evals_or_calls,done,input_tokens,output_tokens,cost_usd_est\n")
    fh.write(f"hint_generation_gpt5mini,{len(u)},True,{sum(x['input_tokens'] for x in u)},{sum(x['output_tokens'] for x in u)},{hint:.4f}\n")
    for r in rows:
        fh.write(",".join(map(str, r[:-1])) + f",{r[-1]:.4f}\n")
    fh.write(f"TOTAL,,,,,{hint + b3:.4f}\n")
print(f"hint ${hint:.3f}  B3 ${b3:.3f} ({len(rows)} campaigns, {sum(r[2] for r in rows)} done)  total ${hint + b3:.3f} of $60 cap")
