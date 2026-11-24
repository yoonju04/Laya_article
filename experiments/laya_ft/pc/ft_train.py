# Plan B small fine-tune (PC GPU). usage: python ft_train.py <dir with train.jsonl/val.jsonl> <out_ckpt_dir>
# Package defaults except micro_batch=4 (user) and gradient_checkpointing=True (memory saving); eval_data = by-model
# held-out synthetic val (curves only; AT never used).
import json, os, sys, time
import torch
from huggingface_hub import snapshot_download
from laya.train import TrainConfig, finetune
d, out = sys.argv[1], sys.argv[2]
md = os.path.join(snapshot_download("convaiinnovations/laya", allow_patterns=["multilingual/*"]), "multilingual")
cfg = TrainConfig(micro_batch=4, gradient_checkpointing=True, eval_data=os.path.join(d, "val.jsonl"), log_every=10)
torch.cuda.reset_peak_memory_stats(); t0 = time.time()
rep = finetune(os.path.join(d, "train.jsonl"), md, out, cfg, device="cuda")
res = dict(wall_s=round(time.time() - t0, 1), peak_alloc_GB=round(torch.cuda.max_memory_allocated() / 1e9, 2),
           config={k: (list(v) if isinstance(v, tuple) else v) for k, v in vars(cfg).items()})
with open(os.path.join(out, "ft_run.json"), "w", encoding="utf-8") as f:
    json.dump(dict(res, report=rep), f, indent=1, default=str)
print("RESULT", json.dumps(res, default=str), flush=True)
