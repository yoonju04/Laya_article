"""Step A (protocol v2 §4): gpt-5-mini writes candidate hint FEATURE FUNCTIONS once per spec and variant.

  variant 'code': prompt = full mechanical code context of the model (code_context.py) + spec text + input interface
  variant 'spec': prompt = spec text + input interface only (no code)  -- CAAFE-style spec-only control
No robustness, simulation output, verdict or pilot result is ever part of a prompt. Output per (variant, spec) under
results/hint_functions/<variant>/: <spec>.prompt.txt, <spec>.response.json (raw API response, no key), <spec>.py
(extracted module), <spec>.validation.json (static check + determinism/finite/speed/non-constant on the 1024-row
pool INPUTS only), and usage.jsonl (tokens, cost estimate). The key is read from the process env only.

  python -m experiments.sf.hint_functions_gen --specs AT1,AT51,AT54,CC1,CC4 --variants code,spec
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import re
import time
from pathlib import Path

import numpy as np

from . import arch, code_context, hint_lib as H

MODEL = "gpt-5-mini"
PRICE_IN, PRICE_OUT = 0.25, 2.00          # USD per 1M tokens (same assumption as import_llmfals.py)
N_FEATURES = 8

TASK = """You are helping a simulation-based falsification tool find an input signal that makes a Simulink model
violate a requirement. Simulations are expensive. A cheap surrogate model will be trained on numeric FEATURES of the
candidate input signal (computed WITHOUT simulating). Your job: write {n} Python feature functions whose values you
expect to be informative about whether / how strongly the requirement gets violated for a candidate input.

Each function receives ONE argument `sig`, a dict:
  sig["t"]      numpy array of time stamps in seconds (uniform grid, ~0.05 s, from 0 to the horizon)
  sig["T"]      horizon in seconds (float)
{signal_lines}
  sig["cp"]     dict name -> {{"times": array, "values": array}} with the raw control points of each input
and must return ONE finite Python float. Use only numpy (import numpy as np) and math. No file, network or OS access,
no randomness, no global state. Each call must be fast (well under 5 ms). You may implement crude approximations of
the system dynamics if you think they help, using only the information given below.

