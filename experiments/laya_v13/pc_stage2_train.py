"""Stage 2 R3 fine-tune on PC GPU from base L0 (identical S1 config + pair-preserving block shuffle).

Usage (PC .venv-laya-gpu, HF_HUB_OFFLINE=1):
  python -u pc_stage2_train.py <train.jsonl> <out_ckpt_dir> [--micro-batch 4]
"""
from __future__ import annotations

import argparse
import json
import os
import random
import time
import types
from pathlib import Path

import torch
from huggingface_hub import snapshot_download

os.environ.setdefault("HF_HUB_OFFLINE", "1")
import laya.train as LT
from laya.train import TrainConfig, finetune


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("train_jsonl")
    ap.add_argument("out_ckpt")
    ap.add_argument("--micro-batch", type=int, default=4)
    a = ap.parse_args(argv)

    train_path = Path(a.train_jsonl)
    n_rows = sum(1 for l in train_path.read_text(encoding="utf-8").splitlines() if l.strip())
    assert n_rows % 2 == 0, f"Expected paired 2-row blocks, got {n_rows}"

    class PairRandom(random.Random):
        def shuffle(self, x):
            if len(x) == n_rows and x and isinstance(x[0], dict):
                blocks = [x[i:i + 2] for i in range(0, len(x), 2)]
                random.Random.shuffle(self, blocks)
                x[:] = [e for b in blocks for e in b]
            else:
                random.Random.shuffle(self, x)

    proxy = types.ModuleType("random_pairs")
    proxy.__dict__.update(random.__dict__)
    proxy.Random = PairRandom
    LT.random = proxy

    md = os.path.join(snapshot_download("convaiinnovations/laya", allow_patterns=["multilingual/*"], local_files_only=True), "multilingual")
    mb = a.micro_batch
    cfg = TrainConfig(
        epochs=4,
        micro_batch=mb,
        grad_accum=32 // mb,
        gradient_checkpointing=True,
        calib_frac=0.0,
        log_every=50,
    )
    torch.cuda.reset_peak_memory_stats()
    t0 = time.time()
    rep = finetune(str(train_path), md, a.out_ckpt, cfg, device="cuda")
    out_dir = Path(a.out_ckpt)
    res = dict(
        train_jsonl=str(train_path),
        rows=n_rows,
        wall_s=round(time.time() - t0, 1),
        peak_alloc_GB=round(torch.cuda.max_memory_allocated() / 1e9, 2),
        config={k: (list(v) if isinstance(v, tuple) else v) for k, v in vars(cfg).items()},
        report=rep,
    )
    (out_dir / "r3_train_run.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    print("RESULT", json.dumps({k: res[k] for k in ("rows", "wall_s", "peak_alloc_GB")}), flush=True)


if __name__ == "__main__":
    main()
