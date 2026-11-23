"""Parity inputs for generator v2 (frozen). python -m experiments.laya_ft.parity_v2_prepare OUT_DIR CORPUS_V2 BATCH_MANIFEST
Writes OUT_DIR/first3 (3 diverse models incl. an anti-windup PI model) and OUT_DIR/set (the 50-model stratified parity
set re-selected on the v2 corpus + every labelled batch model not in it), each with .mdl, _U.csv, _Ypy.csv, models.txt,
selection.json. Inputs: parity.prepare (one random input per model, seed 0, generator INPUT_RANGES / N_CP)."""
import json
import sys
from pathlib import Path

from .generator import GENERATOR_VERSION, INPUT_RANGES, N_CP, generate
from .parity import prepare, stratified


def main(out: Path, corpus: Path, manifest: Path):
    rows = [json.loads(l) for l in (corpus / "scores.jsonl").read_text().splitlines()]
    acc = {r["seed"]: r for r in rows if r["accepted"]}
    ch = stratified(rows, 50)
    par = [r["seed"] for r in ch]
    batch = [int(x["system_id"][4:]) for x in json.loads(manifest.read_text())["systems"]]
    extra = [s for s in batch if s not in par]
    sel = par + extra
    pi_aw = next(s for s in sel if generate(s).meta.get("pi_variant") == "antiwindup")
    pi_m = next(s for s in sel if generate(s).meta.get("pi_variant") == "masked")
    other = next(s for s in sel if acc[s]["slots"]["controller"] == "cruise_bangbang")
    first3 = [pi_aw, pi_m, other]
    for sub, seeds in (("first3", first3), ("set", sel)):
        d = out / sub
        prepare(d, [generate(s).graph for s in seeds], ranges=INPUT_RANGES, ncp=N_CP)
        (d / "selection.json").write_text(json.dumps(dict(generator_version=GENERATOR_VERSION, seeds=seeds,
            parity50=par if sub == "set" else None, extra_batch=extra if sub == "set" else None,
            variants={f"syn_{s:05d}": generate(s).meta.get("pi_variant") for s in seeds}), indent=1))
    print("first3", first3, "set", len(sel), "(parity50", len(par), "+ extra", len(extra), ")",
          "batch covered", len(set(batch) & set(sel)), "/", len(batch))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