Return exactly one ```python code block defining the functions and a module-level list

FEATURES = [
    {{"name": "short_snake_case_name", "fn": function_object, "description": "one sentence: what it measures and why it matters for violating the requirement"}},
    ...
]

with exactly {n} entries.
"""


def build_prompt(spec: str, variant: str) -> str:
    m = arch.MODELS_I1[arch.SPECS[spec]["model"]]
    sl = "\n".join(f'  sig["{n}"]  numpy array, input "{n}" in physical units, range [{lo:g}, {hi:g}]'
                   for n, lo, hi, _k in m["signals"])
    p = TASK.format(n=N_FEATURES, signal_lines=sl) + "\nREQUIREMENT AND INTERFACE:\n" + H.spec_text(spec) + "\n"
    if variant == "code":
        mdl, mat = m["src"]
        ctx = code_context.code_context(arch.MODELS / mdl, arch.MODELS / mat if mat else None)
        p += ("\nMODEL SOURCE (mechanical rendering of the Simulink .mdl: every block with its parameters, every signal "
              "line, every Stateflow chart, and every workspace variable it references; the root Inports receive the "
              "inputs in the order listed above):\n" + ctx + "\n")
    else:
        p += "\n(No model source is available; use only the requirement and interface above.)\n"
    return p


def call(prompt: str):
    from openai import OpenAI
    client = OpenAI()        # key from OPENAI_API_KEY in the process env; never printed or written
    t0 = time.time()
    r = client.responses.create(model=MODEL, input=prompt, reasoning={"effort": "high"})
    return r, time.time() - t0


def extract_code(text: str) -> str:
    m = re.findall(r"```python\s*\n(.*?)```", text, flags=re.S)
    return max(m, key=len) if m else text


def one(spec: str, variant: str, out: Path, pool: np.ndarray, attempt: int = 1):
    """Protocol v2-final §6.2: if a module yields 0 valid functions, exactly ONE regeneration with the identical prompt
    is allowed; the failed attempt is kept as <spec>.attempt1.* and both usages are logged."""
    d = out / variant
    if attempt == 2:
        for ext in (".prompt.txt", ".response.json", ".py", ".validation.json"):
            q = d / f"{spec}{ext}"
            if q.exists():
                q.rename(d / f"{spec}.attempt1{ext}")
    d.mkdir(parents=True, exist_ok=True)
    prompt = build_prompt(spec, variant)
    (d / f"{spec}.prompt.txt").write_text(prompt)
    r, wall = call(prompt)
    raw = r.model_dump()
    (d / f"{spec}.response.json").write_text(json.dumps(raw, indent=1, default=str))
    text = r.output_text
    code = extract_code(text)
    (d / f"{spec}.py").write_text(code)
    u = raw.get("usage") or {}
    it, ot = u.get("input_tokens", 0), u.get("output_tokens", 0)
    rt = (u.get("output_tokens_details") or {}).get("reasoning_tokens", 0)
    usage = dict(spec=spec, variant=variant, attempt=attempt, model=raw.get("model"), input_tokens=it, output_tokens=ot,
                 reasoning_tokens=rt, cost_usd_est=round(it * PRICE_IN / 1e6 + ot * PRICE_OUT / 1e6, 5),
                 wall_s=round(wall, 1), prompt_chars=len(prompt))
    static = H.check_module_source(code)
    rep, kept = [], []
    if not static:
        try:
            feats = H.load_module(d / f"{spec}.py")
            kept, rep = H.validate(feats, spec, pool)
        except Exception as e:  # noqa: BLE001
            rep = [dict(ok=False, error=f"load: {type(e).__name__}: {e}"[:400])]
    val = dict(spec=spec, variant=variant, static_errors=static, n_defined=len(rep), n_valid=len(kept),
               report=rep, validated_on="1024-row Sobol pool INPUTS (no outputs)")
    (d / f"{spec}.validation.json").write_text(json.dumps(val, indent=1))
    usage.update(n_defined=len(rep), n_valid=len(kept))
    with (out / "usage.jsonl").open("a") as f:
        f.write(json.dumps(usage) + "\n")
    if len(kept) == 0 and attempt == 1:
        return one(spec, variant, out, pool, attempt=2)
    return usage


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--specs", default="AT1,AT51,AT54,CC1,CC4")
    ap.add_argument("--variants", default="code,spec")
    ap.add_argument("--out", type=Path, default=H.HINT_DIR)
    ap.add_argument("--retry-only", default="", help="spec:variant[,..] whose attempt-1 module had 0 valid functions")
    a = ap.parse_args()
    assert os.environ.get("OPENAI_API_KEY"), "OPENAI_API_KEY not in env"
    jobs = [(s, v) for v in a.variants.split(",") for s in a.specs.split(",")]
    retry = [tuple(x.split(":")) for x in a.retry_only.split(",") if x]
    pools = {m: np.load(H.ROOT / "results" / "pools" / f"{m}_d{10 if m == 'AT' else 20}_n1024.npy") for m in ("AT", "CC")}
    with cf.ThreadPoolExecutor(5) as ex:
        if retry:
            futs = {ex.submit(one, s, v, a.out, pools[arch.SPECS[s]["model"]], 2): (s, v) for s, v in retry}
        else:
            futs = {ex.submit(one, s, v, a.out, pools[arch.SPECS[s]["model"]]): (s, v) for s, v in jobs}
        for f in cf.as_completed(futs):
            try:
                print(json.dumps(f.result()))
            except Exception as e:  # noqa: BLE001
                print(json.dumps({"job": futs[f], "error": f"{type(e).__name__}: {e}"[:300]}))


if __name__ == "__main__":
    main()
