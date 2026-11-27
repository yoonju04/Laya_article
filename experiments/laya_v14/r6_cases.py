"""Pick R6 cases (seeds 6-10): one oracle match, one big miss; dump raw sentence inputs. Writes results/laya_v14/r6_cases.json."""
import json
from pathlib import Path
from experiments.laya_v13.metrics_v13 import score_step_ranking

ds = json.loads(Path("results/laya_v13/v9_oracle_dataset.json").read_text(encoding="utf-8"))
by = {s["step_id"]: s for s in ds["steps"]}
inp = json.loads(Path("results/laya_v14/r6_inputs_L5.json").read_text(encoding="utf-8"))
ib = {s["step_id"]: s for s in inp["steps"]}
sc = json.loads(Path("results/laya_v14/r6_scores_s6_10.json").read_text(encoding="utf-8"))
rows = [score_step_ranking(by[s["step_id"]], s["order_cand_ids"]) for s in sc["steps"]]
hits = sorted([r for r in rows if r["top1_is_true_best"]], key=lambda r: (-r["n_valid"], -r["parent_rho"]))
miss = sorted(rows, key=lambda r: -r["regret"])


def case(r):
    st, ii = by[r["step_id"]], ib[r["step_id"]]
    txt = {int(c["cand"]): c["text"] for c in ii["valid_cands"]}
    rho = {int(c["cand"]): c["robustness"] for c in st["valid_cands"]}
    best = min(rho, key=rho.get)
    return dict(step_id=r["step_id"], n_valid=r["n_valid"], parent_rho=r["parent_rho"], parent_line=ii["parent_line"],
                instruction=inp["instruction"], r6_pick=txt[r["top1_cand_id"]], r6_pick_rho=r["top1_rho"],
                r6_pick_true_rank=r["top1_true_rank"], oracle_best=txt[best], oracle_best_rho=rho[best], regret=r["regret"])


out = dict(n_hits_s6_10=len(hits), hit=case(hits[0]), big_miss=case(miss[0]))
Path("results/laya_v14/r6_cases.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
print(json.dumps(out, indent=1, ensure_ascii=False))
