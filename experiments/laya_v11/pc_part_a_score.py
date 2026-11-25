"""Score all 299 v9 OR-BEST parent steps on PC GPU using base L0 Laya (no MATLAB).

Verifies 0 truncation / 0 option collapse / 0 cap48 across all pairwise tasks BEFORE scoring,
runs order-symmetrized pairwise choice via ag.system_one, checkpoints every 30 steps,
and outputs per-step candidate scores and rankings.

Usage (PC .venv-laya-gpu, HF_HUB_OFFLINE=1):
  python -u pc_part_a_score.py <part_a_parents.json> <part_a_scores.json> [--chunk 64]
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

os.environ.setdefault("HF_HUB_OFFLINE", "1")
import laya
from laya.common import build_head, build_sequence


def tie_keys(step_id: str, n: int) -> list[float]:
    h = hashlib.sha256(f"v11_partA_tie|{step_id}".encode("utf-8")).digest()
    seed = int.from_bytes(h[:8], "little")
    rng = np.random.default_rng(seed)
    return [float(x) for x in rng.random(n)]


def rank_step(step: dict, pair_probs: dict[tuple[int, int], tuple[float, float]]) -> dict:
    cands = step["valid_cands"]
    n = len(cands)
    win = np.zeros((n, n), dtype=float)
    for i in range(n):
        for j in range(i + 1, n):
            pA_ij, pB_ij = pair_probs[(i, j)]
            pA_ji, pB_ji = pair_probs[(j, i)]
            p_ij = 0.5 * (float(pA_ij) + float(pB_ji))
            p_ji = 0.5 * (float(pB_ij) + float(pA_ji))
            tot = p_ij + p_ji
            if tot > 0:
                p_ij /= tot
                p_ji /= tot
            win[i, j] = p_ij
            win[j, i] = p_ji
    scores = [float(np.sum(win[i]) / (n - 1)) for i in range(n)]
    tk = tie_keys(step["step_id"], n)
    order_local = sorted(range(n), key=lambda i: (-scores[i], tk[i]))
    order_cand_ids = [cands[i]["cand"] for i in order_local]
    return dict(
        step_id=step["step_id"],
        spec=step["spec"],
        seed=step["seed"],
        eval_idx=step["eval_idx"],
        n_valid=n,
        cand_ids=[c["cand"] for c in cands],
        scores=scores,
        order_local=order_local,
        order_cand_ids=order_cand_ids,
        top1_cand_id=order_cand_ids[0],
        top3_cand_ids=order_cand_ids[:3],
    )


def main() -> None:
    parents_path = Path(sys.argv[1])
    out_path = Path(sys.argv[2])
    chunk_size = 64
    if "--chunk" in sys.argv:
        chunk_size = int(sys.argv[sys.argv.index("--chunk") + 1])

    data = json.loads(parents_path.read_text(encoding="utf-8"))
    states = data["states"]
    ins = data["instruction"]
    steps = data["steps"]

    ckpt_path = out_path.with_suffix(".ckpt.json")
    done_results = {}
    if ckpt_path.exists():
        ck = json.loads(ckpt_path.read_text(encoding="utf-8"))
        done_results = {r["step_id"]: r for r in ck.get("steps", [])}
        print(f"Resumed {len(done_results)}/{len(steps)} steps from checkpoint", flush=True)

    ag = laya.load("convaiinnovations/laya", subfolder="multilingual", device="cuda")
    tok, cfg = ag.tok, ag.cfg
    ML, HM = int(cfg["max_len"]), int(cfg["head_max_len"])

    # Step 1: Full tokenization & truncation audit across ALL 299 steps & ALL pairs
    t0 = time.time()
    max_state_tok = 0
    max_head_tok = 0
    max_seq_tok = 0
    n_truncated = 0
    n_option_collapsed = 0
    n_option_capped_48 = 0
    total_pairs = 0

    for st_obj in steps:
        st_text = states[st_obj["spec"]] + st_obj["parent_line"]
        sids = tok(st_text.replace(tok.mask_token, " "), add_special_tokens=False)["input_ids"]
        max_state_tok = max(max_state_tok, len(sids))
        cands = st_obj["valid_cands"]
        for c in cands:
            for lbl in (" A: ", " B: "):
                if len(tok(lbl + c["text"], add_special_tokens=False)["input_ids"]) >= 48:
                    n_option_capped_48 += 1
        n = len(cands)
        for i in range(n):
            for j in range(n):
                if i == j:
                    continue
                total_pairs += 1
                qdef = {
                    "type": "choice",
                    "instructions": ins,
                    "criteria": {"A": cands[i]["text"], "B": cands[j]["text"]},
                }
                q_int = ag._to_internal(qdef)
                h_ids, _, _ = build_head(tok, q_int, HM)
                seq_ids, _, opt_stats, tr_stats = build_sequence(
                    tok, st_text, q_int, ML, HM, state_ids=sids,
                    return_stats=True, return_truncation_stats=True,
                )
                max_head_tok = max(max_head_tok, len(h_ids))
                max_seq_tok = max(max_seq_tok, len(seq_ids))
                if tr_stats["truncated"] or tr_stats["state_tokens_dropped"] > 0:
                    n_truncated += 1
                if opt_stats["options_distinct"] < opt_stats["options"] or opt_stats["tokens_per_option"] is not None:
                    n_option_collapsed += 1

    print(
        f"TOKEN_CHECK steps={len(steps)} pairs={total_pairs} max_state={max_state_tok} "
        f"max_head={max_head_tok}/{HM} max_seq={max_seq_tok}/{ML} "
        f"trunc={n_truncated} opt_collapse={n_option_collapsed} cap48={n_option_capped_48} "
        f"({time.time()-t0:.1f}s)",
        flush=True,
    )
    if n_truncated > 0 or n_option_collapsed > 0 or n_option_capped_48 > 0:
        raise RuntimeError("Tokenization audit failed!")

    # Step 2: Score each step
    t1 = time.time()
    ordered_out = []
    for idx_s, st_obj in enumerate(steps, 1):
        sid = st_obj["step_id"]
        if sid in done_results:
            ordered_out.append(done_results[sid])
            continue
        st_text = states[st_obj["spec"]] + st_obj["parent_line"]
        cands = st_obj["valid_cands"]
        n = len(cands)
        pair_list = [(i, j) for i in range(n) for j in range(n) if i != j]
        pair_probs = {}
        for start in range(0, len(pair_list), chunk_size):
            batch = pair_list[start : start + chunk_size]
            qdict = {
                f"q{k}": {
                    "type": "choice",
                    "instructions": ins,
                    "criteria": {"A": cands[i]["text"], "B": cands[j]["text"]},
                }
                for k, (i, j) in enumerate(batch)
            }
            res = ag.system_one(st_text, qdict)
            if res["usage"]["truncated"] or res["usage"].get("options"):
                raise RuntimeError(f"Runtime truncation in {sid}: {res['usage']}")
            for k, (i, j) in enumerate(batch):
                p = res["answers"][f"q{k}"]["probabilities"]
                pair_probs[(i, j)] = (float(p["A"]), float(p["B"]))
        step_res = rank_step(st_obj, pair_probs)
        done_results[sid] = step_res
        ordered_out.append(step_res)

        if idx_s % 10 == 0 or idx_s == len(steps):
            elapsed = time.time() - t1
            print(f"SCORED {idx_s}/{len(steps)} steps ({elapsed:.1f}s)", flush=True)
        if idx_s % 30 == 0:
            ckpt_path.write_text(json.dumps(dict(steps=list(done_results.values()))), encoding="utf-8")

    out_data = dict(
        protocol="laya_v11_part_a",
        checkpoint="convaiinnovations/laya/multilingual",
        tokenization_verified=dict(
            n_steps=len(steps),
            total_pairs=total_pairs,
            max_state_tokens=max_state_tok,
            max_head_tokens=max_head_tok,
            max_seq_tokens=max_seq_tok,
            n_truncated=n_truncated,
            n_option_collapsed=n_option_collapsed,
            n_option_capped_48=n_option_capped_48,
        ),
        elapsed_s=round(time.time() - t1, 2),
        steps=ordered_out,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out_data, indent=1), encoding="utf-8")
    if ckpt_path.exists():
        ckpt_path.unlink()
    print(f"DONE wrote {out_path} in {time.time()-t1:.1f}s", flush=True)


if __name__ == "__main__":
    main()
