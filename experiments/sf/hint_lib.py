"""v2 hint-feature library: input signals, generic TEMPLATE hint functions, slot options + ground truth for the
Laya fill-in step, loading/validation of LLM-generated feature modules, and the per-candidate feature matrix.

Every hint feature is a function of the CANDIDATE INPUT SIGNAL ONLY (the same pchip input table the simulator gets);
no simulation output, robustness value or verdict is ever an input to a hint function, a prompt or a Laya question.

Signal convention passed to every feature function:  sig = {"t": (n,) seconds, "T": horizon,
  "<input name>": (n,) physical values for every root input (AT: throttle [0,100], brake [0,325];
  CC: throttle [0,1], brake [0,1]), "cp": {name: {"times": (k,), "values": (k,)}} control points}.
"""
from __future__ import annotations

import ast
import importlib.util
import json
import re
import time
from pathlib import Path

import numpy as np

from . import arch, contam

# Environment compatibility (deviation 4, protocol v2-final §14): numpy >= 2.4 (PC) removed np.trapz, which some stored
# gpt-5-mini functions call; the box (validation) numpy still has it. Alias to the numerically identical np.trapezoid.
if not hasattr(np, "trapz") and hasattr(np, "trapezoid"):
    np.trapz = np.trapezoid

ROOT = Path(__file__).resolve().parents[2]
SLOT_SEED = 20261121          # option shuffling / distractor seed (protocol v2 §5), fixed before any run


# ------------------------------------------------------------------ signals
def _sig_list(spec: str) -> list:
    """Root-input list (name, lo, hi, k); names neutralised for renamed contamination variants (protocol §15)."""
    sl = arch.MODELS_I1[arch.SPECS[spec]["model"]]["signals"]
    return [(contam.io_name(n), lo, hi, k) for n, lo, hi, k in sl] if contam.is_renamed(spec) else list(sl)


def signals(spec: str, u) -> dict:
    tab = arch.input_table(spec, u)
    m = arch.MODELS_I1[arch.SPECS[spec]["model"]]
    ren = contam.io_name if contam.is_renamed(spec) else (lambda n: n)
    sig = {"t": tab[:, 0], "T": float(m["T"]), "cp": {}, "range": {n: (float(lo), float(hi)) for n, lo, hi, _k in _sig_list(spec)}}
    for j, cp in enumerate(arch.control_points(spec, u)):
        sig[ren(cp["name"])] = tab[:, j + 1]
        sig["cp"][ren(cp["name"])] = {"times": np.asarray(cp["times"]), "values": np.asarray(cp["values"])}
    return sig


def input_names(spec: str) -> list[str]:
    return [s[0] for s in _sig_list(spec)]


def input_range(spec: str, name: str) -> tuple[float, float]:
    for n, lo, hi, _k in _sig_list(spec):
        if n == name:
            return float(lo), float(hi)
    raise KeyError(name)


# ------------------------------------------------------------------ spec text (mechanical, same rule for every spec)
SPEC_WINDOW_RE = re.compile(r"[GF]\[\s*([0-9.]+)\s*,\s*([0-9.]+)\s*\]")


def outer_window(spec: str) -> tuple[float, float]:
    """Ground-truth window = the interval of the FIRST (outermost) temporal operator in the spec formula."""
    m = SPEC_WINDOW_RE.search(arch.SPECS[spec]["stl"])
    return float(m.group(1)), float(m.group(2))


def spec_windows(spec: str) -> list[tuple[float, float]]:
    """GT windows = every temporal-operator interval in the spec formula of length >= 1 s (order of appearance)."""
    out = []
    for m in SPEC_WINDOW_RE.finditer(arch.SPECS[spec]["stl"]):
        w = (float(m.group(1)), float(m.group(2)))
        if w[1] - w[0] >= 1.0 and w not in out:
            out.append(w)
    return out


def spec_text(spec: str) -> str:
    s = arch.SPECS[spec]
    m = arch.MODELS_I1[s["model"]]
    a, b = outer_window(spec)
    ins = "; ".join(f"{n} in [{lo:g}, {hi:g}] given by {k} control points equally spaced on [0, {m['T']:g}] s, "
                    f"pchip-interpolated" for n, lo, hi, k in _sig_list(spec))
    outs = contam.OUTPUTS_TEXT if contam.is_renamed(spec) else m["outputs"]
    return (f"Requirement (STL, discrete time 0.01 s): {s['stl']}. Outer time window [{a:g}, {b:g}] s. "
            f"The requirement is VIOLATED (falsified) when its robustness is negative. "
            f"Model outputs: {outs}. Inputs: {ins}. Simulation horizon {m['T']:g} s.")


