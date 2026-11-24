"""Block library for synthetic Simulink-like systems.

Each block has: a vectorised Python step semantics (arrays of shape (B,) = batch of input trajectories) and an
.mdl emitter. Fixed-step Euler (Simulink ode1) at step h, so Python and Simulink share solver semantics:
  * stateful blocks (Integrator, TransferFcn, UnitDelay, Delay) output their state; no direct feedthrough
  * state update at end of step: Integrator x+=h*u ; TransferFcn x+=h*(-x/tau+u), y=K/tau*x ; UnitDelay x=u
"""
from __future__ import annotations

import numpy as np

_TAB = "      "


def fnum(x) -> str:
    return repr(float(x))


def farr(v) -> str:
    return "[" + " ".join(repr(float(x)) for x in np.asarray(v).ravel()) + "]"


def fmat(m) -> str:
    m = np.asarray(m, float)
    return "[" + ";".join(" ".join(repr(float(x)) for x in r) for r in m) + "]"


class Block:
    type = "?"
    nin = 1
    feedthrough = True

    def __init__(self, **p):
        self.p = p

    def init_state(self, B, h):
        return None

    def out(self, st, ins):  # ins: list of arrays (B,)
        raise NotImplementedError

    def update(self, st, ins, h):
        return st

    def params_mdl(self) -> list[tuple[str, str]]:
        return []

    def mdl_type(self) -> str:
        return self.type

    def emit(self, name: str, pos, port=None) -> str:
        x, y = pos
        lines = ["    Block {", f'      BlockType\t\t      {self.mdl_type()}', f'      Name\t\t      "{name}"']
        # v2.1: declare port counts explicitly. Without `Ports`, Simulink R2026b creates
        # the block with its default port count (MinMax: 1 input) before applying
        # `Inputs`, so lines to the extra ports are dropped ("invalid DstPort").
        nout = 0 if self.type == "Outport" else 1
        lines.append(f'      Ports\t\t      [{self.nin}, {nout}]' if nout else f'      Ports\t\t      [{self.nin}]')
        if port is not None:
            lines.append(f'      Port\t\t      "{port}"')
        for k, v in self.params_mdl():
            lines.append(f"      {k}\t\t      {v}")
        lines.append(f'      Position\t\t      [{x}, {y}, {x + 40}, {y + 30}]')
        lines.append("    }")
        return "\n".join(lines)


class Inport(Block):
    type = "Inport"; nin = 0

    def out(self, st, ins):
        raise RuntimeError("inports are driven externally")


class Outport(Block):
    type = "Outport"; nin = 1

    def out(self, st, ins):
        return ins[0]


class Constant(Block):
    type = "Constant"; nin = 0

    def out(self, st, ins):
        return np.full(self._B, float(self.p["value"]))

    def init_state(self, B, h):
        self._B = B

    def params_mdl(self):
        return [("Value", f'"{fnum(self.p["value"])}"')]


class Gain(Block):
    type = "Gain"

    def out(self, st, ins):
        return self.p["k"] * ins[0]

    def params_mdl(self):
        return [("Gain", f'"{fnum(self.p["k"])}"')]


class Sum(Block):
    type = "Sum"

    def __init__(self, signs="++"):
        super().__init__(signs=signs)
        self.nin = len(signs)

    def out(self, st, ins):
        r = 0.0
        for s, u in zip(self.p["signs"], ins):
            r = r + u if s == "+" else r - u
        return r

    def params_mdl(self):
        return [("IconShape", '"rectangular"'), ("Inputs", f'"{self.p["signs"]}"')]


class Product(Block):
    """ops: string of '*' and '/' ; division by |u|<eps is the caller's job to avoid (generator guards)."""
    type = "Product"

    def __init__(self, ops="**"):
        super().__init__(ops=ops)
        self.nin = len(ops)

    def out(self, st, ins):
        r = 1.0
        for o, u in zip(self.p["ops"], ins):
            r = r * u if o == "*" else r / u
        return r

    def params_mdl(self):
        return [("Inputs", f'"{self.p["ops"]}"')]


