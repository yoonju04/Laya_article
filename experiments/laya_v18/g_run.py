"""v18 part G (research/laya_v18_G_protocol.md): one gpt-5-mini (reasoning high) call per item.
API only. The key is read by the OpenAI client from the process env; never printed or written.
  python -m experiments.laya_v18.g_run menu|free
"""
from __future__ import annotations
import ast, json, re, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/laya_v18/G"
MODEL = "gpt-5-mini"
PRICE_IN, PRICE_OUT = 0.25, 2.00   # USD / 1M tokens, OpenAI standard list price (read 2026-11-29)
FORBIDDEN = {"AT6a", "AT6abc", "AT2", "AT52", "AT53", "CC2", "CC3", "CCx"}
GATE = {"o3", "o4", "o6"}

STATES = json.loads((ROOT / "results/laya_v17/B/b0/states.json").read_text())
MENU = json.loads((ROOT / "results/laya_v17/Bprime/menu.json").read_text())["items"]


def state_text(sid):
    s = STATES[sid]
    return s if isinstance(s, str) else s["text"]


def fmt_q(name, q):
    opts = "\n".join(f"  {k}: {v}" for k, v in q["criteria"].items())
    return f"{name}. {q['instructions']}\nOptions:\n{opts}"


def menu_prompt(it):
    p = ("You are helping a simulation-based falsification tool for a Simulink model. Below is the requirement "
         "(SPEC) and a compact encoding of the model. Answer the question(s) by choosing ONE option id each.\n\n"
         "=== STATE ===\n" + state_text(it["spec_id"]) + "\n=== END STATE ===\n\n" + fmt_q("Q1", it["q1"]) + "\n")
    if it.get("q2"):
        p += ("\n" + fmt_q("Q2", it["q2"]) + "\nAnswer Q2 only if your Q1 answer is o3, o4 or o6; otherwise give null for q2.\n"
              '\nReply with exactly one JSON object on the last line: {"q1": "<option id>", "q2": "<option id or null>"}\n')
    else:
        p += '\nReply with exactly one JSON object on the last line: {"q1": "<option id>", "q2": null}\n'
    return p


FREE_TASK = """
TASK. Write ONE Python function `distance(sig)` that measures, from the simulated trajectory, how far this
trajectory is from violating the SPEC above. Convention: the return value is a finite float; a value <= 0 means the
SPEC is violated; a smaller positive value means closer to a violation. It should be informative (graded) even when
the trajectory is far from violating, so that a search can follow it downhill.

`sig` is a dict of numpy arrays on a uniform time grid over [0, 50] s (about 0.01 s step):
  sig["t"], sig["throttle"], sig["brake"], sig["speed"] (mph), sig["RPM"], sig["gear"] (values 1..4)
Use only numpy (import numpy as np) and math. No file, network or OS access, no randomness, no global state.
Return exactly one ```python code block that defines `distance` (helper functions allowed).
"""


def free_prompt(sid):
    return ("You are helping a simulation-based falsification tool for a Simulink model. Below is the requirement "
            "(SPEC) and a compact encoding of the model.\n\n=== STATE ===\n" + state_text(sid) + "\n=== END STATE ===\n" + FREE_TASK)


def call(prompt):
    from openai import OpenAI
    client = OpenAI()
    attempts = []
    for k in range(3):
        t0 = time.time()
        try:
            r = client.responses.create(model=MODEL, input=prompt, reasoning={"effort": "high"})
            attempts.append(dict(attempt=k + 1, ok=True, wall_s=round(time.time() - t0, 2)))
            return r, attempts
        except Exception as e:  # transport-level failure: retry identical prompt (max 2 retries)
            attempts.append(dict(attempt=k + 1, ok=False, wall_s=round(time.time() - t0, 2), error=f"{type(e).__name__}: {str(e)[:200]}"))
            time.sleep(5)
    return None, attempts


def usage_of(raw):
    u = raw.get("usage") or {}
    it, ot = u.get("input_tokens", 0), u.get("output_tokens", 0)
    rt = (u.get("output_tokens_details") or {}).get("reasoning_tokens", 0)
    return dict(input_tokens=it, output_tokens=ot, reasoning_tokens=rt, cost_usd=round(it * PRICE_IN / 1e6 + ot * PRICE_OUT / 1e6, 6))


def parse_menu(text, it):
    objs = re.findall(r"\{[^{}]*\}", text or "")
    for s in reversed(objs):
        try:
            o = json.loads(s)
        except Exception:
            continue
        if "q1" in o:
            q1 = o.get("q1"); q2 = o.get("q2")
            if q1 not in it["q1"]["criteria"]:
                return dict(status="unparseable", q1=q1, q2=q2)
            if q1 not in GATE or not it.get("q2"):
                return dict(status="ok", q1=q1, q2=None, q2_raw=q2)
            if q2 not in it["q2"]["criteria"]:
                return dict(status="unparseable_q2", q1=q1, q2=q2)
            return dict(status="ok", q1=q1, q2=q2)
    return dict(status="unparseable", q1=None, q2=None)


def run_menu():
    d = OUT / "menu"; d.mkdir(parents=True, exist_ok=True)
    for it in MENU:
        sid = it["spec_id"]
        assert it["source"] not in FORBIDDEN and sid.split("_")[0] not in FORBIDDEN
        if (d / f"{sid}.answer.json").exists():
            continue
        prompt = menu_prompt(it)
        (d / f"{sid}.prompt.txt").write_text(prompt)
        r, att = call(prompt)
        if r is None:
            ans = dict(spec_id=sid, status="call_failed", attempts=att)
        else:
            raw = r.model_dump(); (d / f"{sid}.response.json").write_text(json.dumps(raw, indent=1, default=str))
            ans = dict(spec_id=sid, **parse_menu(r.output_text, it), output_text=r.output_text, model=raw.get("model"),
                       attempts=att, **usage_of(raw))
        (d / f"{sid}.answer.json").write_text(json.dumps(ans, indent=1, ensure_ascii=False))
        print(sid, ans.get("status"), ans.get("q1"), ans.get("q2"), ans.get("output_tokens"), flush=True)


def run_free():
    d = OUT / "free"; d.mkdir(parents=True, exist_ok=True)
    for sid in ("AT51", "AT54"):
        if (d / f"{sid}.meta.json").exists():
            continue
        prompt = free_prompt(sid)
        (d / f"{sid}.prompt.txt").write_text(prompt)
        r, att = call(prompt)
        if r is None:
            meta = dict(spec_id=sid, status="call_failed", attempts=att)
        else:
            raw = r.model_dump(); (d / f"{sid}.response.json").write_text(json.dumps(raw, indent=1, default=str))
            m = re.findall(r"```python\s*\n(.*?)```", r.output_text, flags=re.S)
            code = max(m, key=len) if m else r.output_text
            (d / f"{sid}.distance.py").write_text(code)
            try:
                tree = ast.parse(code); fns = [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
                imports = sorted({a.name for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))
                                  for a in (n.names if isinstance(n, ast.Import) else [type("x", (), {"name": n.module})])})
                chk = dict(ast_ok=True, functions=fns, has_distance="distance" in fns, imports=imports)
            except SyntaxError as e:
                chk = dict(ast_ok=False, error=str(e))
            meta = dict(spec_id=sid, status="ok", executed=False, static_check=chk, model=raw.get("model"), attempts=att, **usage_of(raw))
        (d / f"{sid}.meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False))
        print(sid, meta.get("status"), meta.get("static_check"), meta.get("output_tokens"), flush=True)


if __name__ == "__main__":
    {"menu": run_menu, "free": run_free}[sys.argv[1]]()
