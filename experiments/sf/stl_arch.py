# Copied verbatim (except this line) from bench-feasibility baad4f6 tools/bench/arch_sl.py: STL robustness + Instance-2 SUT.
"""ARCH-COMP FALS Simulink benchmarks AT (automatic transmission) and CC (chasing cars), instance 2, as black-box
objectives for fals_poc.py. Needs MATLAB + Simulink (+ Stateflow for AT) and the MATLAB Engine for Python.

Source of the specs: ARCH-COMP 2025 Category Report: Falsification (Khandait et al., EPiC Series in Computing,
easychair.org/publications/paper/xX5W), Sec. 2.1-2.2, Table 1 (sim time / sample step), Table 2 (STL formulas).
  AT  inputs 0 <= throttle <= 100, 0 <= brake <= 325; instance 2: piecewise constant, discontinuities at most every
      5 time units.  We use segments of exactly 5 s over [0, 35) (Table 1: AT min sim time 33 s) -> 7 + 7 = 14 dims.
  CC  inputs throttle, brake in [0, 1]; instance 2: piecewise constant, control points every 5 s, 20 segments over
      [0, 100) -> 20 + 20 = 40 dims.
Models: Autotrans_shift.mdl / cars.mdl as shipped in the Psi-TaLiRo ARCH-COMP 2024 repeatability package
(cpslab-asu, PartXExp/), output ports AT (speed v, rpm w, gear), CC (y1..y5).  Inport interpolation switched off.
Robustness: our own discrete-time STL robust semantics (min/max, Donze-Maler space robustness) on the output
resampled to the 0.01 s sample step of Table 1 (continuous signals linear, gear zero-order hold). Strict and
non-strict inequalities have the same robustness; a sim is a falsification iff robustness < 0 (ties at 0 are not).
Predicates follow the Psi-TaLiRo repeatability package (gear g_i := 0.5+i-1 <= gear <= 0.5+i)."""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np

DT = 0.01
MODELS_DIR = Path(os.environ.get("ARCH_MODELS", Path(__file__).resolve().parent / "models"))


# ---------------------------------------------------------------- STL robust semantics on a uniform grid
def _win(x: np.ndarray, a: float, b: float, op) -> np.ndarray:
    """op over x[t+a .. t+b] for every t (window truncated at the end of the trace)."""
    ia, ib = int(np.ceil(a / DT - 1e-9)), int(np.floor(b / DT + 1e-9))
    n = len(x)
    pad = np.full(ib + 1, np.nan)
    xp = np.concatenate([x, pad])
    W = np.lib.stride_tricks.sliding_window_view(xp, ib - ia + 1)[ia:ia + n]
    with np.errstate(all="ignore"):
        r = op(W, axis=1)
    return r


def G(x, a, b):
    return _win(x, a, b, np.nanmin)


def F(x, a, b):
    return _win(x, a, b, np.nanmax)


def AND(*xs):
    return np.minimum.reduce(xs)


def OR(*xs):
    return np.maximum.reduce(xs)


def NOT(x):
    return -x


def IMP(p, q):
    return np.maximum(-p, q)


def _at0(x):
    return float(x[0])


# ---------------------------------------------------------------- AT
AT_T, AT_SEG, AT_NSEG = 35.0, 5.0, 7
AT_LO, AT_HI = np.array([0.0, 0.0]), np.array([100.0, 325.0])


def _gear(g, i):
    return np.minimum(g - (i - 0.5), (i + 0.5) - g)


def _at5(g, i):
    gi = _gear(g, i)
    nxt = lambda p: F(p, 0.001, 0.1)
    return _at0(G(IMP(AND(NOT(gi), nxt(gi)), nxt(G(gi, 0, 2.5))), 0, 30))


def _at6(v, w, tv, vmax, wmax=3000):
    return _at0(IMP(G(wmax - w, 0, 30), G(vmax - v, 0, tv)))


AT_REQS = {
    "AT1": lambda v, w, g: _at0(G(120 - v, 0, 20)),
    "AT2": lambda v, w, g: _at0(G(4750 - w, 0, 10)),
    "AT51": lambda v, w, g: _at5(g, 1),
    "AT52": lambda v, w, g: _at5(g, 2),
    "AT53": lambda v, w, g: _at5(g, 3),
    "AT54": lambda v, w, g: _at5(g, 4),
    "AT6a": lambda v, w, g: _at6(v, w, 4, 35),
    "AT6b": lambda v, w, g: _at6(v, w, 8, 50),
    "AT6c": lambda v, w, g: _at6(v, w, 20, 65),
}
# contamination controls (protocol §15): renamed = identical requirement; threshold-changed = new thresholds
AT_REQS["AT6b_ren"] = AT_REQS["AT6b"]
AT_REQS["AT6c_ren"] = AT_REQS["AT6c"]
AT_REQS["AT6b_thr"] = lambda v, w, g: _at6(v, w, 8, 48, 2900)
AT_REQS["AT6c_thr"] = lambda v, w, g: _at6(v, w, 20, 62, 2900)
# v16-A _thr2 (research/laya_v16A_protocol.md §2 selection)
AT_REQS["AT6b_thr2"] = lambda v, w, g: _at6(v, w, 8, 47, 2825)
AT_REQS["AT6c_thr2"] = lambda v, w, g: _at6(v, w, 20, 61, 2825)
AT_REQS["AT6abc"] = lambda v, w, g: min(AT_REQS["AT6a"](v, w, g), AT_REQS["AT6b"](v, w, g), AT_REQS["AT6c"](v, w, g))

