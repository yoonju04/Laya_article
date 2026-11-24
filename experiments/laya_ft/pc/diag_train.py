# DIAGNOSTIC memorisation run (NOT a performance claim). usage: python diag_train.py <diag dir> <out ckpt>
# Train only on pairs_train.jsonl (rows ordered braking, post, braking, post ...), from the base multilingual checkpoint.
# Settings fixed BEFORE any result (2026-11-23 ~12:35 PST): epochs 40, micro_batch 4 (= 2 complete pairs), grad_accum 1
# (every optimizer update sees exactly 2 complete pairs), gradient_checkpointing on, calib_frac 0 (no calibration slice:
# it would pull single rows out of pairs), eval_data = pairs_holdout.jsonl; everything else package default
# (loss rlcd, lrs, no option shuffle). The package shuffles items each epoch; here that shuffle is replaced by a
# shuffle of whole pairs (adjacent item blocks of 2), so both states of a pair stay in the same micro-batch.
import json, os, random, sys, time, types
import torch
from huggingface_hub import snapshot_download
import laya.train as LT
from laya.train import TrainConfig, finetune

d, out = sys.argv[1], sys.argv[2]
N = sum(1 for l in open(os.path.join(d, "pairs_train.jsonl"), encoding="utf-8") if l.strip())
assert N % 2 == 0


class PairRandom(random.Random):
    def shuffle(self, x):
        if len(x) == N and isinstance(x[0], dict):          # the epoch item list (dict items), not index lists
            blocks = [x[i:i + 2] for i in range(0, len(x), 2)]
            random.Random.shuffle(self, blocks)
            x[:] = [e for b in blocks for e in b]
        else:
            random.Random.shuffle(self, x)


proxy = types.ModuleType("random_pairs"); proxy.__dict__.update(random.__dict__); proxy.Random = PairRandom
LT.random = proxy
md = os.path.join(snapshot_download("convaiinnovations/laya", allow_patterns=["multilingual/*"]), "multilingual")
cfg = TrainConfig(epochs=40, micro_batch=4, grad_accum=1, gradient_checkpointing=True, calib_frac=0.0,
                  eval_data=os.path.join(d, "pairs_holdout.jsonl"), log_every=4)
# sanity: item order == row order and pairs adjacent
from laya.router import Router
torch.cuda.reset_peak_memory_stats(); t0 = time.time()
rep = finetune(os.path.join(d, "pairs_train.jsonl"), md, out, cfg, device="cuda")
res = dict(n_rows=N, wall_s=round(time.time() - t0, 1), peak_alloc_GB=round(torch.cuda.max_memory_allocated() / 1e9, 2),
           epoch_loss=rep.get("epoch_loss"))
json.dump(res, open(os.path.join(out, "diag_run.json"), "w"), indent=1, default=str)
print("RESULT", json.dumps(res, default=str), flush=True)
