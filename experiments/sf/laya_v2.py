"""Step B (protocol v2 §5): Laya once per spec -- (1) fill-in-the-blank of generic template hint functions,
(2) per-spec importance/direction rating of the merged menu. Runs in the Laya venv (/workspace/.venv-laya).

Fixes of the v1 design (laya_hints.py): no per-candidate query (Laya never sees a candidate input; it only rates
FUNCTIONS once per spec); no truncation (the full code_context is split into sections that fit Laya's 1024-token
checkpoint context together with the spec header and the questions; every call's usage is checked and a section that
was truncated is split again); the exact spec formula, window and requirement text are in every question.
Per-section option probabilities are averaged (equal weight per section) to get the per-spec answer.

State of every call = "REQUIREMENT: <spec_text>\nCODE SECTION i/n:\n<section>". Laya never receives a robustness
value, a simulation output, a verdict, a candidate input or a pilot result.

  python -m experiments.sf.laya_v2 --spec AT1 --phase fill        (needs nothing but the model + spec)
  python -m experiments.sf.laya_v2 --spec AT1 --phase importance  (needs results/hint_functions/code/AT1.* and AT1.fill.json)
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from . import arch, code_context, hint_lib as H

MAX_LEN = 1024                    # the checkpoint's trained context (agent cfg max_len); not extended
CHUNK_CHARS = 1400                # initial section size; re-split on truncation


def _ctx(spec):
    # contamination variants (protocol §15): renamed specs get the neutrally renamed context; others unchanged
    from . import contam
    return contam.context(spec)


def sections(ctx: str, max_chars: int) -> list[str]:
    out, cur = [], ""
    for ln in ctx.splitlines(keepends=True):
        while len(ln) > max_chars:                      # very long line (big table): hard split
            if cur:
                out.append(cur); cur = ""
            out.append(ln[:max_chars]); ln = ln[max_chars:]
        if len(cur) + len(ln) > max_chars and cur:
            out.append(cur); cur = ""
        cur += ln
    if cur:
        out.append(cur)
    return out


class Asker:
    def __init__(self, spec, log_path: Path):
        from laya.router import Router
        import laya
        self.r, self.spec = Router(), spec
        self.laya_version = getattr(laya, "__version__", None)
        self.ctx = _ctx(spec)
        self.header = f"REQUIREMENT: {H.spec_text(spec)}\n"
        self.log = log_path.open("a")
        self.calls, self.tokens, self.wall = 0, 0, 0.0

    def _call(self, state, qs, tag):
        t0 = time.time()
        o = self.r.predict(state, qs, model="multilingual")
        dt = time.time() - t0
        u = o.get("usage", {})
        self.calls += 1; self.tokens += int(u.get("input_tokens", 0)); self.wall += dt
        return o, u, dt

    def ask(self, qs: dict, tag: str) -> dict:
        """Ask every question over every code section (re-splitting truncated sections); return mean probabilities."""
        todo = sections(self.ctx, CHUNK_CHARS)
        per_q = {k: [] for k in qs}
        n_sec, idx = 0, 0
        while todo:
            sec = todo.pop(0)
            state = self.header + f"CODE SECTION:\n{sec}"
            o, u, dt = self._call(state, qs, tag)
            if u.get("truncated") or u.get("state_tokens_dropped", 0) > 0 or u.get("truncated_questions"):
                if len(sec) < 200:
                    raise RuntimeError(f"cannot fit section even at {len(sec)} chars: usage={u}")
                h = len(sec) // 2
                cut = sec.rfind("\n", 0, h) + 1 or h
                todo[0:0] = [sec[:cut], sec[cut:]]
                self.log.write(json.dumps(dict(tag=tag, event="resplit", chars=len(sec), usage=u)) + "\n")
                continue
            idx += 1; n_sec += 1
            probs = {k: o["answers"][k]["probabilities"] for k in qs}
            for k in qs:
                per_q[k].append(probs[k])
            self.log.write(json.dumps(dict(tag=tag, section=idx, section_chars=len(sec), usage=u,
                                           latency_s=round(dt, 3), probabilities=probs)) + "\n")
        self.log.flush()
        out = {}
        for k, lst in per_q.items():
            keys = list(qs[k]["criteria"])
            out[k] = {kk: float(np.mean([p.get(kk, 0.0) for p in lst])) for kk in keys}
        return out, n_sec


def _fmt_theta(v):
    return f"{v:g}"


def _fmt_w(w):
    return f"[{w[0]:g}, {w[1]:g}] s"


def phase_fill(spec: str, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    A = Asker(spec, out / f"{spec}.calls.jsonl")
    ctx = A.ctx
    req = arch.SPECS[spec]["stl"]
    a, b = H.outer_window(spec)
    q1, opt1 = {}, {}
    for tname in H.TEMPLATES:
        so = H.slot_options(spec, ctx, tname)
        opt1[tname] = so
        q1[f"{tname}.X"] = {"type": "choice",
                            "instructions": (f"Generic hint function: '{H.TEMPLATE_GENERIC_TEXT[tname]}'. Goal: find inputs "
                                             f"that violate the requirement {req} (window [{a:g}, {b:g}] s). Which signal "
                                             f"of this model should X be? X must be an input the tester controls."),
                            "criteria": {o: f"signal {o}" for o in so["X"]["options"]}}
        q1[f"{tname}.W"] = {"type": "choice",
                            "instructions": (f"Generic hint function: '{H.TEMPLATE_GENERIC_TEXT[tname]}'. Goal: violate "
                                             f"the requirement {req}. Which time window W should it use?"),
                            "criteria": {_fmt_w(w): f"window {_fmt_w(w)}" for w in so["W"]["options"]}}
    ans1, nsec1 = A.ask(q1, "fill.XW")
    picks = {}
    for tname, so in opt1.items():
        px = ans1[f"{tname}.X"]; pw = ans1[f"{tname}.W"]
        X = max(px, key=px.get)
        wkey = max(pw, key=pw.get)
        W = [w for w in so["W"]["options"] if _fmt_w(w) == wkey][0]
        picks[tname] = dict(X=X, W=W, p_X=px, p_W=pw)
    q2, opt2 = {}, {}
    for tname, (fn, slots, _d) in H.TEMPLATES.items():
        X = picks[tname]["X"]
        if "theta" not in slots or X not in H.input_names(spec):
            continue
        so = H.slot_options(spec, ctx, tname, X=X)
        opt2[tname] = so
        q2[f"{tname}.theta"] = {"type": "choice",
                                "instructions": (f"Generic hint function: '{H.TEMPLATE_GENERIC_TEXT[tname]}' with X = {X}. "
                                                 f"Goal: violate the requirement {req}. Which level theta of {X} "
                                                 f"matters in this model's code?"),
                                "criteria": {_fmt_theta(v): f"level {_fmt_theta(v)}" for v in so["theta"]["options"]}}
    ans2, nsec2 = A.ask(q2, "fill.theta") if q2 else ({}, 0)
    inst, acc = [], []
    for tname, (fn, slots, _d) in H.TEMPLATES.items():
        pk = picks[tname]
        so = opt1[tname]
        computable = pk["X"] in H.input_names(spec)
        rec = dict(template=tname, X=pk["X"], W=pk["W"], computable=computable, p_X=pk["p_X"], p_W=pk["p_W"],
                   options_X=so["X"]["options"], options_W=so["W"]["options"])
        acc.append(dict(template=tname, slot="X", picked=pk["X"], gt=so["X"]["gt"], correct=pk["X"] in so["X"]["gt"],
                        chance=so["X"]["chance"], n_options=len(so["X"]["options"])))
        acc.append(dict(template=tname, slot="W", picked=pk["W"], gt=so["W"]["gt"], correct=pk["W"] in so["W"]["gt"],
                        chance=so["W"]["chance"], n_options=len(so["W"]["options"])))
        if "theta" in slots:
            if tname in opt2:
                pt = ans2[f"{tname}.theta"]
                tk = max(pt, key=pt.get)
                th = [v for v in opt2[tname]["theta"]["options"] if _fmt_theta(v) == tk][0]
                g = opt2[tname]["theta"]["gt"]
                rec.update(theta=th, p_theta=pt, options_theta=opt2[tname]["theta"]["options"], gt_theta=g)
                acc.append(dict(template=tname, slot="theta", X=pk["X"], picked=th, gt=g,
                                correct=(th in g) if g else None, chance=opt2[tname]["theta"]["chance"],
                                n_options=len(opt2[tname]["theta"]["options"])))
            else:
                rec.update(theta=None, computable=False)
        inst.append(rec)
    res = dict(spec=spec, phase="fill", slot_seed=H.SLOT_SEED, laya_version=A.laya_version, router_model="multilingual",
               max_len=MAX_LEN, sections_XW=nsec1, sections_theta=nsec2, calls=A.calls, input_tokens=A.tokens,
               wall_s=round(A.wall, 1), questions_XW=q1, questions_theta=q2, instances=inst, accuracy=acc,
               inputs_used="code_context + spec text only (no candidate, no simulation, no robustness)")
    (out / f"{spec}.fill.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(dict(spec=spec, calls=A.calls, tokens=A.tokens, wall_s=round(A.wall, 1),
                          acc={s: [r["correct"] for r in acc if r["slot"] == s] for s in ("X", "theta", "W")})))


def phase_importance(spec: str, out: Path, kind: str = "importance"):
    A = Asker(spec, out / f"{spec}.calls.jsonl")
    req = arch.SPECS[spec]["stl"]
    a, b = H.outer_window(spec)
    if kind == "importance":
        feats = H.menu(spec)
    else:                                   # ablation: Laya importance over RANDOMLY filled templates
        H.make_random_fill(spec, A.ctx)
        feats = H.filled_templates(spec, kind="fill_random")
    qs = {}
    for k, f in enumerate(feats):
        desc = f["description"][:300]
        qs[f"f{k}.imp"] = {"type": "choice",
                           "instructions": (f"Candidate-input feature: '{desc}'. To find inputs that violate the requirement "
                                            f"{req} (window [{a:g}, {b:g}] s, violated when robustness < 0), how "
                                            f"important is this feature?"),
                           "criteria": {"essential": "it largely decides whether the requirement is violated",
                                        "useful": "it has some influence on violating the requirement",
                                        "irrelevant": "it has no influence on violating the requirement"}}
        qs[f"f{k}.dir"] = {"type": "choice",
                           "instructions": (f"Candidate-input feature: '{desc}'. Requirement {req} (window "
                                            f"[{a:g}, {b:g}] s). Do LARGER values of this feature make a violation "
                                            f"more or less likely?"),
                           "criteria": {"more_likely": "larger values make a violation more likely",
                                        "less_likely": "larger values make a violation less likely",
                                        "no_effect": "the value does not change the chance of a violation"}}
    ans, nsec = A.ask(qs, "importance")
    rows = []
    for k, f in enumerate(feats):
        pi, pd = ans[f"f{k}.imp"], ans[f"f{k}.dir"]
        rows.append(dict(index=k, name=f["name"], source=f["source"], description=f["description"],
                         p_imp=pi, p_dir=pd, importance=pi["essential"] + 0.5 * pi["useful"],
                         direction=pd["more_likely"] - pd["less_likely"]))
    res = dict(spec=spec, phase="importance", laya_version=A.laya_version, router_model="multilingual", max_len=MAX_LEN,
               sections=nsec, calls=A.calls, input_tokens=A.tokens, wall_s=round(A.wall, 1), n_features=len(feats),
               features=rows, questions=qs,
               inputs_used="code_context + spec text + feature descriptions only (no candidate, no simulation, no robustness)")
    (out / f"{spec}.{kind}.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(dict(spec=spec, calls=A.calls, wall_s=round(A.wall, 1),
                          importance=[round(r["importance"], 3) for r in rows])))


# ------------------------------------------------------------------ O5 direction question (protocol §17; exploratory)
SIGN_T = {"integral": 1, "time_above": 1, "max_value": 1, "min_value": 1, "longest_above": 1, "time_at_max": 1,
          "first_cross_time": -1, "time_at_min": -1, "n_crossings": None, "max_rate": None}


def direction_gt(spec, template, X, W):
    """Protocol §17 ground truth from code semantics (AT6-type specs only). -> 'decreases'/'increases'/'unrelated'/None."""
    from . import contam
    st = SIGN_T[template]
    if st is None:
        return None
    base = arch.SPECS[spec].get("base", spec)
    tv = {"AT6b": 8.0, "AT6c": 20.0}[base]
    rev = {v: k for k, v in contam.IO_MAP.items()}
    name = rev.get(X, X)
    sgn = {"throttle": -1, "brake": 1}.get(name)
    if sgn is None:
        return None
    if W[0] < tv:
        sxw = sgn
    elif W[1] <= 30.0:
        sxw = -sgn
    else:
        return "unrelated"
    return "decreases" if st * sxw < 0 else "increases"


def phase_direction(spec: str, out: Path):
    fill = json.loads((out / f"{spec}.fill.json").read_text())
    insts = [i for i in fill["instances"] if i.get("computable")]
    res = dict(spec=spec, phase="direction", features=[], calls=0,
               inputs_used="code_context + spec text + feature description only (no candidate, no simulation, no robustness)")
    if insts:
        A = Asker(spec, out / f"{spec}.calls.jsonl")
        req = arch.SPECS[spec]["stl"]
        crit = {"decreases": "as this feature grows, the robustness decreases (a violation becomes more likely)",
                "increases": "as this feature grows, the robustness increases (a violation becomes less likely)",
                "unrelated": "this feature is unrelated to the robustness"}
        qs = {}
        for k, i in enumerate(insts):
            f = H.template_instance(i["template"], i["X"], i.get("theta"), i["W"])
            rng = np.random.default_rng([H.SLOT_SEED + 2, sum(map(ord, spec + i["template"]))])
            keys = [list(crit)[j] for j in rng.permutation(3)]
            qs[f"d{k}"] = {"type": "choice",
                           "instructions": (f"Candidate-input feature: '{f['description']}'. Requirement {req} (violated "
                                            f"when its robustness is negative). As this feature grows, what happens to "
                                            f"the robustness of the requirement?"),
                           "criteria": {kk: crit[kk] for kk in keys}}
        ans, nsec = A.ask(qs, "direction")
        for k, i in enumerate(insts):
            f = H.template_instance(i["template"], i["X"], i.get("theta"), i["W"])
            p = ans[f"d{k}"]; pick = max(p, key=p.get); gt = direction_gt(spec, i["template"], i["X"], i["W"])
            res["features"].append(dict(name=f["name"], template=i["template"], X=i["X"], W=i["W"], theta=i.get("theta"),
                                        p_dir=p, picked=pick, gt=gt, correct=(pick == gt) if gt else None,
                                        option_order=list(qs[f"d{k}"]["criteria"])))
        res.update(calls=A.calls, input_tokens=A.tokens, wall_s=round(A.wall, 1), sections=nsec, questions=qs)
    (out / f"{spec}.direction.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(dict(spec=spec, n=len(res["features"]),
                          picks=[(r["picked"], r["gt"]) for r in res["features"]])))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--phase", choices=["fill", "importance", "importance_randfill", "direction"], required=True)
    ap.add_argument("--out", type=Path, default=H.LAYA_DIR)
    a = ap.parse_args()
    for s in a.spec.split(","):
        if a.phase == "fill":
            phase_fill(s, a.out)
        elif a.phase == "direction":
            phase_direction(s, a.out)
        else:
            phase_importance(s, a.out, kind=a.phase)


if __name__ == "__main__":
    main()