class Abs(Block):
    type = "Abs"

    def out(self, st, ins):
        return np.abs(ins[0])


class Integrator(Block):
    type = "Integrator"; feedthrough = False

    def init_state(self, B, h):
        return np.full(B, float(self.p.get("ic", 0.0)))

    def out(self, st, ins):
        return st

    def update(self, st, ins, h):
        return st + h * ins[0]

    def params_mdl(self):
        return [("ExternalReset", '"none"'), ("InitialConditionSource", '"internal"'),
                ("InitialCondition", f'"{fnum(self.p.get("ic", 0.0))}"')]


class TransferFcn(Block):
    """K/(tau s + 1)"""
    type = "TransferFcn"; feedthrough = False

    def init_state(self, B, h):
        return np.zeros(B)

    def out(self, st, ins):
        return self.p["K"] / self.p["tau"] * st

    def update(self, st, ins, h):
        return st + h * (-st / self.p["tau"] + ins[0])

    def params_mdl(self):
        return [("Numerator", f'"[{fnum(self.p["K"])}]"'), ("Denominator", f'"[{fnum(self.p["tau"])} 1]"')]


class UnitDelay(Block):
    type = "UnitDelay"; feedthrough = False

    def init_state(self, B, h):
        self._h = h
        return np.full(B, float(self.p.get("ic", 0.0)))

    def out(self, st, ins):
        return st

    def update(self, st, ins, h):
        return ins[0].copy()

    def params_mdl(self):
        return [("InitialCondition", f'"{fnum(self.p.get("ic", 0.0))}"'), ("SampleTime", f'"{fnum(self.p["h"])}"')]


class Delay(Block):
    """Transport delay of n steps (Simulink Delay block, DelayLength=n)."""
    type = "Delay"; feedthrough = False

    def init_state(self, B, h):
        return np.full((int(self.p["n"]), B), float(self.p.get("ic", 0.0)))

    def out(self, st, ins):
        return st[0]

    def update(self, st, ins, h):
        return np.vstack([st[1:], ins[0][None, :]])

    def params_mdl(self):
        return [("DelayLengthSource", '"Dialog"'), ("DelayLength", f'"{int(self.p["n"])}"'),
                ("InitialCondition", f'"{fnum(self.p.get("ic", 0.0))}"'), ("SampleTime", f'"{fnum(self.p["h"])}"')]


class Saturation(Block):
    type = "Saturate"

    def out(self, st, ins):
        return np.clip(ins[0], self.p["lo"], self.p["hi"])

    def mdl_type(self):
        return "Saturate"

    def params_mdl(self):
        return [("UpperLimit", f'"{fnum(self.p["hi"])}"'), ("LowerLimit", f'"{fnum(self.p["lo"])}"')]


class Lookup1D(Block):
    type = "Lookup"

    def out(self, st, ins):
        return np.interp(ins[0], self.p["x"], self.p["y"])  # clips = end values

    def params_mdl(self):
        return [("InputValues", f'"{farr(self.p["x"])}"'), ("Table", f'"{farr(self.p["y"])}"'),
                ("LookUpMeth", '"Interpolation-Use End Values"')]


