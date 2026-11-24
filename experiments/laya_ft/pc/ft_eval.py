# Plan B eval: predict every held-out row with a checkpoint. usage: python ft_eval.py <val.jsonl> <model: base|dir> <out.jsonl>
import json, sys, time
import laya
val, model, out = sys.argv[1:4]
ag = laya.load("convaiinnovations/laya", subfolder="multilingual", device="cuda") if model == "base" else laya.load(model, device="cuda")
t0 = time.time(); n = 0
with open(out, "w", encoding="utf-8") as fo:
    for line in open(val, encoding="utf-8"):
        r = json.loads(line)
        res = ag.system_one(r["state"], r["questions"])
        k = list(r["questions"])[0]
        a = res["answers"][k]
        fo.write(json.dumps(dict(qid=k, probabilities=a.get("probabilities"), choice=a.get("choice"),
                                 truncated=res["usage"]["truncated"])) + "\n"); n += 1
print("DONE", n, round(time.time() - t0, 1), flush=True)
