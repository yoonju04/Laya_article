"""v19 E4 GPU scorer (PC; .venv-laya-gpu). NOT launched by anyone until the user says so.

Scores, one stage after the other in ONE process (GPU one job at a time), with chunk 1:
  r7a_val       R7a, E1 prompts (5C), all ordered pairs, order-symmetrised (r3_score_server.score_request), 120 val states
  r7a_a3        R7a, same, 101 A3 states (needs A3_DONE)
  r7a_base_val  R7a, base-option scoring (each candidate vs 'no edit (keep the parent as is)', both orders), 120 val states
  r3_5c_val     R3 (results/laya_v13/r3_ckpt_s1_5) with the 5C summary and no SEARCH STATE block (t584u addendum), 120 val
The scorer never reads rho1 / V2 (e4_common prompt builders only). Results -> results/laya_v19/E4/*.jsonl (resumable: a
state already in a jsonl is skipped; finished jsonl are never rewritten).

Start guards (all must hold): E3/train_r7a.DONE, E3/ckpt_r7a/r3_train_run.json, A3/A3_DONE, E4/E4_GO (created by hand
after the user's go; contains nothing secret), and --i-am-launching. A zero-truncation audit over every planned pair
(incl. the base-option pairs) runs before any scoring; any truncation / option collapse / cap-48 hit stops the run (E1.4).

  .venv-laya-gpu\\Scripts\\python.exe -u -m experiments.laya_v19.pc_e4_score --i-am-launching
  python -m experiments.laya_v19.pc_e4_score --smoke --smoke-states 1 --smoke-cands 5 --out /tmp/e4_smoke   (CPU, base Laya)
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

os.environ.setdefault("HF_HUB_OFFLINE", "1")

from experiments.laya_v19 import e4_common as C  # noqa: E402

ROOT = C.ROOT
V19 = ROOT / "results" / "laya_v19"
E3 = V19 / "E3"
OUT = V19 / "E4"
STAGES = ("r7a_val", "r7a_a3", "r7a_base_val", "r3_5c_val")
CKPT = dict(r7a=str(E3 / "ckpt_r7a"), r3=str(ROOT / "results" / "laya_v13" / "r3_ckpt_s1_5"))


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def tie_keys_base(sid: str, n: int) -> list[float]:
    """Base-option scoring tie-break: SHA-256 of 'v19_base|{state}' seeds the generator (same construction as v13 tie_keys)."""
    h = hashlib.sha256(f"v19_base|{sid}".encode("utf-8")).digest()
    return [float(x) for x in np.random.default_rng(int.from_bytes(h[:8], "little")).random(n)]


def check_guards():
    need = [E3 / "train_r7a.DONE", E3 / "ckpt_r7a" / "r3_train_run.json", V19 / "A3" / "A3_DONE", OUT / "E4_GO"]
    miss = [str(p) for p in need if not p.exists()]
    if miss:
        raise SystemExit("refusing, missing: " + "; ".join(miss))


def audit_state(ag, st, base: bool):
    """Same checks as r3_score_server.score_request (+ the base-option pairs when base=True)."""
    from laya.common import build_sequence
    tok, cfg = ag.tok, ag.cfg
    ML, HM = int(cfg["max_len"]), int(cfg["head_max_len"])
    text = C.STATES_5C[st["spec"]] + st["parent_line"]
    sids = tok(text.replace(tok.mask_token, " "), add_special_tokens=False)["input_ids"]
    opts = list(st["options"]) + ([C.BASE_OPTION] if base else [])
    cap48 = sum(1 for o in opts for lbl in (" A: ", " B: ") if len(tok(lbl + o, add_special_tokens=False)["input_ids"]) >= 48)
    n = len(st["options"])
    pairs = [(i, j) for i in range(n) for j in range(n) if i != j]
    if base:
        pairs += [(i, n) for i in range(n)] + [(n, i) for i in range(n)]
    trunc = oc = mx = 0
    for i, j in pairs:
        q = ag._to_internal({"type": "choice", "instructions": C.QUESTION, "criteria": {"A": opts[i], "B": opts[j]}})
        seq, _, ost, tst = build_sequence(tok, text, q, ML, HM, state_ids=sids, return_stats=True, return_truncation_stats=True)
        mx = max(mx, len(seq))
        trunc += int(bool(tst["truncated"] or tst["state_tokens_dropped"] > 0))
        oc += int(ost["options_distinct"] < ost["options"] or ost["tokens_per_option"] is not None)
    return dict(sid=st["sid"], pairs=len(pairs), trunc=trunc, oc=oc, cap48=cap48, max_seq=mx, state_tok=len(sids))


def score_base(ag, st, chunk=1):
    """Base-option scoring: candidate i vs the base option in both orders (2 calls per candidate).
    p_i = mean order-symmetrised probability of preferring the candidate; s_i = p_i / (p_i + q_i) with q_i the same for the
    base (normalised as rank_step does for pairs; raw p_i, q_i kept). Rank by s_i, tie-break SHA-256 'v19_base|{sid}'."""
    text = C.STATES_5C[st["spec"]] + st["parent_line"]
    opts = list(st["options"])
    n = len(opts)
    allo = opts + [C.BASE_OPTION]
    qs, ij = [], []
    for i in range(n):
        for a, b in ((i, n), (n, i)):
            qs.append({"type": "choice", "instructions": C.QUESTION, "criteria": {"A": allo[a], "B": allo[b]}}); ij.append((a, b))
    pp = {}
    for s in range(0, len(qs), chunk):
        res = ag.system_one(text, {f"q{k}": q for k, q in enumerate(qs[s:s + chunk])})
        if res["usage"].get("truncated") or res["usage"].get("options"):
            return dict(error="runtime_truncation", usage=str(res["usage"]))
        for k, (a, b) in enumerate(ij[s:s + chunk]):
            p = res["answers"][f"q{k}"]["probabilities"]
            pp[(a, b)] = (float(p["A"]), float(p["B"]))
    raw_p, raw_q, sc = [], [], []
    for i in range(n):
        p = 0.5 * (pp[(i, n)][0] + pp[(n, i)][1])      # candidate preferred (as A in (i,base); as B in (base,i))
        q = 0.5 * (pp[(i, n)][1] + pp[(n, i)][0])      # base preferred
        raw_p.append(p); raw_q.append(q); sc.append(p / (p + q) if p + q > 0 else 0.5)
    tk = tie_keys_base(st["sid"], n)
    order = sorted(range(n), key=lambda i: (-sc[i], tk[i]))
    return dict(scores=sc, raw_p=raw_p, raw_q=raw_q, order_local=order, n_calls=len(qs))


def run_stage(ag, tag, stage, states, mode, chunk=1):
    from experiments.laya_v13.r3_score_server import score_request
    path = OUT / f"{stage}.jsonl"
    done = {}
    if path.exists():
        done = {r["sid"]: r for r in (json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip())}
    t0 = time.time()
    with path.open("a", encoding="utf-8", newline="\n") as f:
        for k, st in enumerate(states, 1):
            if st["sid"] in done:
                continue
            t1 = time.time()
            if mode == "pairs":
                req = dict(state=C.STATES_5C[st["spec"]] + st["parent_line"], instruction=C.QUESTION,
                           options=list(st["options"]), tie_id=st["sid"])
                out = score_request(ag, tag, req, chunk)
            else:
                out = score_base(ag, st, chunk)
            if "error" in out:
                raise SystemExit(f"STOP {stage} {st['sid']}: {out}")
            row = dict(sid=st["sid"], set=st["set"], spec=st["spec"], cand_ids=st["cand_ids"], t_s=round(time.time() - t1, 3), **out)
            f.write(json.dumps(row) + "\n"); f.flush()
            (OUT / "e4_heartbeat.json").write_text(json.dumps(dict(t=now(), stage=stage, i=k, n=len(states), pid=os.getpid(),
                                                                    elapsed_s=round(time.time() - t0))), encoding="utf-8")
            print(f"[{stage}] {k}/{len(states)} {st['sid']} {row['t_s']}s", flush=True)
    (OUT / f"{stage}.DONE").write_text(now(), encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--i-am-launching", action="store_true")
    ap.add_argument("--stages", default=",".join(STAGES))
    ap.add_argument("--smoke", action="store_true", help="CPU smoke with base Laya on a few states (no guards; never writes into results/)")
    ap.add_argument("--smoke-states", type=int, default=1)
    ap.add_argument("--smoke-cands", type=int, default=5)
    ap.add_argument("--a3-dir", default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    global OUT
    if a.smoke:
        OUT = Path(a.out or "/tmp/e4_smoke")
    else:
        if not a.i_am_launching:
            raise SystemExit("refusing: needs --i-am-launching")
        check_guards()
    OUT.mkdir(parents=True, exist_ok=True)
    C.STATES_5C = C.load_states_5c()
    stages = a.stages.split(",")
    assert all(s in STAGES for s in stages), stages

    def trim(sts):
        if not a.smoke:
            return sts
        out = []
        for s in sts[:a.smoke_states]:
            k = a.smoke_cands
            out.append(dict(s, cand_ids=s["cand_ids"][:k], options=s["options"][:k]))
        return out

    plan = {}
    if "r7a_val" in stages or "r7a_base_val" in stages:
        plan["val"] = trim(C.val_states())
    if "r7a_a3" in stages:
        plan["a3"] = trim(C.a3_states(Path(a.a3_dir) if a.a3_dir else None))
    if "r3_5c_val" in stages:
        plan["r3"] = trim(C.r3_5c_val())
    import laya
    import torch
    dev = "cpu" if a.smoke else "cuda"

    def load(which):
        if a.smoke:
            return laya.load("convaiinnovations/laya", subfolder="multilingual", device=dev)
        return laya.load(CKPT[which], device=dev)

    groups = [("r7a", [s for s in ("r7a_val", "r7a_a3", "r7a_base_val") if s in stages]), ("r3", [s for s in ("r3_5c_val",) if s in stages])]
    audits = {}
    for which, sts in groups:
        if not sts:
            continue
        ag = load(which)
        for stage in sts:
            states = {"r7a_val": plan.get("val"), "r7a_a3": plan.get("a3"), "r7a_base_val": plan.get("val"), "r3_5c_val": plan.get("r3")}[stage]
            ar = [audit_state(ag, s, base=(stage == "r7a_base_val")) for s in states]
            bad = [x for x in ar if x["trunc"] or x["oc"] or x["cap48"]]
            audits[stage] = dict(n_states=len(ar), pairs=sum(x["pairs"] for x in ar), max_seq=max(x["max_seq"] for x in ar),
                                 max_state_tok=max(x["state_tok"] for x in ar), n_bad_states=len(bad), bad=[x["sid"] for x in bad])
            print("AUDIT", stage, json.dumps(audits[stage]), flush=True)
            if bad:
                (OUT / "e4_audit.json").write_text(json.dumps(audits, indent=1), encoding="utf-8")
                raise SystemExit(f"STOP: truncation audit failed in {stage}: {len(bad)} states (E1.4: stop and report, no improvised cut)")
        (OUT / "e4_audit.json").write_text(json.dumps(audits, indent=1), encoding="utf-8")
        for stage in sts:
            if (OUT / f"{stage}.DONE").exists():
                print("skip finished", stage); continue
            states = {"r7a_val": plan.get("val"), "r7a_a3": plan.get("a3"), "r7a_base_val": plan.get("val"), "r3_5c_val": plan.get("r3")}[stage]
            run_stage(ag, {"r7a_val": "v19_r7a", "r7a_a3": "v19_r7a", "r7a_base_val": "v19_r7a_base", "r3_5c_val": "v19_r3_5c"}[stage],
                      stage, states, "base" if stage == "r7a_base_val" else "pairs")
        del ag; gc.collect()
        if not a.smoke:
            torch.cuda.empty_cache()
    (OUT / "E4_SCORING_DONE").write_text(now(), encoding="utf-8")
    print("E4 scoring done", flush=True)


if __name__ == "__main__":
    main()
