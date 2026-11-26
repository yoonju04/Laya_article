"""Run original base Laya (L0 multilingual checkpoint) offline on PC GPU for v10 pairwise tasks.

Usage (PC .venv-laya-gpu with HF_HUB_OFFLINE=1):
  python pc_l0_score.py <inputs.json> <out_preds.json> [--chunk 48]
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
import laya
from laya.common import build_head, build_sequence


def main() -> None:
    inputs_path = Path(sys.argv[1])
    out_path = Path(sys.argv[2])
    chunk_size = 48
    if "--chunk" in sys.argv:
        chunk_size = int(sys.argv[sys.argv.index("--chunk") + 1])

    payload = json.loads(inputs_path.read_text(encoding="utf-8"))
    states = payload["states"]
    tasks = payload["tasks"]

    ag = laya.load("convaiinnovations/laya", subfolder="multilingual", device="cuda")
    tok, cfg = ag.tok, ag.cfg
    ML, HM = int(cfg["max_len"]), int(cfg["head_max_len"])

    # Step 1: Explicit tokenization & truncation verification on every unique (spec, view, crit_a, crit_b)
    # Check option lengths and full sequence fit across ALL tasks before scoring.
    t0 = time.time()
    max_head_tok = 0
    max_seq_tok = 0
    max_state_tok = 0
    n_truncated = 0
    n_option_collapsed = 0
    n_option_capped_48 = 0

    state_ids_cache = {}
    for spec, st_text in states.items():
        sids = tok(st_text.replace(tok.mask_token, " "), add_special_tokens=False)["input_ids"]
        state_ids_cache[spec] = sids
        max_state_tok = max(max_state_tok, len(sids))

    # Verify every candidate text individually stays < 48 tokens (build_head per-option cap)
    seen_opts = set()
    for t in tasks:
        for crit in (t["crit_a"], t["crit_b"]):
            if crit in seen_opts:
                continue
            seen_opts.add(crit)
            for lbl in (" A: ", " B: "):
                otok = tok(lbl + crit, add_special_tokens=False)["input_ids"]
                if len(otok) >= 48:
                    n_option_capped_48 += 1

    # Verify build_head + build_sequence on all tasks
    for t in tasks:
        qdef = {
            "type": "choice",
            "instructions": t["instructions"],
            "criteria": {"A": t["crit_a"], "B": t["crit_b"]},
        }
        q_int = ag._to_internal(qdef)
        h_ids, _m, _hs = build_head(tok, q_int, HM)
        seq_ids, _m2, opt_stats, tr_stats = build_sequence(
            tok,
            states[t["spec"]],
            q_int,
            ML,
            HM,
            state_ids=state_ids_cache[t["spec"]],
            return_stats=True,
            return_truncation_stats=True,
        )
        max_head_tok = max(max_head_tok, len(h_ids))
        max_seq_tok = max(max_seq_tok, len(seq_ids))
        if tr_stats["truncated"] or tr_stats["state_tokens_dropped"] > 0:
            n_truncated += 1
        if (
            opt_stats["options_distinct"] < opt_stats["options"]
            or opt_stats["tokens_per_option"] is not None
        ):
            n_option_collapsed += 1

    print(
        f"TOKEN_CHECK tasks={len(tasks)} max_state={max_state_tok} max_head={max_head_tok}/{HM} "
        f"max_seq={max_seq_tok}/{ML} trunc={n_truncated} opt_collapse={n_option_collapsed} "
        f"opt_cap48={n_option_capped_48} ({time.time()-t0:.1f}s)",
        flush=True,
    )
    if n_truncated > 0 or n_option_collapsed > 0 or n_option_capped_48 > 0:
        raise RuntimeError(
            f"Tokenization check failed: trunc={n_truncated}, opt_collapse={n_option_collapsed}, cap48={n_option_capped_48}"
        )

    # Step 2: Score all tasks batched by spec via ag.system_one
    t1 = time.time()
    by_spec = {}
    for pos, t in enumerate(tasks):
        by_spec.setdefault(t["spec"], []).append((pos, t))

    preds = [None] * len(tasks)
    done = 0
    for spec, items in by_spec.items():
        st_text = states[spec]
        for start in range(0, len(items), chunk_size):
            batch = items[start : start + chunk_size]
            qdict = {}
            for local_idx, (_pos, t) in enumerate(batch):
                qid = f"q{local_idx}"
                qdict[qid] = {
                    "type": "choice",
                    "instructions": t["instructions"],
                    "criteria": {"A": t["crit_a"], "B": t["crit_b"]},
                }
            res = ag.system_one(st_text, qdict)
            if res["usage"]["truncated"] or res["usage"].get("options"):
                raise RuntimeError(f"Runtime truncation/collapse in system_one: {res['usage']}")
            for local_idx, (pos, t) in enumerate(batch):
                ans = res["answers"][f"q{local_idx}"]
                probs = ans["probabilities"]
                preds[pos] = dict(
                    menu_id=t["menu_id"],
                    spec=t["spec"],
                    view=t["view"],
                    idx_a=t["idx_a"],
                    idx_b=t["idx_b"],
                    cid_a=t["cid_a"],
                    cid_b=t["cid_b"],
                    pA=float(probs["A"]),
                    pB=float(probs["B"]),
                )
            done += len(batch)
            if done % 1200 == 0 or done == len(tasks):
                print(f"SCORED {done}/{len(tasks)} ({time.time()-t1:.1f}s)", flush=True)

    out_data = dict(
        protocol="laya_v10",
        checkpoint="convaiinnovations/laya/multilingual",
        n_tasks=len(tasks),
        n_truncated=n_truncated,
        n_option_collapsed=n_option_collapsed,
        n_option_capped_48=n_option_capped_48,
        max_state_tokens=max_state_tok,
        max_head_tokens=max_head_tok,
        max_seq_tokens=max_seq_tok,
        elapsed_s=round(time.time() - t1, 2),
        predictions=preds,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out_data, indent=1), encoding="utf-8")
    print(f"DONE wrote {out_path} in {time.time()-t1:.1f}s", flush=True)


if __name__ == "__main__":
    main()
