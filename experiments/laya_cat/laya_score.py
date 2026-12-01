"""Step-3 base-Laya category scoring, category-based first-input experiment (EXPLORATORY, t605u). NOT run yet.

No new simulation. Laya sees only the spec text, the model summary and the category descriptions; nothing from step 2
(no rho, no CE, no trace) is read by this module. Checkpoint: base Laya only (same snapshot as the first-shot
prereg); S1, R3, R7 or any other AT6-trained checkpoint is refused.

  python -m experiments.laya_cat.laya_score dryrun                 # box: mock predictor, pipeline check
  python -m experiments.laya_cat.laya_score tokens                 # box: token audit of every prompt
  python -m experiments.laya_cat.laya_score score --gpu --e4-done  # PC GPU only, after results/laya_v19/E4/E4_DONE

Per spec: all 32*31 = 992 ordered pairs (A, B), one ag.system_one call each, P(A) read. score_c = mean P(c picked)
over its 62 calls. Rank: higher score first, ties -> lower category index. 5 specs -> 4,960 calls.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from itertools import permutations
from pathlib import Path

import numpy as np

from . import categories as C

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "laya_cat"
SPECS = ("AT1", "AT51", "AT54", "AT6b", "AT6c")
CHECKPOINT = dict(repo="convaiinnovations/laya", subfolder="multilingual",
                  revision="fd4f9dbcf4fde222fd43174bdd4c3b08b789e4e1",
                  model_safetensors_sha256="9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204")
E4_DONE_FLAG = ROOT / "results" / "laya_v19" / "E4" / "E4_DONE"

_INPUTS = "Inputs (pchip over [0,50]s): T=throttle [0,100] at 7 uniform pts; B=brake [0,325] at 3 uniform pts."
SPEC_LINES = {   # AT6b / AT6c: verbatim SPEC lines of results/laya_v19/E1/states_5C.json (checked at run time)
    "AT1": "SPEC: Speed must stay below 120 for the first 20 s. A counterexample reaches speed 120 or more within 20 s. "
           "Window [0,50]s. Violated if robustness<0. Outputs: speed. " + _INPUTS,
    "AT51": "SPEC: During the first 30 s, whenever the gear shifts into gear 1, it must then stay in gear 1 for 2.5 s. "
            "A counterexample shifts into gear 1 within the first 30 s and leaves gear 1 again in less than 2.5 s. "
            "Window [0,50]s. Violated if robustness<0. Outputs: gear. " + _INPUTS,
    "AT54": "SPEC: During the first 30 s, whenever the gear shifts into gear 4, it must then stay in gear 4 for 2.5 s. "
            "A counterexample shifts into gear 4 within the first 30 s and leaves gear 4 again in less than 2.5 s. "
            "Window [0,50]s. Violated if robustness<0. Outputs: gear. " + _INPUTS,
    "AT6b": "SPEC: If RPM stays below 3000 for the first 30 s, speed must stay below 50 for the first 8 s. A counterexample "
            "keeps RPM below 3000 for 30 s AND reaches speed 50 or more within 8 s. Window [0,50]s. Violated if "
            "robustness<0. Outputs: speed, RPM. " + _INPUTS,
    "AT6c": "SPEC: If RPM stays below 3000 for the first 30 s, speed must stay below 65 for the first 20 s. A counterexample "
            "keeps RPM below 3000 for 30 s AND reaches speed 65 or more within 20 s. Window [0,50]s. Violated if "
            "robustness<0. Outputs: speed, RPM. " + _INPUTS,
}
INSTRUCTIONS = ("Two categories of test inputs, A and B, are described in the state. Is a test input drawn from "
                "category A or from category B more likely to make the system violate the requirement (a counterexample)?")
CRITERIA = {"A": "an input from category A is more likely to violate the requirement",
            "B": "an input from category B is more likely to violate the requirement"}


def model_block():
    """MODEL block (AT model summary) of states_5C.json, identical for AT6b and AT6c (checked); used for every spec."""
    st = json.loads((ROOT / "results/laya_v19/E1/states_5C.json").read_text(encoding="utf-8"))["states"]
    blocks = {s: st[s].split("\n", 1)[1] for s in ("AT6b", "AT6c")}
    assert blocks["AT6b"] == blocks["AT6c"]
    for s in ("AT6b", "AT6c"):
        assert st[s].split("\n", 1)[0] == SPEC_LINES[s], s
    return blocks["AT6b"]


def state_text(spec, mb, da, db):
    return "%s\n%s\nCATEGORY A\n%s\nCATEGORY B\n%s" % (SPEC_LINES[spec], mb, da, db)


def question():
    return {"type": "choice", "instructions": INSTRUCTIONS, "criteria": dict(CRITERIA)}


def run(pred, label):
    from experiments.laya_v17 import refuse_spec
    mb = model_block(); cats = C.categories(); desc = [c["description"] for c in cats]
    out = dict(label=label, checkpoint=CHECKPOINT, version=C.VERSION, specs={}, wall_s={})
    raw = []
    for spec in SPECS:
        refuse_spec(spec)
        pairs = list(permutations(range(32), 2))
        t0 = time.perf_counter()
        probs = pred([state_text(spec, mb, desc[i], desc[j]) for i, j in pairs])
        out["wall_s"][spec] = time.perf_counter() - t0
        acc, cnt = np.zeros(32), np.zeros(32)
        for (i, j), pa in zip(pairs, probs):
            acc[i] += pa; acc[j] += 1 - pa; cnt[i] += 1; cnt[j] += 1
            raw.append(dict(spec=spec, a=i, b=j, p_a=pa))
        score = acc / cnt
        rank = sorted(range(32), key=lambda c: (-score[c], c))
        out["specs"][spec] = dict(n_calls=len(pairs), score=score.tolist(), order=rank, top1=rank[0],
                                  top1_tied=bool(np.sum(score == score[rank[0]]) > 1))
    OUT.mkdir(parents=True, exist_ok=True)
    b = json.dumps(out, indent=1).encode("utf-8")
    (OUT / f"laya_scores_{label}.json").write_bytes(b)
    (OUT / f"laya_scores_{label}.sha256").write_text(hashlib.sha256(b).hexdigest() + f"  laya_scores_{label}.json\n", encoding="utf-8")
    (OUT / f"laya_scores_{label}_raw.json").write_text(json.dumps(raw), encoding="utf-8")
    return out


class MockPredictor:
    def __call__(self, texts):
        return [int(hashlib.sha256(t.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF for t in texts]


class LayaPredictor:
    """Same loading and checks as experiments.laya_fs.firstshot.LayaPredictor (base snapshot, sha256 verified)."""
    def __init__(self):
        import os
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        import laya
        from huggingface_hub import hf_hub_download
        f = hf_hub_download(CHECKPOINT["repo"], "model.safetensors", subfolder=CHECKPOINT["subfolder"], revision=CHECKPOINT["revision"])
        h = hashlib.sha256(Path(f).read_bytes()).hexdigest()
        if h != CHECKPOINT["model_safetensors_sha256"]:
            raise SystemExit("checkpoint sha256 mismatch (only the base snapshot is allowed): %s" % h)
        self.ag = laya.load(CHECKPOINT["repo"], subfolder=CHECKPOINT["subfolder"], device="cuda")

    def __call__(self, texts):
        out = []
        for t in texts:
            res = self.ag.system_one(t, {"q": question()})
            if res["usage"]["truncated"] or res["usage"].get("options"):
                raise RuntimeError("truncation/option collapse: %s" % res["usage"])
            out.append(float(res["answers"]["q"]["probabilities"]["A"]))
        return out


def token_audit():
    import glob
    from tokenizers import Tokenizer
    f = glob.glob(str(Path.home() / ".cache/huggingface/hub/models--convaiinnovations--laya/snapshots/*/multilingual/tokenizer/tokenizer.json"))[0]
    tk = Tokenizer.from_file(f)
    L = lambda s: len(tk.encode(s, add_special_tokens=False).ids)
    mb = model_block(); desc = [c["description"] for c in C.categories()]
    d2 = sorted(map(L, desc))[-2:]
    head = L(INSTRUCTIONS) + sum(L(" %s: %s" % (k, v)) for k, v in CRITERIA.items())
    opt = max(L(" %s: %s" % (k, v)) for k, v in CRITERIA.items())
    mx = max(L(SPEC_LINES[s]) for s in SPECS) + L(mb) + L("\n\nCATEGORY A\n\nCATEGORY B\n") + sum(d2)
    return dict(max_state_tokens=mx, head_tokens=head, max_option_tokens=opt, max_len=1024, head_max_len=256,
                fits=bool(mx + head + 8 <= 1024 and head <= 256 and opt < 48))


def main():
    sys.path.insert(0, str(ROOT))
    cmd = sys.argv[1] if len(sys.argv) > 1 else "dryrun"
    if cmd == "dryrun":
        o = run(MockPredictor(), "DRYRUN_mock")
        print(json.dumps({s: dict(top1=v["top1"], n_calls=v["n_calls"]) for s, v in o["specs"].items()}))
    elif cmd == "tokens":
        print(json.dumps(token_audit(), indent=1))
    elif cmd == "score":
        if "--gpu" not in sys.argv or "--e4-done" not in sys.argv or not E4_DONE_FLAG.exists():
            raise SystemExit("refused: scoring runs only on the PC GPU after v19 E4 (gate %s + --gpu --e4-done)" % E4_DONE_FLAG)
        run(LayaPredictor(), "base_v1")
    else:
        raise SystemExit(cmd)


if __name__ == "__main__":
    main()
