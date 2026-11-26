"""Compute GP (reference) baseline on v9 oracle steps using ONLY budget-log history (eval_idx < step.eval_idx)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

from experiments.laya_v5.router_arch import apply_edit
from experiments.laya_v13.metrics_v13 import score_step_ranking, summarize_router
from experiments.sf import methods_v2 as M2


def _tie_keys(step_id: str, n: int) -> list[float]:
    h = hashlib.sha256(f"v13_gp_ref_tie|{step_id}".encode("utf-8")).digest()
    rng = np.random.default_rng(int.from_bytes(h[:8], "little"))
    return [float(x) for x in rng.random(n)]


def run_gp_ref(
    dataset_path: str | Path = "results/laya_v13/v9_oracle_dataset.json",
    v9_dir: str | Path = "results/laya_v9",
    out_path: str | Path = "results/laya_v13/gp_ref_scores.json",
) -> dict:
    ds = json.loads(Path(dataset_path).read_text(encoding="utf-8"))
    # Load ONLY main campaign budget logs (never .oracle.jsonl evaluations)
    budget_logs: dict[tuple[str, int], list[dict]] = {}
    for p in sorted(Path(v9_dir).rglob("AT6*_ORBEST_s*.jsonl")):
        if p.name.endswith(".oracle.jsonl"):
            continue
        rows = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
        if rows:
            sp = rows[0]["property"]
            sd = int(rows[0]["seed"])
            budget_logs[(sp, sd)] = rows

    per_step_all = []
    for st in ds["steps"]:
        sp, sd, eidx = st["spec"], int(st["seed"]), int(st["eval_idx"])
        hist = [
            r for r in budget_logs[(sp, sd)]
            if int(r["eval_idx"]) < eidx and r["status"] == "valid" and r["robustness"] is not None
        ]
        assert len(hist) >= 12, f"Expected >=12 history rows before {st['step_id']}, got {len(hist)}"
        X_tr = np.array([r["x"] for r in hist], dtype=float)
        y_tr = np.array([float(r["robustness"]) for r in hist], dtype=float)
        gp = M2._fit(M2._make_gp(X_tr.shape[1], sd, prior_mu=None), X_tr, y_tr)

        parent_u = np.array(st["parent_u"], dtype=float)
        delta = float(st["delta"])
        cands = st["valid_cands"]
        C_edit = np.vstack([apply_edit(sp, parent_u, dict(c, signal_index=(0 if c["signal"] == "throttle" else 1)), delta) for c in cands])
        mu = gp.predict(C_edit, return_std=False)
        tk = _tie_keys(st["step_id"], len(cands))
        order_local = sorted(range(len(cands)), key=lambda i: (float(mu[i]), tk[i]))
        order_cids = [int(cands[i]["cand"]) for i in order_local]
        scored = score_step_ranking(st, order_cids)
        scored["n_history_train"] = len(hist)
        per_step_all.append(scored)

    res = dict(
        protocol="laya_v13_gp_ref",
        summary_all_299=summarize_router(per_step_all, "GP (참고, all 299)", check_pass=False),
        summary_s6_10=summarize_router(
            [r for r in per_step_all if 6 <= int(r["seed"]) <= 10],
            "GP (참고, seed 6-10)",
            check_pass=False,
        ),
        per_step=per_step_all,
    )
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=2), encoding="utf-8")
    return res


if __name__ == "__main__":
    r = run_gp_ref()
    print("GP ref all 299:", json.dumps(r["summary_all_299"]["pooled"], indent=2))
    print("GP ref s6-10:", json.dumps(r["summary_s6_10"]["pooled"], indent=2))
