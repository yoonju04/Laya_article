"""POST-HOC ORACLE (never read by any search method): simulate every row of a spec's fixed candidate pool once.
Used only for (a) checking whether the pool contains a falsifying row at all (an upper bound on what pool-based
methods can achieve), and (b) measuring Laya hint accuracy against true robustness.
  python -m experiments.sf.pool_oracle --spec AT1 --pool results/pools/AT_d10_n1024.npy --out results/oracle/AT1.jsonl"""
import argparse
import json
from pathlib import Path

import numpy as np

from . import arch


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--pool", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    pool = np.load(a.pool)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if a.out.exists():
        done = {json.loads(l)["pool_index"] for l in a.out.read_text().splitlines() if l.strip()}
    sut = arch.ArchSUT(a.spec)
    with a.out.open("a") as f:
        for i, u in enumerate(pool):
            if i in done:
                continue
            r = sut.simulate(u)
            f.write(json.dumps(dict(pool_index=i, robustness=r["robustness"], violation=r["violation"], status=r["status"],
                                    sim_s=round(r["sim_s"], 3)), default=float) + "\n")
            f.flush()


if __name__ == "__main__":
    main()
