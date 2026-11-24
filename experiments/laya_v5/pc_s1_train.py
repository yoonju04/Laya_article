# S1 per-family fine-tune (PC GPU). usage: python pc_s1_train.py <family dir> <out ckpt> [micro_batch=4]
# Pre-registered (research/laya_v5_s1_prereg.md): identical to plan-B S0 (ft_train.py, 4427e48) -- base multilingual
# checkpoint, epochs 4, 32 rows per optimizer update (micro_batch 4 x grad_accum 8; fallback micro_batch 2 x grad_accum
# 16 only if VRAM spill), package default LR/loss/seed/calibration (calib_frac 0.1, calib_max 400), gradient
# checkpointing -- on the family's rows only. F6_state: calib_frac 0 and the per-epoch item shuffle replaced by a shuffle
# of the 2-row blocks written by s1_prepare (pair-preserving; both rows of a pair in the same micro-batch).
import json, os, random, sys, time, types
import torch
from huggingface_hub import snapshot_download
import laya.train as LT
from laya.train import TrainConfig, finetune

fd, out = sys.argv[1], sys.argv[2]
MB = int(sys.argv[3]) if len(sys.argv) > 3 else 4
fam = os.path.basename(os.path.normpath(fd))
train = os.path.join(fd, "train.jsonl")
N = sum(1 for l in open(train, encoding="utf-8") if l.strip())
kw = {}
if fam == "F6_state":
    class PairRandom(random.Random):
        def shuffle(self, x):
            if len(x) == N and x and isinstance(x[0], dict):
                blocks = [x[i:i + 2] for i in range(0, len(x), 2)]
                random.Random.shuffle(self, blocks)
                x[:] = [e for b in blocks for e in b]
            else:
                random.Random.shuffle(self, x)
    proxy = types.ModuleType("random_pairs"); proxy.__dict__.update(random.__dict__); proxy.Random = PairRandom
    LT.random = proxy
    kw["calib_frac"] = 0.0
md = os.path.join(snapshot_download("convaiinnovations/laya", allow_patterns=["multilingual/*"]), "multilingual")
cfg = TrainConfig(epochs=4, micro_batch=MB, grad_accum=32 // MB, gradient_checkpointing=True,
                  eval_data=os.path.join(fd, "val.jsonl"), log_every=10, **kw)
torch.cuda.reset_peak_memory_stats(); t0 = time.time()
rep = finetune(train, md, out, cfg, device="cuda")
res = dict(family=fam, rows=N, wall_s=round(time.time() - t0, 1), peak_alloc_GB=round(torch.cuda.max_memory_allocated() / 1e9, 2),
           config={k: (list(v) if isinstance(v, tuple) else v) for k, v in vars(cfg).items()})
with open(os.path.join(out, "s1_run.json"), "w", encoding="utf-8") as f:
    json.dump(dict(res, report=rep), f, indent=1, default=str)
print("RESULT", json.dumps({k: res[k] for k in ("family", "rows", "wall_s", "peak_alloc_GB")}), flush=True)
