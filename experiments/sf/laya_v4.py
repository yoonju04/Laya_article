"""v4 §3.1 Laya prior over the §2.1 feature map. Runs in the Laya venv (/workspace/.venv-laya).

Perspectives: one per atomic STL condition, parsed mechanically from arch.SPECS[spec]['stl'] (temporal op + window +
predicate). Per perspective three choice questions: Q-signal (root inputs), Q-window (the 15 grid windows), Q-filter
(max/min/mean/slope). Each asked with N_PERM random option orders (fixed seeds); probabilities averaged over orders.
u(sig, win, filt) = sum_p P_p(sig) P_p(win) P_p(filt); u_norm = u / max(u) (see v4_phase0.md for the min-max alternative).

Input modes (Phase-0 finding Z1: v2 Laya saw spec text AND the mechanical code_context, not only signal names):
  names : state = spec text only (requirement, outputs, inputs with ranges / control points) -- no model code
  v2ctx : identical to v2 -- spec text + every code_context section, probabilities averaged over sections
No simulation, robustness value or verdict is ever given (feedback arm template is separate and not used here).
"""
from __future__ import annotations

import argparse
import json
import re
import time
import zlib
from pathlib import Path

import numpy as np

from . import arch, hint_lib as H, laya_v2 as L2
from .v4_features import FILTERS, windows

N_PERM = 5
PERM_SEED = 20261122
ATOM_RE = re.compile(r"([GF])\[\s*([0-9.]+)\s*,\s*([0-9.]+)\s*\]\s*\(\s*([A-Za-z_]\w*)\s*(<=|>=|<|>)\s*([-0-9.eE]+)\s*\)")
FILT_TEXT = {"max": "maximum value of the signal over the window", "min": "minimum value of the signal over the window",
             "mean": "mean value of the signal over the window",
             "slope": "slope: (value at window end - value at window start) / window length"}


def perspectives(spec: str) -> list[dict]:
    out = []
    for m in ATOM_RE.finditer(arch.SPECS[spec]["stl"]):
        op, a, b, sig, rel, th = m.groups()
        out.append(dict(text=m.group(0), op=op, window=[float(a), float(b)], signal=sig, rel=rel, theta=float(th)))
    if not out:
        raise ValueError(f"no atomic condition parsed for {spec}")
    return out


def _wk(W):
    return f"[{W[0]:g}, {W[1]:g}] s"


def questions(spec: str, perm: int) -> dict:
    T = arch.MODELS_I1[arch.SPECS[spec]["model"]]["T"]
    ins = H.input_names(spec)
    req = arch.SPECS[spec]["stl"]
    rng = np.random.default_rng([PERM_SEED, zlib.crc32(spec.encode()), perm])
    qs = {}
    for i, p in enumerate(perspectives(spec)):
        ctxt = (f"Goal: find inputs that violate the requirement {req}. Focus on its condition {p['text']}.")
        sig_o = [ins[j] for j in rng.permutation(len(ins))]
        win_o = [windows(T)[j] for j in rng.permutation(15)]
        fil_o = [FILTERS[j] for j in rng.permutation(4)]
        qs[f"p{i}.signal"] = {"type": "choice", "instructions": f"{ctxt} Which input signal (controlled by the tester) "
                              f"most influences this condition?", "criteria": {s: f"input signal {s}" for s in sig_o}}
        qs[f"p{i}.window"] = {"type": "choice", "instructions": f"{ctxt} During which time window of the input signal "
                              f"does the input most influence this condition?", "criteria": {_wk(w): f"time window {_wk(w)}" for w in win_o}}
        qs[f"p{i}.filter"] = {"type": "choice", "instructions": f"{ctxt} Which property of the input signal over that "
                              f"window most influences this condition?", "criteria": {f: FILT_TEXT[f] for f in fil_o}}
    return qs


class NamesAsker(L2.Asker):
    def ask(self, qs, tag):
        o, u, dt = self._call(self.header, qs, tag)
        if u.get("truncated") or u.get("state_tokens_dropped", 0) > 0 or u.get("truncated_questions"):
            raise RuntimeError(f"names-mode state truncated: {u}")
        probs = {k: o["answers"][k]["probabilities"] for k in qs}
        self.log.write(json.dumps(dict(tag=tag, section=0, usage=u, latency_s=round(dt, 3), probabilities=probs)) + "\n")
        self.log.flush()
        return {k: {kk: float(probs[k].get(kk, 0.0)) for kk in qs[k]["criteria"]} for k in qs}, 1


def prior(spec: str, mode: str, out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    A = (NamesAsker if mode == "names" else L2.Asker)(spec, out / f"{spec}.{mode}.calls.jsonl")
    T = arch.MODELS_I1[arch.SPECS[spec]["model"]]["T"]
    ins, W = H.input_names(spec), windows(T)
    P = perspectives(spec)
    acc = {}
    nsec = []
    for perm in range(N_PERM):
        ans, n = A.ask(questions(spec, perm), f"v4.{mode}.perm{perm}")
        nsec.append(n)
        for k, v in ans.items():
            for kk, pv in v.items():
                acc.setdefault(k, {}).setdefault(kk, []).append(pv)
    mean = {k: {kk: float(np.mean(v)) for kk, v in d.items()} for k, d in acc.items()}
    sd = {k: {kk: float(np.std(v)) for kk, v in d.items()} for k, d in acc.items()}
    u = np.zeros((len(ins), len(W), len(FILTERS)))
    for i, _p in enumerate(P):
        ps = np.array([mean[f"p{i}.signal"][s] for s in ins])
        pw = np.array([mean[f"p{i}.window"][_wk(w)] for w in W])
        pf = np.array([mean[f"p{i}.filter"][f] for f in FILTERS])
        u += ps[:, None, None] * pw[None, :, None] * pf[None, None, :]
    res = dict(spec=spec, mode=mode, perspectives=P, signals=ins, windows=W, filters=list(FILTERS),
               u_raw=u.tolist(), u_norm=(u / u.max()).tolist(),
               max_over_mean=float(u.max() / u.mean()), probs_mean=mean, probs_sd_over_perms=sd,
               laya_calls=A.calls, laya_input_tokens=A.tokens, laya_wall_s=round(A.wall, 1), sections_per_perm=nsec,
               n_perm=N_PERM, perm_seed=PERM_SEED, laya_version=__import__("laya").__version__, router_model="multilingual")
    (out / f"{spec}.{mode}.prior.json").write_text(json.dumps(res, indent=1))
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", nargs="+", required=True)
    ap.add_argument("--mode", nargs="+", default=["names", "v2ctx"])
    ap.add_argument("--out", default="results/v4/laya_prior")
    a = ap.parse_args()
    for m in a.mode:
        for s in a.spec:
            t0 = time.time()
            r = prior(s, m, Path(a.out))
            print(f"{s} {m}: calls={r['laya_calls']} wall={r['laya_wall_s']}s max/mean={r['max_over_mean']:.2f} "
                  f"({time.time()-t0:.0f}s)", flush=True)