# ------------------------------------------------------------------ generic templates (protocol v2 §5.1)
def _mask(sig, W):
    t = sig["t"]
    return (t >= W[0]) & (t <= W[1])


def _dt(sig):
    return float(sig["t"][1] - sig["t"][0])


def t_first_cross(sig, X, theta, W):
    m = _mask(sig, W); x = sig[X][m]; t = sig["t"][m]
    idx = np.nonzero(x >= theta)[0]
    return float(t[idx[0]] - W[0]) if idx.size else float(W[1] - W[0])


def t_integral(sig, X, W):
    m = _mask(sig, W)
    return float(np.sum(sig[X][m]) * _dt(sig))


def t_time_above(sig, X, theta, W):
    m = _mask(sig, W)
    return float(np.sum(sig[X][m] > theta) * _dt(sig))


def t_max(sig, X, W):
    return float(np.max(sig[X][_mask(sig, W)]))


def t_min(sig, X, W):
    return float(np.min(sig[X][_mask(sig, W)]))


def t_n_crossings(sig, X, theta, W):
    s = np.sign(sig[X][_mask(sig, W)] - theta)
    s = s[s != 0]
    return float(np.sum(s[1:] != s[:-1])) if s.size > 1 else 0.0


def t_max_rate(sig, X, W):
    m = _mask(sig, W)
    return float(np.max(np.abs(np.diff(sig[X][m]))) / _dt(sig)) if m.sum() > 1 else 0.0


def t_longest_above(sig, X, theta, W):
    a = (sig[X][_mask(sig, W)] > theta).astype(int)
    best = cur = 0
    for v in a:
        cur = cur + 1 if v else 0
        best = max(best, cur)
    return float(best * _dt(sig))


def t_time_at_max(sig, X, W):
    lo, hi = sig["range"][X]
    return float(np.sum(sig[X][_mask(sig, W)] >= hi - 0.02 * (hi - lo)) * _dt(sig))


def t_time_at_min(sig, X, W):
    lo, hi = sig["range"][X]
    return float(np.sum(sig[X][_mask(sig, W)] <= lo + 0.02 * (hi - lo)) * _dt(sig))


TEMPLATES = {
    "first_cross_time": (t_first_cross, ("X", "theta", "W"), "time from the window start until input {X} first reaches {theta} within {W} s"),
    "integral": (t_integral, ("X", "W"), "cumulative amount (time integral) of input {X} over {W} s"),
    "time_above": (t_time_above, ("X", "theta", "W"), "total time input {X} stays above {theta} within {W} s"),
    "max_value": (t_max, ("X", "W"), "maximum of input {X} within {W} s"),
    "min_value": (t_min, ("X", "W"), "minimum of input {X} within {W} s"),
    "n_crossings": (t_n_crossings, ("X", "theta", "W"), "number of times input {X} crosses level {theta} within {W} s"),
    "max_rate": (t_max_rate, ("X", "W"), "largest rate of change |d{X}/dt| within {W} s"),
    "longest_above": (t_longest_above, ("X", "theta", "W"), "longest continuous time input {X} stays above {theta} within {W} s"),
    "time_at_max": (t_time_at_max, ("X", "W"), "time input {X} stays at its upper saturation limit within {W} s"),
    "time_at_min": (t_time_at_min, ("X", "W"), "time input {X} stays at its lower saturation limit within {W} s"),
}
TEMPLATE_GENERIC_TEXT = {
    "first_cross_time": "time until a signal X first reaches a level theta within a time window W",
    "integral": "cumulative amount of a signal X over a time window W",
    "time_above": "total time a signal X stays above a level theta within a time window W",
    "max_value": "maximum of a signal X within a time window W",
    "min_value": "minimum of a signal X within a time window W",
    "n_crossings": "number of times a signal X crosses a level theta within a time window W",
    "max_rate": "largest rate of change of a signal X within a time window W",
    "longest_above": "longest continuous time a signal X stays above a level theta within a time window W",
    "time_at_max": "time a signal X stays at its upper saturation limit within a time window W",
    "time_at_min": "time a signal X stays at its lower saturation limit within a time window W",
}


