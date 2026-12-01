"""Step-2 simulation plan for the category-based first-input experiment (EXPLORATORY, t605u). No simulation here.

  python -m experiments.laya_cat.plan      # writes results/laya_cat/sim_plan.json + sim_plan.sha256

Items (fixed seeds, research/laya_category_init_protocol.md §2):
  id 0..959     category items: category c = id // 30, sample i = id % 30, categories.sample(c, i, stream 20710)
  id 960..1259  Sobol items: scipy.stats.qmc.Sobol(d=10, scramble=True, seed=20720).random_base2(9)[:300]
Harness-agreement subset: 24 ids drawn without replacement by np.random.default_rng(SeedSequence([20740])) from all
1260 ids (each re-simulated through arch.ArchSUT(spec).simulate for all 5 specs = 120 extra simulations).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

from . import categories as C

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "laya_cat"
N_PER_CAT = 30
N_SOBOL = 300
SOBOL_SEED = 20720
STREAM_HARNESS = 20740
N_HARNESS = 24
SPECS = ("AT1", "AT51", "AT54", "AT6b", "AT6c")


def build():
    from scipy.stats import qmc
    items = []
    for c in C.categories():
        for i in range(N_PER_CAT):
            items.append(dict(id=len(items), kind="cat", cat=c["idx"], cat_key=c["key"], i=i, stream=C.STREAM_SIM,
                              u=C.sample(c["idx"], i, C.STREAM_SIM).tolist()))
    sob = qmc.Sobol(10, scramble=True, seed=SOBOL_SEED).random_base2(9)[:N_SOBOL]
    for j, u in enumerate(sob):
        items.append(dict(id=len(items), kind="sobol", cat=None, cat_key=None, i=j, stream=SOBOL_SEED, u=u.tolist()))
    rng = np.random.default_rng(np.random.SeedSequence([STREAM_HARNESS]))
    harness = sorted(int(x) for x in rng.choice(len(items), N_HARNESS, replace=False))
    return dict(version=C.VERSION, specs=list(SPECS), n_per_category=N_PER_CAT, n_sobol=N_SOBOL,
                streams=dict(category=C.STREAM_SIM, sobol_scramble_seed=SOBOL_SEED, harness_subset=STREAM_HARNESS),
                harness_ids=harness, items=items)


def main():
    import sys
    sys.path.insert(0, str(ROOT))
    for s in SPECS:
        from experiments.laya_v17 import refuse_spec
        refuse_spec(s)
    plan = build()
    OUT.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(plan).encode("utf-8")      # one line, no newline: CRLF-safe on the Windows checkout
    (OUT / "sim_plan.json").write_bytes(raw)
    h = hashlib.sha256(raw).hexdigest()
    (OUT / "sim_plan.sha256").write_text(f"{h}  sim_plan.json\n", encoding="utf-8")
    print(json.dumps(dict(n_items=len(plan["items"]), harness_ids=plan["harness_ids"], sha256=h)))


if __name__ == "__main__":
    main()
