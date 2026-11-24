"""Spec templates on stored synthetic trajectories (research/laya_ft_plan.md §2.1), atomic predicates, roles and
temporal atomic margins.

Templates (y over the system outputs, windows from the 15-cell grid on [0, T]):
  T1 G[a,b](y < c)   T2 G[a,b](y > c)   T3 F[a,b](y > c)
  T4 G[a,b](y1 < c1) -> G[a2,b2](y2 < c2)   T5 G[a,b](y1 < c1) -> F[a2,b2](y2 > c2)
Roles (user's laya_labels.py): implication antecedent atoms = 'preserve', consequent and plain-spec atoms = 'violate'.
Atomic margin = robustness of the atom's temporal sub-formula, larger = condition better met, NOT re-oriented by role:
  G[a,b](y<c): min_t (c - y(t))   G[a,b](y>c): min_t (y(t) - c)   F[a,b](y>c): max_t (y(t) - c)
evaluated at t = 0 on the simulator grid (samples ceil(a/h) .. floor(b/h), as experiments/sf/stl_arch.py).
Thresholds: output quantiles so that the spec violation rate over the 300 runs lies in [5 %, 50 %] (strict rho < 0,
after rounding the constants to 3 significant digits); specs outside are discarded. Up to K = 4 distinct specs/system.
AT block (plan §2.1 / §1.1): exact AT template forms with AT signal roles are refused: G[0,b](speed < c) (AT1),
G[0,b](rpm < c) (AT2), G[0,b](rpm < c1) -> G[0,b2](speed < c2) (AT6a/b/c, AT6abc conjuncts). Output roles:
outport 1 = speed, 2 = rpm, 3 = gear (generator.py). The rule is applied to roles, not names, so synonyms are caught.
Robustness / margins are label targets only; they never enter a Laya input (questions.py renders spec text only).
"""
from __future__ import annotations

import hashlib
import re

import numpy as np

K_SPECS = 4
VIOL_RANGE = (0.05, 0.50)
OUT_ROLES = ("speed", "rpm", "gear")
AT_ROLE_FORMS = {("G0", "speed", "<"), ("G0", "rpm", "<"), (("G0", "rpm", "<"), ("G0", "speed", "<"))}


def grid_windows(T):
    out = []
    for k in (1, 2, 4, 8):
        w = T / k
        out += [(round(i * w, 6), round((i + 1) * w, 6)) for i in range(k)]
    return out


def _g3(x):
    return float(f"{x:.3g}")


def atom_text(op, a, b, name, rel, c):
    return f"{op}[{a:g},{b:g}] ({name} {rel} {c:g})"


def atom_margin(Y_out, h, op, a, b, rel, c):
    """Y_out: (n_runs, T+1) one output. Margin at t = 0 of op[a,b](y rel c)."""
    ia, ib = int(np.ceil(a / h - 1e-9)), int(np.floor(b / h + 1e-9))
    seg = Y_out[:, ia:ib + 1]
    pt = (c - seg) if rel == "<" else (seg - c)
    return pt.min(axis=1) if op == "G" else pt.max(axis=1)


def _role_form(atom):
    op, a, _b, oi, rel = atom["op"], atom["a"], atom["b"], atom["out"], atom["rel"]
    return (op + ("0" if a == 0 else "a"), OUT_ROLES[oi], rel)


def at_form_blocked(atoms):
    f = tuple(_role_form(x) for x in atoms)
    return (f[0] if len(f) == 1 else f) in AT_ROLE_FORMS


def spec_text(atoms, names):
    t = [atom_text(x["op"], x["a"], x["b"], names[x["out"]], x["rel"], x["c"]) for x in atoms]
    return t[0] if len(t) == 1 else f"({t[0]}) -> ({t[1]})"


def spec_template(text):
    """Plan §1.2 spec_template: numbers -> <c>, signal names -> <s1>, <s2> in order of first appearance."""
    s = re.sub(r"-?\d+(\.\d+)?([eE][-+]?\d+)?", "<c>", text)
    seen = {}
    def rep(m):
        w = m.group(0)
        if w in ("G", "F", "c"):
            return w
        seen.setdefault(w, f"<s{len(seen) + 1}>")
        return seen[w]
    return re.sub(r"(?<![<\w])[A-Za-z_]\w*", rep, s)


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


