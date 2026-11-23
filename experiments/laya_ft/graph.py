"""Graph spec -> .mdl text and -> fixed-step (Euler, ode1) vectorised Python simulator with identical semantics."""
from __future__ import annotations

import numpy as np
from scipy.interpolate import PchipInterpolator

from . import blocks as B

H = 0.01


class Graph:
    def __init__(self, name: str, h: float = H, stop: float = 50.0):
        self.name, self.h, self.stop = name, h, stop
        self.nodes: dict[str, B.Block] = {}
        self.src: dict[str, list[str]] = {}
        self.inports: list[str] = []
        self.outports: list[str] = []

    # ---- construction
    def inport(self, name):
        self.nodes[name] = B.Inport(); self.src[name] = []; self.inports.append(name); return name

    def add(self, name, blk, *inputs):
        assert name not in self.nodes, name
        assert len(inputs) == blk.nin, (name, blk.type, len(inputs), blk.nin)
        for i in inputs:
            assert i in self.nodes, (name, i)
        self.nodes[name] = blk; self.src[name] = list(inputs); return name

    def declare(self, name, blk):
        """Create a block whose inputs are wired later with connect() (needed for feedback through states)."""
        assert name not in self.nodes, name
        self.nodes[name] = blk; self.src[name] = []; return name

    def connect(self, name, *inputs):
        assert len(inputs) == self.nodes[name].nin, (name, len(inputs))
        self.src[name] = list(inputs)

    def outport(self, name, src):
        self.add(name, B.Outport(), src); self.outports.append(name); return name

    def hysteresis(self, name, u, lo, hi, init=0.0):
        """Two-threshold state machine (OFF->ON when u>hi, ON->OFF when u<lo), built from primitives."""
        one, zero = self.add(f"{name}_on", B.Constant(value=1.0)), self.add(f"{name}_off", B.Constant(value=0.0))
        thi, tlo = self.add(f"{name}_hi", B.Constant(value=hi)), self.add(f"{name}_lo", B.Constant(value=lo))
        rhi = self.add(f"{name}_up", B.RelOp(op=">"), u, thi)
        rlo = self.add(f"{name}_dn", B.RelOp(op="<"), u, tlo)
        prev = f"{name}_prev"
        # prev must exist before switches reference it -> create delay after, wire its input later
        self.nodes[prev] = B.UnitDelay(ic=init, h=self.h); self.src[prev] = []
        s2 = self.add(f"{name}_keep", B.Switch(thr=0.5), zero, rlo, prev)
        s = self.add(name, B.Switch(thr=0.5), one, rhi, s2)
        self.src[prev] = [s]
        return s

    # ---- evaluation order
    def _order(self):
        ft = [n for n, b in self.nodes.items() if b.feedthrough and not isinstance(b, B.Inport)]
        done = set(n for n, b in self.nodes.items() if not b.feedthrough or isinstance(b, B.Inport))
        order, left = [], list(ft)
        while left:
            prog = False
            for n in list(left):
                if all(s in done for s in self.src[n]):
                    order.append(n); done.add(n); left.remove(n); prog = True
            if not prog:
                raise ValueError(f"algebraic loop among {left}")
        return order

    def simulate(self, U: np.ndarray, probe: list | None = None):
        """U: (Bt, n_in, T+1) values at t=k*h. Returns Y (Bt, n_out, T+1) sampled at t=k*h.
        probe: optional block names; then returns (Y, {name: (Bt, T+1)}) (diagnostics only, same semantics)."""
        Bt, _, T1 = U.shape
        order = self._order()
        st = {n: b.init_state(Bt, self.h) for n, b in self.nodes.items()}
        stateful = [n for n, b in self.nodes.items() if not b.feedthrough]
        Y = np.zeros((Bt, len(self.outports), T1))
        PR = {n: np.zeros((Bt, T1)) for n in (probe or [])}
        for k in range(T1):
            val = {n: U[:, i, k] for i, n in enumerate(self.inports)}
            for n in stateful:
                val[n] = self.nodes[n].out(st[n], None)
            for n in order:
                val[n] = self.nodes[n].out(st[n], [val[s] for s in self.src[n]])
            for i, n in enumerate(self.outports):
                Y[:, i, k] = val[n]
            for n in PR:
                PR[n][:, k] = val[n]
            for n in stateful:
                st[n] = self.nodes[n].update(st[n], [val[s] for s in self.src[n]], self.h)
        return (Y, PR) if probe is not None else Y

    # ---- .mdl
    def to_mdl(self) -> str:
        names = list(self.nodes)
        col = {}
        # simple layered layout by depth
        depth = {}
        for n in self.inports:
            depth[n] = 0
        for n in names:
            if n not in depth:
                depth[n] = 1 + max([depth.get(s, 0) for s in self.src[n]] + [0])
        for d in set(depth.values()):
            col[d] = 0
        pos = {}
        for n in names:
            pos[n] = (30 + 120 * depth[n], 30 + 60 * col[depth[n]]); col[depth[n]] += 1
        out = [f'Model {{', f'  Name\t\t\t  "{self.name}"', '  Version\t\t  10.1',
               '  SolverType\t\t  "Fixed-step"', '  BooleanDataType\t  off', '  Solver\t\t  "ode1"', f'  FixedStep\t\t  "{self.h!r}"',
               '  StartTime\t\t  "0.0"', f'  StopTime\t\t  "{self.stop!r}"', '  LoadExternalInput\t  on',
               '  ExternalInput\t\t  "uin"', '  SaveTime\t\t  on', '  TimeSaveName\t\t  "tout"', '  SaveOutput\t\t  on',
               '  OutputSaveName\t  "yout"', '  SaveFormat\t\t  "Array"', '  SaveState\t\t  off',
               '  AlgebraicLoopMsg\t  "error"', '  ZeroCrossControl\t  "DisableAll"',
               '  System {', f'    Name\t\t    "{self.name}"', '    Location\t\t    [0, 0, 1200, 800]',
               '    Open\t\t    off']
        for n in names:
            b = self.nodes[n]
            port = None
            if isinstance(b, B.Inport):
                port = self.inports.index(n) + 1
            elif isinstance(b, B.Outport):
                port = self.outports.index(n) + 1
            out.append(b.emit(n, pos[n], port))
        # lines: group destinations by source
        dst: dict[str, list[tuple[str, int]]] = {}
        for n in names:
            for i, s in enumerate(self.src[n]):
                dst.setdefault(s, []).append((n, i + 1))
        for s, ds in dst.items():
            out.append("    Line {")
            out.append(f'      SrcBlock\t\t      "{s}"')
            out.append('      SrcPort\t\t      1')
            if len(ds) == 1:
                out.append(f'      DstBlock\t\t      "{ds[0][0]}"')
                out.append(f'      DstPort\t\t      {ds[0][1]}')
            else:
                for d, p in ds:
                    out += ["      Branch {", f'        DstBlock\t\t      "{d}"', f'        DstPort\t\t      {p}', "      }"]
            out.append("    }")
        out += ["  }", "}"]
        return "\n".join(out) + "\n"


def pchip_inputs(cp: np.ndarray, stop: float = 50.0, h: float = H) -> np.ndarray:
    """cp: (Bt, n_cp) control points equally spaced on [0, stop]. Returns (Bt, T+1) pchip-interpolated at t=k*h."""
    t = np.arange(int(round(stop / h)) + 1) * h
    xs = np.linspace(0, stop, cp.shape[1])
    return PchipInterpolator(xs, cp, axis=1)(t)


def make_inputs(cps: list[np.ndarray], stop: float = 50.0, h: float = H) -> np.ndarray:
    return np.stack([pchip_inputs(c, stop, h) for c in cps], axis=1)
