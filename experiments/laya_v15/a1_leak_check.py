"""v15 A1 _ren leak check (no MATLAB, no API). For each LLM-Falsifier prompts file, splits the text into the PROMPT
parts (what is sent to the model) and the LLM responses, and counts case-insensitive whole-word hits of the protocol
word list. A leak = any hit in a PROMPT part of a _ren file. Hits in responses are reported separately (the model's own
guesses, not a leak). Usage: python -m experiments.laya_v15.a1_leak_check <prompts files...> --out <json>"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

WORDS = ("throttle", "brake", "speed", "rpm", "gear", "transmission", "autotrans", "arch", "at6", "at6b", "at6c",
         "engine", "vehicle", "mph", "car", "shift", "simulink", "torque", "accelerat")


def split_prompts(text: str):
    prompts, responses = [], []
    for block in re.split(r"={20,}\nPROMPT #\d+ \(Evaluation #\d+\)\n={20,}\n", text)[1:]:
        if "LLM Final Response:" in block:
            p, r = block.split("LLM Final Response:", 1)
        else:
            p, r = block, ""
        prompts.append(p); responses.append(r)
    return prompts, responses


def count(texts, words=WORDS):
    out = {}
    for w in words:
        pat = re.compile(rf"(?<![A-Za-z0-9]){re.escape(w)}" + ("" if w == "accelerat" else r"(?![A-Za-z])"), re.I)
        out[w] = sum(len(pat.findall(t)) for t in texts)
    return out


def check(path: Path) -> dict:
    text = path.read_text(encoding="utf-8", errors="replace")
    pr, rs = split_prompts(text)
    cp, cr = count(pr), count(rs)
    return dict(file=path.name, n_prompts=len(pr), prompt_hits={k: v for k, v in cp.items() if v},
                response_hits={k: v for k, v in cr.items() if v}, leak=bool(sum(cp.values())) and "_ren_" in path.name,
                first_prompt=pr[0] if pr else None)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    res = [check(p) for p in a.files]
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(dict(words=WORDS, results=res, any_ren_leak=any(r["leak"] for r in res)), indent=1), encoding="utf-8")
    for r in res:
        print(r["file"], r["n_prompts"], "LEAK" if r["leak"] else "ok", r["prompt_hits"], "| responses:", r["response_hits"])


if __name__ == "__main__":
    main()