def spec_rho(margins, n_atoms):
    return margins[0] if n_atoms == 1 else np.maximum(-margins[0], margins[1])


def _ext(Y_out, h, op, a, b, rel):
    """Temporal statistic that the threshold acts on: G(y<c) <- max y; G(y>c) <- min y; F(y>c) <- max y."""
    ia, ib = int(np.ceil(a / h - 1e-9)), int(np.floor(b / h + 1e-9))
    seg = Y_out[:, ia:ib + 1]
    if op == "G":
        return seg.max(1) if rel == "<" else seg.min(1)
    return seg.max(1)


def _atom(rng, Y, h, W, op, rel, out=None, q=None):
    oi = int(rng.integers(Y.shape[1])) if out is None else out
    a, b = W[int(rng.integers(len(W)))]
    e = _ext(Y[:, oi], h, op, a, b, rel)
    return dict(op=op, a=a, b=b, out=oi, rel=rel, c=_g3(float(np.quantile(e, q)))), e


def draw_specs(Y, h, T, names, rng, k=K_SPECS, tries=200):
    """Y: (n_runs, n_out, T+1). Returns list of spec dicts with atoms, text, roles, violation rate."""
    W = grid_windows(T)
    specs, texts, n_blocked = [], set(), 0
    for _ in range(tries):
        if len(specs) >= k:
            break
        tpl = int(rng.integers(1, 6))
        v = rng.uniform(0.1, 0.4)                       # target violation rate
        if tpl in (1, 2, 3):
            op, rel = {1: ("G", "<"), 2: ("G", ">"), 3: ("F", ">")}[tpl]
            # violated if: G(y<c): max y >= c -> c = q(1-v); G(y>c): min y <= c -> q(v); F(y>c): max y <= c -> q(v)
            atoms = [_atom(rng, Y, h, W, op, rel, q=(1 - v) if (op, rel) == ("G", "<") else v)[0]]
        else:
            hold = rng.uniform(0.5, 0.9)                # antecedent G(y1<c1) holds in ~hold of the runs
            A, _ = _atom(rng, Y, h, W, "G", "<", q=hold)
            op2, rel2 = ("G", "<") if tpl == 4 else ("F", ">")
            oi2 = int(rng.integers(Y.shape[1]))
            a2, b2 = W[int(rng.integers(len(W)))]
            mA = atom_margin(Y[:, A["out"]], h, "G", A["a"], A["b"], "<", A["c"])
            e2 = _ext(Y[:, oi2], h, op2, a2, b2, rel2)[mA > 0]
            if e2.size < 10:
                continue
            qv = min(0.99, v / max(hold, 1e-9))           # consequent failure rate among antecedent-holding runs
            c2 = _g3(float(np.quantile(e2, (1 - qv) if op2 == "G" else qv)))
            atoms = [A, dict(op=op2, a=a2, b=b2, out=oi2, rel=rel2, c=c2)]
        if at_form_blocked(atoms):
            n_blocked += 1
            continue
        text = spec_text(atoms, names)
        if text in texts:
            continue
        m = [atom_margin(Y[:, x["out"]], h, x["op"], x["a"], x["b"], x["rel"], x["c"]) for x in atoms]
        rate = float((spec_rho(m, len(atoms)) < 0).mean())
        if not (VIOL_RANGE[0] <= rate <= VIOL_RANGE[1]):
            continue
        roles = ["violate"] if len(atoms) == 1 else ["preserve", "violate"]
        preds = [dict(predicate=f"p{i}", text=atom_text(x["op"], x["a"], x["b"], names[x["out"]], x["rel"], x["c"]),
                      role=r, output=names[x["out"]], output_role=OUT_ROLES[x["out"]], **x)
                 for i, (x, r) in enumerate(zip(atoms, roles))]
        specs.append(dict(spec=f"S{len(specs)}", template=f"T{tpl}", stl=text, violation_rate=rate,
                          spec_sha256=sha(text), spec_template_sha256=sha(spec_template(text)), predicates=preds,
                          margins=m))
        texts.add(text)
    return specs, n_blocked
