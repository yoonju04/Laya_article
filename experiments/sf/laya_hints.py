"""Pre-simulation Laya hints for a fixed candidate pool (runs in the Laya venv: /workspace/.venv-laya).

State per candidate = mechanical code digest of the model (code_digest.py) + requirement (STL, ARCH Table 2 text) +
the candidate's control points (names, times, physical values). NO simulation output, verdict, robustness, label or
other candidate's result is ever part of the state. Questions are generic templates without any system number
(QUESTIONS below); the same templates are used for every benchmark.

Laya (github.com/NandhaKishorM/laya, laya.Router, model id laya-rl-agent) is a typed-decision classifier: it returns a
probability per option, it does not generate text. Hint features (compact, numeric):
  h_violate = P(likely) + 0.5 P(possible)               [Q-viol]
  h_switch  = 0*P(none) + 0.5*P(few) + 1*P(many)          [Q-modes]
  h_guard   = P(near_guard)                               [Q-guard]
Usage (input/state tokens, truncation) and latency are recorded per call.

  /workspace/.venv-laya/bin/python -m experiments.sf.laya_hints --spec AT51 --pool results/pools/AT.npy --out ...
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

QUESTIONS = {
    "Q-viol": {"type": "choice",
               "instructions": "Reading the system code and the candidate input, how likely is it that this input makes "
                               "the system violate the requirement?",
               "criteria": {"likely": "the input drives the system across the requirement's bound",
                            "possible": "the input brings the system close to the requirement's bound",
                            "unlikely": "the input keeps the system far from the requirement's bound"}},
    "Q-modes": {"type": "choice",
                "instructions": "How often will the discrete modes or states defined in the code switch while the "
                                "requirement is being checked, for this input?",
                "criteria": {"none": "the active mode does not change",
                             "few": "the mode changes once or twice",
                             "many": "the mode changes repeatedly"}},
    "Q-guard": {"type": "choice",
                "instructions": "Does this input keep a quantity tested in a transition guard of the code close to the "
                                "guard's threshold, so that small input changes would flip which transition fires?",
                "criteria": {"near_guard": "the guarded quantity stays close to a guard threshold",
                             "far_from_guard": "the guarded quantity stays far from every guard threshold"}},
}
FEATURES = ["h_violate", "h_switch", "h_guard"]


def features_from_answers(ans: dict) -> list[float]:
    pv = ans["Q-viol"]["probabilities"]
    pm = ans["Q-modes"]["probabilities"]
    pg = ans["Q-guard"]["probabilities"]
    return [pv.get("likely", 0.0) + 0.5 * pv.get("possible", 0.0),
            0.5 * pm.get("few", 0.0) + pm.get("many", 0.0),
            pg.get("near_guard", 0.0)]


def candidate_text(cps: list[dict]) -> str:
    parts = []
    for cp in cps:
        ts = ", ".join(f"{t:g}" for t in np.round(cp["times"], 1))
        vs = ", ".join(f"{v:.3g}" for v in cp["values"])
        parts.append(f"{cp['name']} (range {cp['lo']:g}..{cp['hi']:g}) at t=[{ts}] s: [{vs}]; pchip-interpolated")
    return "CANDIDATE INPUT: " + " | ".join(parts)


def build_state(digest: str, stl: str, outputs: str, cps: list[dict]) -> str:
    """Candidate and requirement first: Laya drops state tokens from the END when the context is full, so only the
    tail of the code digest can be lost (recorded as state_tokens_dropped / truncated_calls in the meta)."""
    return (f"REQUIREMENT (STL, must hold): {stl}\nOUTPUTS: {outputs}\n{candidate_text(cps)}\n"
            f"SYSTEM CODE DIGEST:\n{digest}")


def main():
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from experiments.sf import arch, code_digest
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--pool", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--model", default="multilingual")
    ap.add_argument("--limit", type=int, default=None)
    a = ap.parse_args()
    import laya
    from laya.router import Router
    spec = arch.SPECS[a.spec]
    m = arch.MODELS_I1[spec["model"]]
    mdl, mat = m["src"]
    dig = code_digest.digest(arch.MODELS / mdl, arch.MODELS / mat if mat else None)
    pool = np.load(a.pool)
    if a.limit:
        pool = pool[: a.limit]
    r = Router()
    H, usage, lat = [], [], []
    a.out.parent.mkdir(parents=True, exist_ok=True)
    raw_f = a.out.with_suffix(".answers.jsonl").open("w")
    t_all = time.time()
    for i, u in enumerate(pool):
        st = build_state(dig, spec["stl"], m["outputs"], arch.control_points(a.spec, u))
        t0 = time.time()
        o = r.predict(st, QUESTIONS, model=a.model)
        lat.append(time.time() - t0)
        H.append(features_from_answers(o["answers"]))
        usage.append(o.get("usage", {}))
        raw_f.write(json.dumps({"i": i, "answers": {k: v.get("probabilities") for k, v in o["answers"].items()},
                                "usage": o.get("usage"), "latency_s": round(lat[-1], 4)}) + "\n")
    raw_f.close()
    H = np.asarray(H, float)
    np.save(a.out, H)
    meta = {"spec": a.spec, "pool": str(a.pool), "n": len(pool), "features": FEATURES, "questions": QUESTIONS,
            "laya_version": getattr(laya, "__version__", None), "router_model": a.model,
            "model_id": o.get("model"), "routing": o.get("routing"),
            "digest_chars": len(dig), "example_state": st,
            "calls": len(pool), "input_tokens": int(sum(x.get("input_tokens", 0) for x in usage)),
            "state_tokens_max": int(max(x.get("state_tokens", 0) for x in usage)),
            "state_tokens_dropped_max": int(max(x.get("state_tokens_dropped", 0) for x in usage)),
            "truncated_calls": int(sum(bool(x.get("truncated")) for x in usage)),
            "latency_mean_s": float(np.mean(lat)), "wall_s": round(time.time() - t_all, 1),
            "feature_mean": H.mean(0).round(4).tolist(), "feature_std": H.std(0).round(4).tolist(),
            "inputs_used": "code digest + STL + candidate control points only (no simulation results)"}
    a.out.with_suffix(".meta.json").write_text(json.dumps(meta, indent=1))
    print(json.dumps({k: meta[k] for k in ("n", "wall_s", "latency_mean_s", "state_tokens_max", "state_tokens_dropped_max",
                                           "truncated_calls", "feature_mean", "feature_std")}))


if __name__ == "__main__":
    main()
