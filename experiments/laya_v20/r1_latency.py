"""v20 R1 latency (report 지연 합격 기준): 100 warm-up + 10,000 timed route+update calls per router, cycling the
seeds 6-10 oracle states; candidate advice/feature build is inside route(); perf_counter_ns; simulation excluded.
Standalone: python r1_latency.py DIR   (DIR holds routers.py, r1_states.json, r1_models.json) -> DIR/r1_latency.json
"""
import json
import os
import platform
import sys
import time
from pathlib import Path

import numpy as np

D = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(D))
import routers as RT  # noqa: E402

st = json.load(open(D / "r1_states.json"))
mo = json.load(open(D / "r1_models.json"))
ctx = {sp: RT.SpecCtx(st["spec_tables"][sp]) for sp in st["spec_tables"]}
ctx_flat = {sp: RT.SpecCtx(st["spec_tables"][sp], flat=True) for sp in st["spec_tables"]}
states = sorted([s for s in st["states"] if s["seed"] >= 6], key=lambda s: (s["spec"], s["seed"], s["eval_idx"]))
eta = mo["eta_star"]
fac = {
    "A": (lambda: RT.TS(), ctx), "B": (lambda: RT.EXP4(eta=eta), ctx), "C": (lambda: RT.AOS(), ctx),
    "D": (lambda: RT.ComboScore(), ctx), "E": (lambda: RT.Gate(mo["gate"]), ctx),
    "F": (lambda: RT.LinUCB(mo["F"]["mu"], mo["F"]["sd"]), ctx), "G": (lambda: RT.Ridge(mo["G_full"]), ctx),
    "C-flat (P-flat)": (lambda: RT.AOS(), ctx_flat),
}
out = dict(python=sys.version, numpy=np.__version__, platform=platform.platform(), machine=platform.node(),
           threads={k: os.environ.get(k) for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")},
           n_warmup=100, n_timed=10000, routers={})
for name, (f, cx) in fac.items():
    rng = np.random.default_rng(np.random.SeedSequence([20300, len(name), ord(name[0])]))
    r, cur, k, ts = None, None, 0, []
    for n in range(10100):
        s = states[k % len(states)]
        if (s["spec"], s["seed"]) != cur or r is None:
            r = f(); r.reset(cx[s["spec"]], rng); cur = (s["spec"], s["seed"])
        t0 = time.perf_counter_ns()
        i = r.route(s)
        r.update(i, s["rho"][i])
        t1 = time.perf_counter_ns()
        if n >= 100:
            ts.append((t1 - t0) / 1e6)
        k += 1
    a = np.array(ts)
    out["routers"][name] = dict(median_ms=float(np.median(a)), p95_ms=float(np.percentile(a, 95)),
                                max_ms=float(a.max()), mean_ms=float(a.mean()), pass_p95_le_100ms=bool(np.percentile(a, 95) <= 100))
(D / "r1_latency.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