class Lookup2D(Block):
    """inputs (row signal, column signal); Table[i,j] at RowIndex[i], ColumnIndex[j]; bilinear, end values clipped."""
    type = "Lookup2D"; nin = 2

    def out(self, st, ins):
        r, c = np.asarray(self.p["r"], float), np.asarray(self.p["c"], float)
        T = np.asarray(self.p["T"], float)
        u, v = np.clip(ins[0], r[0], r[-1]), np.clip(ins[1], c[0], c[-1])
        i = np.clip(np.searchsorted(r, u, side="right") - 1, 0, len(r) - 2)
        j = np.clip(np.searchsorted(c, v, side="right") - 1, 0, len(c) - 2)
        fr = (u - r[i]) / (r[i + 1] - r[i])
        fc = (v - c[j]) / (c[j + 1] - c[j])
        return ((1 - fr) * (1 - fc) * T[i, j] + fr * (1 - fc) * T[i + 1, j]
                + (1 - fr) * fc * T[i, j + 1] + fr * fc * T[i + 1, j + 1])

    def params_mdl(self):
        return [("RowIndex", f'"{farr(self.p["r"])}"'), ("ColumnIndex", f'"{farr(self.p["c"])}"'),
                ("Table", f'"{fmat(self.p["T"])}"'), ("LookUpMeth", '"Interpolation-Use End Values"')]


class MinMax(Block):
    type = "MinMax"

    def __init__(self, fn="min", n=2):
        super().__init__(fn=fn)
        self.nin = n

    def out(self, st, ins):
        f = np.minimum if self.p["fn"] == "min" else np.maximum
        r = ins[0]
        for u in ins[1:]:
            r = f(r, u)
        return r

    def params_mdl(self):
        return [("Function", f'"{self.p["fn"]}"'), ("Inputs", f'"{self.nin}"')]


class RelOp(Block):
    """in1 <op> in2 -> 1.0/0.0 (double)"""
    type = "RelationalOperator"; nin = 2
    _f = {">": np.greater, ">=": np.greater_equal, "<": np.less, "<=": np.less_equal}

    def out(self, st, ins):
        return self._f[self.p["op"]](ins[0], ins[1]).astype(float)

    def params_mdl(self):
        # v2.1: "double" is not a valid RelationalOperator output type in R2026b; the
        # model sets BooleanDataType off so the logical output is double (graph.to_mdl).
        return [("Operator", f'"{self.p["op"]}"')]


class Switch(Block):
    """inputs (u1, ctrl, u3): out = u1 if ctrl >= thr else u3"""
    type = "Switch"; nin = 3

    def out(self, st, ins):
        return np.where(ins[1] >= self.p.get("thr", 0.5), ins[0], ins[2])

    def params_mdl(self):
        return [("Criteria", '"u2 >= Threshold"'), ("Threshold", f'"{fnum(self.p.get("thr", 0.5))}"')]


class Signum(Block):
    type = "Signum"

    def out(self, st, ins):
        return np.sign(ins[0])


class Fcn(Block):
    """polynomial c0 + c1*u + c2*u^2 of a scalar input (Simulink Fcn block, Expr uses u[1])."""
    type = "Fcn"

    def out(self, st, ins):
        c0, c1, c2 = self.p.get("c0", 0.0), self.p.get("c1", 0.0), self.p.get("c2", 0.0)
        u = ins[0]
        return c0 + c1 * u + c2 * u * u

    def params_mdl(self):
        c0, c1, c2 = self.p.get("c0", 0.0), self.p.get("c1", 0.0), self.p.get("c2", 0.0)
        return [("Expr", f'"{c0!r}+{c1!r}*u[1]+{c2!r}*u[1]*u[1]"')]


class TransferFcn2(Block):
    """wn^2/(s^2+2 z wn s+wn^2); controllable canonical form, Euler (Simulink TransferFcn realization)."""
    type = "TransferFcn"; feedthrough = False

    def init_state(self, B, h):
        return np.zeros((2, B))

    def out(self, st, ins):
        return self.p["wn"] ** 2 * st[1]

    def update(self, st, ins, h):
        a1, a2 = 2 * self.p["zeta"] * self.p["wn"], self.p["wn"] ** 2
        x1, x2 = st
        return np.vstack([x1 + h * (-a1 * x1 - a2 * x2 + ins[0]), x2 + h * x1])

    def params_mdl(self):
        wn, z = self.p["wn"], self.p["zeta"]
        return [("Numerator", f'"[{wn ** 2!r}]"'), ("Denominator", f'"[1 {2 * z * wn!r} {wn ** 2!r}]"')]
