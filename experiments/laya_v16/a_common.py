"""v16-A (_thr2) constants and the pre-registered selection rule (research/laya_v16A_protocol.md §2). Nothing here simulates."""
from __future__ import annotations

from experiments.laya_v15 import a_common as C15

BASES = ("AT6b", "AT6c")
TV = {"AT6b": 8.0, "AT6c": 20.0}
V0 = {"AT6b": 50.0, "AT6c": 65.0}
W0 = 3000.0
W_GRID = tuple(float(w) for w in range(2600, 2901, 25))                      # 13 values
V_GRID = {"AT6b": tuple(float(v) for v in range(50, 39, -1)),              # 50..40, 11 values
          "AT6c": tuple(float(v) for v in range(65, 51, -1))}              # 65..52, 14 values
T_MAX = 0.1
SOBOL_N, SOBOL_SEED, SOBOL_M, SOBOL_D = 2000, 1600, 11, 10
SOBOL_FRAC = 0.5
SEEDS = tuple(range(11, 21))
BUDGET, CENSOR = 100, 101
SPECS = ("AT6b_thr2", "AT6c_thr2")
CAP_USD = 15.0
FORBIDDEN = C15.FORBIDDEN


def sobol_points():
    from scipy.stats import qmc
    return qmc.Sobol(d=SOBOL_D, scramble=True, seed=SOBOL_SEED).random_base2(m=SOBOL_M)[:SOBOL_N]


def rho(R: float, S: float, W: float, V: float) -> float:
    """rho of (G[0,30] rpm < W) -> (G[0,tv] speed < V) from R = max rpm on [0,30], S = max speed on [0,tv]."""
    return max(R - W, V - S)


def distance(base: str, W: float, V: float) -> float:
    return (W0 - W) / W0 + (V0[base] - V) / V0[base]


def job_order(seeds=SEEDS):
    return [(sp, s) for s in seeds for sp in SPECS]


def assert_allowed(spec: str) -> None:
    if spec in FORBIDDEN or spec.startswith("AT5") or spec.startswith("CC") or spec == "AT6a":
        raise SystemExit(f"refusing spec {spec} in v16-A")


def select(base: str, cx_rows: list[dict], sobol_rows: list[dict]) -> dict:
    """cx_rows: the 48 replays (base_of_cx, R, S8, S20); sobol_rows: (R, S8, S20). Returns table + choice (protocol §2)."""
    sk = "S8" if TV[base] == 8.0 else "S20"
    own = [r for r in cx_rows if r["base"] == base]
    n0 = sum(rho(r["R"], r[sk], W0, V0[base]) < 0 for r in sobol_rows)
    table = []
    for W in W_GRID:
        for V in V_GRID[base]:
            t_own = sum(rho(r["R"], r[sk], W, V) < 0 for r in own) / len(own)
            t_all = sum(rho(r["R"], r[sk], W, V) < 0 for r in cx_rows) / len(cx_rows)
            n = sum(rho(r["R"], r[sk], W, V) < 0 for r in sobol_rows)
            ok_i = t_own <= T_MAX and t_all <= T_MAX
            ok_ii = (n0 > 0) and n >= SOBOL_FRAC * n0
            table.append(dict(base=base, W=W, V=V, T_own=t_own, T_all=t_all, N=n, N0=n0, ratio=(n / n0) if n0 else None,
                              d=distance(base, W, V), crit_i=ok_i, crit_ii=ok_ii, eligible=ok_i and ok_ii))
    el = [r for r in table if r["eligible"]]
    el.sort(key=lambda r: (round(r["d"], 12), -r["W"], -r["V"]))
    choice = el[0] if el else None
    status = "N0=0: criterion (ii) undefined, stop" if n0 == 0 else ("chosen" if choice else "no eligible combination: stop")
    return dict(base=base, n_own=len(own), n_all=len(cx_rows), n_sobol=len(sobol_rows), N0=n0, n_eligible=len(el),
                status=status, choice=choice if n0 > 0 else None, table=table)
