"""Score v9 parent steps on PC GPU with L0 (R1, R2) or fine-tuned R3 (no MATLAB).

Usage (PC .venv-laya-gpu, HF_HUB_OFFLINE=1):
  python -u pc_stage1_score.py <inputs.json> <out_scores.json> [--ckpt DIR] [--seed-min 1] [--seed-max 10] [--spec ALL|AT6b|AT6c] [--tag r1] [--chunk 64]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from pathlib import Path

import numpy as np

os.environ.setdefault("HF_HUB_OFFLINE", "1")
import laya
from laya.common import build_head, build_sequence


def tie_keys(tag: str, step_id: str, n: int) -> list[float]:
    h = hashlib.sha256(f"v13_tie|{tag}|{step_id}".encode("utf-8")).digest()
    rng = np.random.default_rng(int.from_bytes(h[:8], "little"))
    return [float(x) for x in rng.random(n)]


def rank_step(tag: str, step: dict, pair_probs: dict[tuple[int, int], tuple[float, float]]) -> dict:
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
    tk = tie_keys(tag, step["step_id"], n)
    order_local = sorted(range(n), key=lambda i: (-scores[i], tk[i]))
    order_cids = [int(cands[i]["cand"]) for i in order_local]
    return dict(
        step_id=step["step_id"],
        spec=step["spec"],
        seed=int(step["seed"]),
        eval_idx=int(step["eval_idx"]),
        n_valid=n,
        cand_ids=[int(c["cand"]) for c in cands],
        scores=scores,
        order_local=order_local,
        order_cand_ids=order_cids,
        top1_cand_id=order_cids[0],
        top3_cand_ids=order_cids[:3],
        pair_probs={f"{i},{j}": [float(v[0]), float(v[1])] for (i, j), v in pair_probs.items()},
    )


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs")
    ap.add_argument("out")
    ap.add_argument("--ckpt", default=None)
    ap.add_argument("--seed-min", type=int, default=1)
    ap.add_argument("--seed-max", type=int, default=10)
    ap.add_argument("--spec", default="ALL")
    ap.add_argument("--tag", default="r1")
    ap.add_argument("--chunk", type=int, default=64)
    a = ap.parse_args(argv)

    data = json.loads(Path(a.inputs).read_text(encoding="utf-8"))
    states = data["states"]
    ins = data["instruction"]
    steps = [
        s for s in data["steps"]
        if a.seed_min <= int(s["seed"]) <= a.seed_max and (a.spec == "ALL" or s["spec"] == a.spec)
    ]

    out_path = Path(a.out)
    ckpt_path = out_path.with_suffix(".ckpt.json")
    done_results = {}
    if ckpt_path.exists():
        ck = json.loads(ckpt_path.read_text(encoding="utf-8"))
        done_results = {r["step_id"]: r for r in ck.get("steps", [])}
        print(f"Resumed {len(done_results)}/{len(steps)} steps from checkpoint", flush=True)

    if a.ckpt:
        ag = laya.load(a.ckpt, device="cuda")
    else:
        ag = laya.load("convaiinnovations/laya", subfolder="multilingual", device="cuda")
    tok, cfg = ag.tok, ag.cfg
    ML, HM = int(cfg["max_len"]), int(cfg["head_max_len"])

    # Full 0-truncation audit across ALL selected steps & ordered pairs
    t0 = time.time()
    max_st = max_hd = max_sq = n_tr = n_oc = n_c48 = pairs = 0
    for st_obj in steps:
        st_text = states[st_obj["spec"]] + st_obj["parent_line"]
        sids = tok(st_text.replace(tok.mask_token, " "), add_special_tokens=False)["input_ids"]
        max_st = max(max_st, len(sids))
        cands = st_obj["valid_cands"]
        for c in cands:
            for lbl in (" A: ", " B: "):
                if len(tok(lbl + c["text"], add_special_tokens=False)["input_ids"]) >= 48:
                    n_c48 += 1
        n = len(cands)
        for i in range(n):
            for j in range(n):
                if i == j:
                    continue
                pairs += 1
                q_int = ag._to_internal({"type": "choice", "instructions": ins, "criteria": {"A": cands[i]["text"], "B": cands[j]["text"]}})
                h_ids, _, _ = build_head(tok, q_int, HM)
                seq_ids, _, opt_stats, tr_stats = build_sequence(
                    tok, st_text, q_int, ML, HM, state_ids=sids, return_stats=True, return_truncation_stats=True
                )
                max_hd = max(max_hd, len(h_ids))
                max_sq = max(max_sq, len(seq_ids))
                if tr_stats["truncated"] or tr_stats["state_tokens_dropped"] > 0:
                    n_tr += 1
                if opt_stats["options_distinct"] < opt_stats["options"] or opt_stats["tokens_per_option"] is not None:
                    n_oc += 1

    print(
        f"TOKEN_CHECK tag={a.tag} steps={len(steps)} pairs={pairs} max_st={max_st} max_hd={max_hd}/{HM} "
        f"max_sq={max_sq}/{ML} trunc={n_tr} oc={n_oc} cap48={n_c48} ({time.time()-t0:.1f}s)",
        flush=True,
    )
    if n_tr > 0 or n_oc > 0 or n_c48 > 0:
        raise RuntimeError("Tokenization audit failed!")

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
        qs, ij_list = [], []
        for i in range(n):
            for j in range(n):
                if i == j:
                    continue
                ij_list.append((i, j))
                qs.append({"type": "choice", "instructions": ins, "criteria": {"A": cands[i]["text"], "B": cands[j]["text"]}})

        pair_probs = {}
        for start in range(0, len(qs), a.chunk):
            batch_q = qs[start:start + a.chunk]
            batch_ij = ij_list[start:start + a.chunk]
            qdict = {f"q{k}": q for k, q in enumerate(batch_q)}
            res = ag.system_one(st_text, qdict)
            if res["usage"].get("truncated") or res["usage"].get("options"):
                raise RuntimeError(f"Runtime truncation in {sid}: {res['usage']}")
            for k, (i, j) in enumerate(batch_ij):
                p = res["answers"][f"q{k}"]["probabilities"]
                pair_probs[(i, j)] = (float(p["A"]), float(p["B"]))

        ranked = rank_step(a.tag, st_obj, pair_probs)
        done_results[sid] = ranked
        ordered_out.append(ranked)
        if idx_s % 25 == 0 or idx_s == len(steps):
            ckpt_path.parent.mkdir(parents=True, exist_ok=True)
            ckpt_path.write_text(json.dumps(dict(steps=ordered_out)), encoding="utf-8")
            print(f"[{a.tag}] {idx_s}/{len(steps)} elapsed={time.time()-t1:.1f}s", flush=True)

    summary = dict(
        protocol=f"laya_v13_{a.tag}",
        checkpoint=a.ckpt or "convaiinnovations/laya/multilingual",
        tokenization_verified=dict(
            steps=len(steps),
            pairs=pairs,
            max_state_tok=max_st,
            max_head_tok=max_hd,
            max_seq_tok=max_sq,
            n_truncated=n_tr,
            n_option_collapsed=n_oc,
            n_option_capped_48=n_c48,
        ),
        elapsed_s=round(time.time() - t1, 2),
        n_steps=len(ordered_out),
        steps=ordered_out,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(f"DONE {a.tag} -> {out_path} ({summary['elapsed_s']}s)", flush=True)


if __name__ == "__main__":
    main()