# ------------------------------------------------------------------ slot options + ground truth (protocol v2 §5.2)
def _context_numbers(ctx: str) -> list[float]:
    nums = set()
    for tok in re.findall(r"(?<![A-Za-z_])-?\d+(?:\.\d+)?(?:e[+-]?\d+)?", ctx):
        try:
            nums.add(float(tok))
        except ValueError:
            pass
    return sorted(nums)


def _ctx_lines_systems(ctx: str):
    """Yield (system_path, block_lines, line_lines) from code_context text."""
    cur, blocks, lines, mode = None, [], [], "b"
    for ln in ctx.splitlines():
        if ln.startswith("SYSTEM "):
            if cur is not None:
                yield cur, blocks, lines
            cur, blocks, lines, mode = ln[7:], [], [], "b"
        elif ln.startswith("STATEFLOW") or ln.startswith("MODEL WORKSPACE"):
            if cur is not None:
                yield cur, blocks, lines
            cur = None
        elif cur is not None:
            if ln.strip() == "lines:":
                mode = "l"
            elif mode == "b":
                blocks.append(ln.strip())
            else:
                lines.append(ln.strip())
    if cur is not None:
        yield cur, blocks, lines


def theta_ground_truth(ctx: str, X: str) -> list[float]:
    """GT thresholds for input X = breakpoints (RowIndex / InputValues / BreakpointsForDimension1) of every lookup-table
    block whose input line comes DIRECTLY from an Inport block named X (case-insensitive), in any subsystem.
    Generic, mechanical; documented in protocol v2 §5.2 (approximation: no tracing through other blocks)."""
    out = set()
    for _path, blocks, lines in _ctx_lines_systems(ctx):
        inports = {re.match(r"\[Inport\] (.*?)( \||$)", b).group(1).strip() for b in blocks if b.startswith("[Inport]")}
        if not any(p.lower() == X.lower() for p in inports):
            continue
        name_x = [p for p in inports if p.lower() == X.lower()][0]
        dst = []
        for ln in lines:
            m = re.match(r"(.*?):\d+ -> (.*)$", ln)
            if m and m.group(1).strip() == name_x:
                for d in m.group(2).split(","):
                    dm = re.match(r"\s*(.*?):(\d+)\s*$", d)
                    if dm and dm.group(2) == "1":
                        dst.append(dm.group(1).strip())
        for b in blocks:
            bm = re.match(r"\[(Lookup[^\]]*)\] (.*?) \| (.*)$", b)
            if bm and bm.group(2).strip() in dst:
                for key in ("RowIndex", "InputValues", "BreakpointsForDimension1"):
                    km = re.search(key + r"=[^\[,]*\[[^\]]*?:?\s*([-0-9.e+ ]+)\]", bm.group(3))
                    if km:
                        out.update(float(v) for v in km.group(1).split())
    return sorted(out)


