"""R3 pairwise scoring server for the exploratory Stage 3 R3-s5 arm (runs in .venv-laya-gpu; MATLAB runner is .venv-bench).

JSON lines over 127.0.0.1 TCP. Request {"cmd":"score","state":..,"instruction":..,"options":[..],"tie_id":..} ->
{"order_local":[..],"scores":[..],"n_pairs":N,"audit":{...},"elapsed_s":..} or {"error":...}. {"cmd":"shutdown"} stops.
Scoring = identical to pc_stage1_score (system_one choice questions, all ordered pairs, rank_step symmetrization + tie-break).
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import time
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
import laya
from laya.common import build_head, build_sequence

from experiments.laya_v13.pc_stage1_score import rank_step


def score_request(ag, tag, req, chunk):
    tok, cfg = ag.tok, ag.cfg
    ML, HM = int(cfg["max_len"]), int(cfg["head_max_len"])
    state, ins, opts = req["state"], req["instruction"], req["options"]
    n = len(opts)
    if n == 1:
        return dict(order_local=[0], scores=[1.0], n_pairs=0, audit=dict(trunc=0, oc=0, cap48=0, max_seq=0))
    sids = tok(state.replace(tok.mask_token, " "), add_special_tokens=False)["input_ids"]
    cap48 = sum(1 for o in opts for lbl in (" A: ", " B: ") if len(tok(lbl + o, add_special_tokens=False)["input_ids"]) >= 48)
    trunc = oc = max_sq = 0
    qs, ij = [], []
    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            q = {"type": "choice", "instructions": ins, "criteria": {"A": opts[i], "B": opts[j]}}
            q_int = ag._to_internal(q)
            seq_ids, _, ost, tst = build_sequence(tok, state, q_int, ML, HM, state_ids=sids, return_stats=True, return_truncation_stats=True)
            max_sq = max(max_sq, len(seq_ids))
            trunc += int(bool(tst["truncated"] or tst["state_tokens_dropped"] > 0))
            oc += int(ost["options_distinct"] < ost["options"] or ost["tokens_per_option"] is not None)
            qs.append(q); ij.append((i, j))
    audit = dict(trunc=trunc, oc=oc, cap48=cap48, max_seq=max_sq, max_state=len(sids))
    if trunc or oc or cap48:
        return dict(error="audit_failed", audit=audit)
    pp = {}
    for s in range(0, len(qs), chunk):
        res = ag.system_one(state, {f"q{k}": q for k, q in enumerate(qs[s:s + chunk])})
        if res["usage"].get("truncated") or res["usage"].get("options"):
            return dict(error="runtime_truncation", usage=str(res["usage"]), audit=audit)
        for k, (i, j) in enumerate(ij[s:s + chunk]):
            p = res["answers"][f"q{k}"]["probabilities"]
            pp[(i, j)] = (float(p["A"]), float(p["B"]))
    step = dict(step_id=req["tie_id"], spec="", seed=0, eval_idx=0, valid_cands=[{"cand": i} for i in range(n)])
    r = rank_step(tag, step, pp)
    return dict(order_local=r["order_local"], scores=r["scores"], n_pairs=len(qs), audit=audit)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--ckpt", required=True)
    ap.add_argument("--port", type=int, default=50613)
    ap.add_argument("--ready", required=True)
    ap.add_argument("--tag", default="r3s5")
    ap.add_argument("--chunk", type=int, default=64)
    a = ap.parse_args(argv)
    ag = laya.load(a.ckpt, device="cuda")
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", a.port))
    srv.listen(1)
    Path(a.ready).write_text(json.dumps(dict(pid=os.getpid(), port=a.port, ckpt=a.ckpt, t=time.time())), encoding="utf-8")
    print(f"READY port={a.port} ckpt={a.ckpt}", flush=True)
    n_req = 0
    while True:
        conn, _ = srv.accept()
        f = conn.makefile("rwb")
        stop = False
        try:
            for line in f:
                req = json.loads(line.decode("utf-8"))
                if req.get("cmd") == "shutdown":
                    f.write(b'{"ok": true}\n'); f.flush(); stop = True; break
                t0 = time.time()
                try:
                    out = score_request(ag, a.tag, req, a.chunk)
                except Exception as e:  # report to client, keep serving
                    out = dict(error=f"{type(e).__name__}: {e}")
                out["elapsed_s"] = round(time.time() - t0, 3)
                n_req += 1
                print(f"req {n_req} {req.get('tie_id')} n={len(req.get('options', []))} {out.get('elapsed_s')}s err={out.get('error')}", flush=True)
                f.write((json.dumps(out) + "\n").encode("utf-8")); f.flush()
        except (ConnectionResetError, BrokenPipeError):
            pass
        finally:
            try:
                f.close(); conn.close()
            except Exception:
                pass
        if stop:
            break
    srv.close()
    print("SHUTDOWN", flush=True)


if __name__ == "__main__":
    main()