# ---------------------------------------------------------------- CC
CC_T, CC_SEG, CC_NSEG = 100.0, 5.0, 20
CC_LO, CC_HI = np.array([0.0, 0.0]), np.array([1.0, 1.0])
CC_REQS = {
    "CC1": lambda y: _at0(G(40 - y[54], 0, 100)),
    "CC2": lambda y: _at0(G(F(y[54] - 15, 0, 30), 0, 70)),
    "CC3": lambda y: _at0(G(OR(G(20 - y[21], 0, 20), F(y[54] - 40, 0, 20)), 0, 80)),
    "CC4": lambda y: _at0(G(F(G(y[54] - 8, 0, 5), 0, 30), 0, 65)),
    "CC5": lambda y: _at0(G(F(IMP(G(y[21] - 9, 0, 5), G(y[54] - 9, 5, 20)), 0, 8), 0, 72)),
    "CCx": lambda y: _at0(AND(*[G(y[k] - 7.5, 0, 50) for k in (21, 32, 43, 54)])),
}


# ---------------------------------------------------------------- simulation via MATLAB Engine
# Alternative instance-2 parametrization used by the Psi-TaLiRo ARCH-COMP 2024 repeatability package
# (PartXExp/benchmarks/{AT,CC}_benchmark/*_specifications.py): per-input segment counts over the horizon.
#   AT: throttle 7 segments, brake 3 segments over [0, 50)  -> 10 dims
#   CC: throttle 10 segments, brake 10 segments over [0, 100) -> 20 dims
PSITALIRO = {"AT": (50.0, (7, 3)), "CC": (100.0, (10, 10))}


class SimulinkBench:
    def __init__(self, model: str, req: str, eng=None, param: str = "report"):
        self.model = model.upper()
        if self.model == "AT":
            self.mdl, self.T, self.seg, self.nseg, self.lo, self.hi = "Autotrans_shift", AT_T, AT_SEG, AT_NSEG, AT_LO, AT_HI
            self.req_fn = AT_REQS[req]
        elif self.model == "CC":
            self.mdl, self.T, self.seg, self.nseg, self.lo, self.hi = "cars", CC_T, CC_SEG, CC_NSEG, CC_LO, CC_HI
            self.req_fn = CC_REQS[req]
        else:
            raise ValueError(model)
        self.param = param
        if param == "report":          # ARCH-COMP 2025 report text: equal 5 s segments for both inputs
            self.nsegs = (self.nseg, self.nseg)
        elif param == "psitaliro":
            self.T, self.nsegs = PSITALIRO[self.model]
            self.seg = None
        else:
            raise ValueError(param)
        self.req = req
        self.d = sum(self.nsegs)
        self.NAMES = [f"throttle_{k}" for k in range(self.nsegs[0])] + [f"brake_{k}" for k in range(self.nsegs[1])]
        self.eng = eng or start_engine()
        self.sim_seconds: list[float] = []

    def decode(self, u) -> np.ndarray:
        """unit vector -> U matrix [t, throttle, brake]: one row per breakpoint of either input (value held until the
        next row) and a final row at T."""
        u = np.clip(np.asarray(u, float), 0.0, 1.0)
        n0, n1 = self.nsegs
        th = self.lo[0] + u[:n0] * (self.hi[0] - self.lo[0])
        br = self.lo[1] + u[n0:n0 + n1] * (self.hi[1] - self.lo[1])
        t0, t1 = np.arange(n0) * self.T / n0, np.arange(n1) * self.T / n1
        ts = np.unique(np.round(np.concatenate([t0, t1]), 9))
        i0 = np.searchsorted(t0, ts + 1e-9, side="right") - 1
        i1 = np.searchsorted(t1, ts + 1e-9, side="right") - 1
        U = np.column_stack([ts, th[i0], br[i1]])
        return np.vstack([U, [self.T, th[-1], br[-1]]])

    def simulate(self, u):
        import time

        import matlab
        U = self.decode(u)
        t0 = time.time()
        t, y = self.eng.arch_sim(self.mdl, float(self.T), matlab.double(U.tolist()), nargout=2)
        self.sim_seconds.append(time.time() - t0)
        t, y = np.asarray(t, float).ravel(), np.asarray(y, float)
        return t, y, U

    def _grid(self, t, y):
        tg = np.round(np.arange(0.0, self.T + DT / 2, DT), 6)
        _, keep = np.unique(t[::-1], return_index=True)   # last sample at duplicated times (events)
        keep = len(t) - 1 - keep
        t, y = t[keep], y[keep]
        lin = np.column_stack([np.interp(tg, t, y[:, k]) for k in range(y.shape[1])])
        zoh = y[np.clip(np.searchsorted(t, tg, side="right") - 1, 0, len(t) - 1)]
        return tg, lin, zoh

    def robustness_from_trace(self, t, y) -> float:
        _, lin, zoh = self._grid(t, y)
        if self.model == "AT":
            return float(self.req_fn(lin[:, 0], lin[:, 1], zoh[:, 2]))
        Y = {21: lin[:, 1] - lin[:, 0], 32: lin[:, 2] - lin[:, 1], 43: lin[:, 3] - lin[:, 2], 54: lin[:, 4] - lin[:, 3]}
        return float(self.req_fn(Y))

    def robustness(self, u) -> float:
        t, y, _ = self.simulate(u)
        return self.robustness_from_trace(t, y)


def start_engine(models_dir: Path | None = None):
    import matlab.engine
    eng = matlab.engine.start_matlab("-nodesktop -nosplash")
    eng.cd(str(models_dir or MODELS_DIR), nargout=0)
    eng.addpath(str(Path(__file__).resolve().parent / "matlab"), nargout=0)
    eng.warning("off", "all", nargout=0)
    return eng