def slot_options(spec: str, ctx: str, template: str, X: str | None = None):
    """Options for each slot of one template instance, with the ground-truth set and chance level.
    X:  options = every root input (GT) + up to 3 other port names from the code (distractors, not inputs).
    theta (needs X): exactly one GT value (seeded pick among GT breakpoints within X's open range, if any) +
        up to 2 code constants within the range that are not GT + random non-code values in the range, 6 in total.
        If X has no GT breakpoint, all options are distractors-by-definition and theta accuracy is reported N/A.
    W:  exactly one GT window (outer window of the spec formula) + 4 generic distractors."""
    rng = np.random.default_rng([SLOT_SEED, sum(map(ord, spec + template + (X or "")))])
    out = {}
    ins = input_names(spec)
    if X is None:
        ports = re.findall(r"\[(?:Inport|Outport)\] (.*?)(?: \||$)", ctx, flags=re.M)
        others = [p.strip() for p in dict.fromkeys(ports) if p.strip().lower() not in {i.lower() for i in ins}]
        dis = list(rng.choice(others, size=min(3, len(others)), replace=False)) if others else []
        opts = ins + [str(d) for d in dis]
        opts = [opts[i] for i in rng.permutation(len(opts))]
        out["X"] = dict(options=opts, gt=ins, chance=len(ins) / len(opts))
        a, b = outer_window(spec)
        T = arch.MODELS_I1[arch.SPECS[spec]["model"]]["T"]
        gtw = spec_windows(spec)
        cands = list(gtw) + [(0.0, T), (0.0, T / 2), (T / 2, T), (a, (a + b) / 2), ((a + b) / 2, b), (0.0, T / 4)]
        ws = []
        for w in cands:
            w = (float(w[0]), float(w[1]))
            if w not in ws:
                ws.append(w)
        ws = ws[:max(5, len(gtw) + 2)]
        ws = [ws[i] for i in rng.permutation(len(ws))]
        out["W"] = dict(options=[list(w) for w in ws], gt=[list(w) for w in gtw],
                        chance=sum(list(w) in [list(g) for g in gtw] for w in ws) / len(ws))
    else:
        lo, hi = input_range(spec, X)
        gt_all = [v for v in theta_ground_truth(ctx, X) if lo < v < hi]
        code_nums = [v for v in _context_numbers(ctx) if lo < v < hi and v not in gt_all]
        opts, gt = [], []
        if gt_all:
            g = float(rng.choice(gt_all)); opts.append(g); gt = [g]
        if code_nums:
            opts += [float(v) for v in rng.choice(code_nums, size=min(2, len(code_nums)), replace=False)]
        allc = set(_context_numbers(ctx))
        while len(opts) < 6:
            v = float(np.round(lo + rng.uniform(0.05, 0.95) * (hi - lo), 2 if hi - lo <= 2 else 1))
            if v not in allc and v not in opts:
                opts.append(v)
        opts = [opts[i] for i in rng.permutation(len(opts))]
        out["theta"] = dict(options=opts, gt=gt, chance=(1 / len(opts)) if gt else None)
    return out


def template_instance(template: str, X: str, theta, W) -> dict:
    fn, slots, desc = TEMPLATES[template]
    kw = {"X": X, "W": tuple(W)}
    if "theta" in slots:
        kw["theta"] = float(theta)
    d = desc.format(X=X, theta=(f"{theta:g}" if theta is not None else ""), W=f"[{W[0]:g}, {W[1]:g}]")
    name = f"tpl_{template}_{X}" + (f"_{theta:g}" if "theta" in slots else "") + f"_{W[0]:g}_{W[1]:g}"
    return dict(name=name, fn=(lambda sig, _fn=fn, _kw=kw: _fn(sig, **_kw)), description=d, source="template",
                template=template, slots={k: (list(v) if isinstance(v, tuple) else v) for k, v in kw.items()})


# ------------------------------------------------------------------ generated modules
ALLOWED_IMPORTS = {"numpy", "math"}


def check_module_source(src: str) -> list[str]:
    """Static checks on LLM-written code: only numpy/math imports, no file/OS/eval/exec/dunder access."""
    errs = []
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        return [f"syntax: {e}"]
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            errs += [f"import {a.name}" for a in n.names if a.name.split(".")[0] not in ALLOWED_IMPORTS]
        elif isinstance(n, ast.ImportFrom):
            if (n.module or "").split(".")[0] not in ALLOWED_IMPORTS:
                errs.append(f"from {n.module} import")
        elif isinstance(n, ast.Name) and n.id in {"open", "eval", "exec", "compile", "__import__", "globals", "locals",
                                                    "getattr", "setattr", "input", "breakpoint"}:
            errs.append(f"forbidden name {n.id}")
        elif isinstance(n, ast.Attribute) and n.attr.startswith("__"):
            errs.append(f"dunder attribute {n.attr}")
    return errs


