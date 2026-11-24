"""Fixed candidate pools (scrambled Sobol on [0,1]^d), one per spec, shared by every pool-based method and seed.
Seed is fixed and recorded; the pool never depends on any simulation."""
from __future__ import annotations

import numpy as np
from scipy.stats import qmc

POOL_SEED = 20261121


def make_pool(d: int, n: int, seed: int = POOL_SEED) -> np.ndarray:
    m = int(np.ceil(np.log2(n)))
    return qmc.Sobol(d, scramble=True, seed=seed).random_base2(m)[:n]


if __name__ == "__main__":
    import argparse
    from pathlib import Path
    ap = argparse.ArgumentParser()
    ap.add_argument("--d", type=int, required=True)
    ap.add_argument("--n", type=int, default=2048)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    a.out.parent.mkdir(parents=True, exist_ok=True)
    np.save(a.out, make_pool(a.d, a.n))
