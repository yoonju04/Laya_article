"""Laya v21 step 2: one family-Laya checkpoint on all family questions, soft labels (PC GPU). NOT RUN YET.

python -u -m experiments.laya_v21.pc_family_train results/laya_v21/labels/family_train.jsonl <out_ckpt_dir>
Rows: {state, questions: {qid: q}, gold: {qid: {probabilities}}} from family_labels.py --write-train (E2 training
states only; block on; sha256 recorded in the plan). Config = R3/R7a's pc_stage2_train.py config (base L0
`convaiinnovations/laya`/multilingual, epochs 4, micro_batch 2, grad_accum 16 (effective 32), encoder lr 2.5e-5,
head lr 1e-4, min lr 1e-6, wd 0.01, clip 1.0, loss rlcd (soft cross-entropy + GRPO term against the soft target),
gradient checkpointing, calib_frac 0, seed 0). Differences from pc_stage2_train.py, and why: no pair-preserving block
shuffle (rows are single questions, not A/B pairs) and no even-row assertion; everything else identical. Not reused
verbatim because its 2-row pair assertion fails on these rows.
Estimated GPU time (R3: 0.57 s per row incl. 4 epochs on AC): 5,180 rows -> ~0.8 h on AC, ~1.6-2.5 h on battery.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("train_jsonl"); ap.add_argument("out_ckpt"); ap.add_argument("--micro-batch", type=int, default=2)
    a = ap.parse_args(argv)
    import torch
    from huggingface_hub import snapshot_download
    from laya.train import TrainConfig, finetune
    n_rows = sum(1 for l in Path(a.train_jsonl).read_text(encoding="utf-8").splitlines() if l.strip())
    md = os.path.join(snapshot_download("convaiinnovations/laya", allow_patterns=["multilingual/*"],
                                        local_files_only=True), "multilingual")
    mb = a.micro_batch
    cfg = TrainConfig(epochs=4, micro_batch=mb, grad_accum=32 // mb, gradient_checkpointing=True, calib_frac=0.0,
                      log_every=50)
    torch.cuda.reset_peak_memory_stats(); t0 = time.time()
    rep = finetune(a.train_jsonl, md, a.out_ckpt, cfg, device="cuda")
    res = dict(train_jsonl=a.train_jsonl, rows=n_rows, wall_s=round(time.time() - t0, 1),
               peak_alloc_GB=round(torch.cuda.max_memory_allocated() / 1e9, 2),
               config={k: (list(v) if isinstance(v, tuple) else v) for k, v in vars(cfg).items()}, report=rep)
    (Path(a.out_ckpt) / "family_train_run.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    print("RESULT", json.dumps({k: res[k] for k in ("rows", "wall_s", "peak_alloc_GB")}), flush=True)


if __name__ == "__main__":
    main()