def load_module(path: Path) -> list[dict]:
    src = Path(path).read_text(encoding="utf-8")
    errs = check_module_source(src)
    if errs:
        raise ValueError(f"{path}: static check failed: {errs}")
    spec = importlib.util.spec_from_file_location(Path(path).stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    feats = []
    for f in mod.FEATURES:
        feats.append(dict(name=f["name"], fn=f["fn"], description=f.get("description", ""), source=Path(path).parent.name))
    return feats


def validate(feats: list[dict], spec: str, U: np.ndarray, max_ms: float = 20.0) -> tuple[list[dict], list[dict]]:
    """Keep features that are deterministic (two passes identical), finite on every row, fast (mean <= max_ms per
    call) and non-constant over U. Returns (kept, report)."""
    sigs = [signals(spec, u) for u in U]
    kept, rep = [], []
    for f in feats:
        r = dict(name=f["name"], source=f.get("source"))
        try:
            t0 = time.perf_counter()
            v1 = np.array([float(f["fn"](s)) for s in sigs])
            ms = (time.perf_counter() - t0) / len(sigs) * 1e3
            v2 = np.array([float(f["fn"](s)) for s in sigs])
            r.update(ms_per_call=round(ms, 3), finite=bool(np.all(np.isfinite(v1))),
                     deterministic=bool(np.array_equal(v1, v2, equal_nan=True)), std=float(np.nanstd(v1)))
            r["ok"] = r["finite"] and r["deterministic"] and ms <= max_ms and r["std"] > 1e-12
        except Exception as e:  # noqa: BLE001
            r.update(ok=False, error=f"{type(e).__name__}: {e}"[:300])
        rep.append(r)
        if r["ok"]:
            kept.append(f)
    return kept, rep


def feature_matrix(feats: list[dict], spec: str, U: np.ndarray) -> np.ndarray:
    if not feats:
        return np.zeros((len(U), 0))
    out = np.empty((len(U), len(feats)))
    for i, u in enumerate(U):
        s = signals(spec, u)
        out[i] = [float(f["fn"](s)) for f in feats]
    return out


# ------------------------------------------------------------------ assembling per-spec libraries
import os  # noqa: E402
HINT_DIR = Path(os.environ.get("SF_HINT_DIR", ROOT / "results" / "hint_functions"))
LAYA_DIR = Path(os.environ.get("SF_LAYA_DIR", ROOT / "results" / "laya_v2"))


def generated(spec: str, variant: str) -> list[dict]:
    """variant in {'code', 'spec'}; only validated functions (validation.json written at generation time)."""
    p = HINT_DIR / variant / f"{spec}.py"
    feats = load_module(p)
    val = json.loads((HINT_DIR / variant / f"{spec}.validation.json").read_text())
    ok = {r["name"] for r in val["report"] if r["ok"]}
    return [f for f in feats if f["name"] in ok]


def filled_templates(spec: str, kind: str = "fill") -> list[dict]:
    d = json.loads((LAYA_DIR / f"{spec}.{kind}.json").read_text())
    out = []
    for inst in d["instances"]:
        if inst.get("computable", True):
            out.append(template_instance(inst["template"], inst["X"], inst.get("theta"), inst["W"]))
    return out


def menu(spec: str) -> list[dict]:
    """Merged menu (protocol v2 §5.3): generated code-reading functions + Laya-filled templates, fixed order."""
    return generated(spec, "code") + filled_templates(spec)


def menu_importance(spec: str, kind: str = "importance") -> dict:
    return json.loads((LAYA_DIR / f"{spec}.{kind}.json").read_text())


def make_random_fill(spec: str, ctx: str) -> dict:
    """Ablation 'importance prior only': every blank filled with a uniformly random option of the SAME option sets
    Laya sees (rng SLOT_SEED+1); no Laya involved. Non-input X -> not computable (dropped), like Laya's fill."""
    rng = np.random.default_rng([SLOT_SEED + 1, sum(map(ord, spec))])
    inst = []
    for tname, (_fn, slots, _d) in TEMPLATES.items():
        so = slot_options(spec, ctx, tname)
        X = so["X"]["options"][rng.integers(len(so["X"]["options"]))]
        W = so["W"]["options"][rng.integers(len(so["W"]["options"]))]
        rec = dict(template=tname, X=X, W=W, computable=X in input_names(spec))
        if "theta" in slots:
            if rec["computable"]:
                th = slot_options(spec, ctx, tname, X=X)["theta"]["options"]
                rec["theta"] = th[rng.integers(len(th))]
            else:
                rec["theta"] = None
        inst.append(rec)
    d = dict(spec=spec, kind="fill_random", seed=[SLOT_SEED + 1, "sum(ord(spec))"], instances=inst)
    (LAYA_DIR / f"{spec}.fill_random.json").write_text(json.dumps(d, indent=1))
    return d
