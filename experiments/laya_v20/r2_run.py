"""v20 R2 online campaign runner (protocol research/laya_v20_R_protocol.md §5 + Addenda 1-2; deviations [24]-).

Arms: decision family U, C, C-flat, E (one Holm family of 4: C vs U, C vs C-flat per spec); exploratory LOGIT (Add. 1)
and C-BASE (Add. 2). Every arm runs the v13 Stage-3 U loop unchanged except the choice among the step's effective
candidates: Sobol-12 init (9100+seed) -> top-4 parent rotation (np.argsort as v13) -> 16-template menu with one delta
per step (stream 13200) -> router picks one -> simulate. Fallback Sobol (13400) when no effective candidate (no router
call). Early stop at the first rho < 0 (init included). Budget 100.

Router streams (per step, so a choice depends only on (spec, seed, step) and the router's own history):
  U      : DE._rng(13300, spec_idx, seed, step)  -> identical draws to the v13/v17 U arm
  C, C-flat : SeedSequence([20500, spec_idx, seed, step])  (shared: common random numbers, report "P-flat shares ...")
  E      : SeedSequence([20530, spec_idx, seed, step])
  LOGIT  : SeedSequence([20510, spec_idx, seed, step])  (Addendum 1)
  C-BASE : SeedSequence([20520, spec_idx, seed, step])  (Addendum 2)
Router state (AOS P/Q, E's recent deque) lives for one campaign. update() gets only the chosen child's rho; an invalid
child (simulator error) gives no update. E's parent inputs (m0, m1 = parent margins; t0, t1 = first argmin times of the
p0/p1 margins on the parent's own 0.01 s trajectory, v14 crit_features.parent_crisis) come from the parent's evaluation
in this campaign (no extra simulation). Robustness never enters Laya or any LLM (none is called).

Inputs: results/laya_v20/R2/r2_inputs.json (built here by `build`, from committed frozen files, sha256-checked).

  python -m experiments.laya_v20.r2_run build      (box)  -> results/laya_v20/R2/r2_inputs.json
  python -m experiments.laya_v20.r2_run smoke      (box/PC, mock simulator, seeds 99001-99002, writes R2_smoke/)
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
import time
import types
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
R2 = ROOT / "results" / "laya_v20" / "R2"
INPUTS = R2 / "r2_inputs.json"
SPEC_IDX = {"AT6b": 0, "AT6c": 1}
ALLOWED = ("AT6b", "AT6c")
DECISION_ARMS = ("U", "C", "C-flat", "E")
EXPLORATORY_ARMS = ("LOGIT", "C-BASE")
ARMS = DECISION_ARMS + EXPLORATORY_ARMS
SEEDS = tuple(range(10001, 10081))
BUDGET = 100
STREAM_U = 13300
STREAM = {"C": 20500, "C-flat": 20500, "E": 20530, "LOGIT": 20510, "C-BASE": 20520}
SRC = {  # frozen sources and their committed sha256
    "r1_states": ("results/laya_v20/R1/r1_states.json", "f4f353fa07095443fdebd30911424b4dc671c931fcb4d9a6585c5d52a6911652"),
    "r1_models": ("results/laya_v20/R1/r1_models.json", "b91884852dd561aa10f1b531618965e6ea27945c42209400dc1eafa0a39bd97e"),
    "logit": ("results/laya_v20/R2/logit_frozen.json", "dc7e536e03568a8270a755e6e111ad03ec6c28d49bf6f26dcc44df6a442b19d0"),
    "cbase": ("results/laya_v20/R2/cbase_frozen.json", "b12e55c175e141271109e0c78cbea842dd96c9ee9c6add052ece60dcbb6dca2c"),
}


def _stub_threadpoolctl():
    if "threadpoolctl" not in sys.modules:
        try:
            import threadpoolctl  # noqa: F401
        except ImportError:  # box venv lacks it; nothing used here calls it
            m = types.ModuleType("threadpoolctl")
            m.threadpool_limits = lambda *a, **k: None
            sys.modules["threadpoolctl"] = m


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# ------------------------------------------------------------------ inputs bundle (box)
def build():
    src = {}
    for k, (rel, want) in SRC.items():
        b = (ROOT / rel).read_bytes()
        got = sha256_bytes(b)
        assert got == want, (k, got, want)
        src[k] = json.loads(b.decode("utf-8"))
    m = src["r1_models"]
    out = dict(
        protocol="laya_v20_R2", sources={k: dict(path=v[0], sha256=v[1]) for k, v in SRC.items()},
        s1_spec_tables=src["r1_states"]["spec_tables"],
        s1_table_sha=src["r1_states"]["s1_sha"],
        gate=m["gate"], eta_star=m["eta_star"],
        logit_scores={sp: src["logit"]["per_spec"][sp]["score_by_template"] for sp in ALLOWED},
        cbase_spec_tables=src["cbase"]["spec_tables"],
        streams=dict(U=STREAM_U, **STREAM), arms=dict(decision=DECISION_ARMS, exploratory=EXPLORATORY_ARMS),
        seeds=[SEEDS[0], SEEDS[-1]], budget=BUDGET,
    )
    R2.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(out, indent=1).encode("utf-8")
    INPUTS.write_bytes(raw)
    (R2 / "r2_inputs.sha256").write_text(sha256_bytes(raw) + "  r2_inputs.json\n", encoding="utf-8")
    print("wrote", INPUTS, sha256_bytes(raw))


def load_inputs(path: Path = INPUTS) -> dict:
    raw = path.read_bytes()
    want = (path.parent / "r2_inputs.sha256").read_text(encoding="utf-8").split()[0]
    assert sha256_bytes(raw) == want, "r2_inputs.json hash mismatch"
    return json.loads(raw.decode("utf-8"))


# ------------------------------------------------------------------ routers
def make_router(arm: str, spec: str, inp: dict):
    from experiments.laya_v20 import routers as RT
    from experiments.laya_v20 import routers_x as RX
    if arm == "U":
        return RT.Uniform(), RT.SpecCtx(inp["s1_spec_tables"][spec])
    if arm == "C":
        return RT.AOS(), RT.SpecCtx(inp["s1_spec_tables"][spec])
    if arm == "C-flat":
        return RT.AOS(), RT.SpecCtx(inp["s1_spec_tables"][spec], flat=True)
    if arm == "E":
        return RT.Gate(inp["gate"]), RT.SpecCtx(inp["s1_spec_tables"][spec])
    if arm == "LOGIT":
        return RX.StochScore(inp["logit_scores"][spec], "LOGIT"), RT.SpecCtx(inp["s1_spec_tables"][spec])
    if arm == "C-BASE":
        return RT.AOS(), RT.SpecCtx(inp["cbase_spec_tables"][spec])
    raise ValueError(arm)


def step_rng(arm: str, spec: str, seed: int, step: int):
    from experiments.laya_v6 import direct_edit as DE
    if arm == "U":
        return DE._rng(STREAM_U, SPEC_IDX[spec], seed, step)
    return np.random.default_rng(np.random.SeedSequence([STREAM[arm], SPEC_IDX[spec], seed, step]))


# ------------------------------------------------------------------ simulator with parent crisis times
def ukey(u) -> bytes:
    return np.round(np.clip(np.asarray(u, float), 0.0, 1.0), 12).tobytes()


def make_crit_sut(spec: str, eng=None, sim_fn=None):
    """TraceSUT (unchanged simulation path) that also keeps, per input, the v14 crisis features computed from the
    same 0.01 s grid (parent_crisis: first argmin time of each condition margin). No extra simulation."""
    from experiments.laya_v6 import direct_edit as DE
    from experiments.laya_v14.crit_features import parent_crisis

    class CritSUT(DE.TraceSUT):
        def __init__(self):
            super().__init__(spec, eng=eng, sim_fn=sim_fn)
            self.crit = {}
            self._last_ty = None

        def __call__(self, u):
            import experiments.laya_v6.direct_edit as _de
            orig = _de.at_margins
            box = {}

            def spy(sp, t, y):
                r = orig(sp, t, y)
                box["r"] = r
                return r
            _de.at_margins = spy
            try:
                res = super().__call__(u)
            finally:
                _de.at_margins = orig
            if res["status"] == "valid" and "r" in box:
                _, tg, lin, zoh = box["r"]
                res = dict(res)
                self.crit[ukey(u)] = parent_crisis(spec, tg, lin[:, 0], lin[:, 1], zoh[:, 2])
            return res

    return CritSUT()


# ------------------------------------------------------------------ one campaign
def run_r2_campaign(spec: str, seed: int, arm: str, sut, record, inp: dict, budget: int = BUDGET):
    _stub_threadpoolctl()
    from experiments.laya_v13.pc_stage3_run import StepFallbackStream, generate_step_candidates
    from experiments.laya_v6 import direct_edit as DE
    from experiments.sf import arch
    from experiments.sf import methods as M1
    from experiments.sf import methods_v2 as M2
    assert spec in ALLOWED and arm in ARMS, (spec, arm)
    d = arch.dims(spec)
    ev = M1.Evaluator(sut, budget, record)
    fb = StepFallbackStream(d, seed)
    router, ctx = make_router(arm, spec, inp)
    router.reset(ctx, None)
    lat = []
    outcome, best = "budget", math.inf
    try:
        for u in M2.init_design(d, seed):
            r = ev(u, dict(round=0, cand_source="init"))
            if r is not None:
                best = min(best, r)
        step = 0
        while True:
            step += 1
            valid_ids = [i + 1 for i, ok in enumerate(ev.valid) if ok]
            Xtr, ytr = ev.train()
            order = np.argsort(ytr)[:DE.N_BASES]
            pick_pos = (step - 1) % len(order)
            tr_idx = int(order[pick_pos])
            parent_idx = valid_ids[tr_idx]
            parent_u = Xtr[tr_idx]
            parent_rho = float(ytr[tr_idx])
            pm = record.margins.get(parent_idx) or {"p0": 0.0, "p1": 0.0}
            delta, cands = generate_step_candidates(spec, seed, step, parent_u, set(ev.cache))
            if not cands:
                u_fb, fb_idx = fb.next(set(ev.cache))
                r = ev(u_fb, dict(round=step, cand_source="fallback_sobol", fallback_index=fb_idx,
                                  parent_eval_idx=parent_idx))
                if r is not None:
                    best = min(best, r)
                continue
            crit = sut.crit.get(ukey(parent_u))
            t0 = float(crit["p0"]["t_star"]) if crit else 0.0
            t1 = float(crit["p1"]["t_star"]) if crit else 0.0
            tmpl = [int(c["cand"]) for _, c in cands]
            state = dict(spec=spec, cands=tmpl, parent_rho=parent_rho, m0=float(pm["p0"]), m1=float(pm["p1"]),
                         t0=t0, t1=t1, delta=float(delta), eval_idx=ev.n + 1, parent_u=np.asarray(parent_u, float))
            router.rng = step_rng(arm, spec, seed, step)
            tr0 = time.perf_counter_ns()
            ch = router.route(state)
            route_ms = (time.perf_counter_ns() - tr0) / 1e6
            pend = router.pending
            prob = None
            if arm == "U":
                prob = 1.0 / len(tmpl)
            elif arm in ("LOGIT",):
                prob = float(pend[2])
            elif arm == "E":
                sc = router.scores(state)
                from experiments.laya_v20.routers import softmax
                p = 0.9 * softmax(sc) + 0.1 / len(sc)
                prob = float((p / p.sum())[ch])
            elif arm in ("C", "C-flat", "C-BASE"):
                g_of = ctx.gidx[np.asarray(tmpl)]
                present = np.array(sorted(set(g_of.tolist())))
                pg = router.P[present] / router.P[present].sum()
                g = int(pend[2])
                prob = float(pg[list(present).index(g)] / int((g_of == g).sum()))
            chosen_u, chosen_c = cands[ch]
            info = dict(round=step, cand_source=arm, parent_eval_idx=parent_idx, parent_rank=pick_pos,
                        parent_rho=parent_rho, parent_m0=state["m0"], parent_m1=state["m1"], parent_t0=t0,
                        parent_t1=t1, parent_crit_found=crit is not None, delta=delta, edit=chosen_c,
                        pool=tmpl, n_valid_cands=len(tmpl), choice=ch, choice_template=tmpl[ch], choice_prob=prob,
                        child_input_sha=hashlib.sha256(ukey(chosen_u)).hexdigest()[:16], route_ms=round(route_ms, 4))
            try:
                r = ev(chosen_u, info)
            finally:
                pass
            if ev.valid[-1] and r is not None:
                tu0 = time.perf_counter_ns()
                router.update(ch, float(r))
                upd_ms = (time.perf_counter_ns() - tu0) / 1e6
                lat.append(route_ms + upd_ms)
                best = min(best, r)
            else:
                router.pending = None
                lat.append(route_ms)
    except M1.Falsified:
        outcome = "falsified"
    except M1.BudgetExhausted:
        pass
    return outcome, ev, lat


def summarise(spec, seed, arm, outcome, ev, rows, wall, lat):
    rhos = [r["robustness"] for r in rows if r.get("robustness") is not None]
    return dict(
        property=spec, arm=arm, seed=seed, budget=BUDGET, protocol="laya_v20_R2",
        family="decision" if arm in DECISION_ARMS else "exploratory", outcome=outcome,
        end_reason=("falsified_init" if outcome == "falsified" and ev.n <= 12 else outcome),
        ttff=ev.n if outcome == "falsified" else None, ttff_censored101=ev.n if outcome == "falsified" else 101,
        attempted=ev.n, best_rho=float(min(rhos)) if rhos else None,
        n_invalid=sum(r["status"] != "valid" for r in rows), n_fallback=sum(r.get("cand_source") == "fallback_sobol" for r in rows),
        n_duplicate=sum(bool(r.get("duplicate")) for r in rows),
        sim_s=round(sum(float(r.get("sim_s") or 0.0) for r in rows), 2), wall_s=round(wall, 2),
        router_ms_median=float(np.median(lat)) if lat else None, router_ms_p95=float(np.percentile(lat, 95)) if lat else None,
    )


def run_one(spec, seed, arm, sut, out: Path, inp: dict, inputs_sha: str, camp_log: Path | None = None) -> dict:
    from experiments.laya_v6 import direct_edit as DE
    stem = f"{spec}_{arm}_s{seed}"
    done = out / f"{stem}.done"
    if done.exists():
        return dict(property=spec, arm=arm, seed=seed, skipped=True)
    sut.traces = []
    sut.crit = {}
    t0 = time.time()
    tmp = out / f"{stem}.jsonl.part"
    with tmp.open("w", encoding="utf-8") as f:
        rec = DE.Recorder(f, dict(property=spec, arm=arm, seed=seed, protocol="laya_v20_R2", inputs_sha=inputs_sha[:16]))
        outcome, ev, lat = run_r2_campaign(spec, seed, arm, sut, rec, inp)
    wall = time.time() - t0
    tmp.replace(out / f"{stem}.jsonl")
    camp = summarise(spec, seed, arm, outcome, ev, rec.rows, wall, lat)
    (out / f"{stem}.camp.json").write_text(json.dumps(camp), encoding="utf-8")
    with (camp_log or (out / "campaigns.jsonl")).open("a", encoding="utf-8") as fc:
        fc.write(json.dumps(camp) + "\n")
    done.write_text(outcome, encoding="utf-8")
    return camp


# ------------------------------------------------------------------ job plan
def make_plan():
    """Decision family first (seed-major, then spec, then U, C, C-flat, E), then LOGIT and C-BASE (same order)."""
    jobs = []
    for arms in (DECISION_ARMS, EXPLORATORY_ARMS):
        for seed in SEEDS:
            for spec in ALLOWED:
                for arm in arms:
                    jobs.append(dict(idx=len(jobs), spec=spec, seed=seed, arm=arm))
    raw = json.dumps(dict(protocol="laya_v20_R2", n=len(jobs), jobs=jobs), indent=0).encode("utf-8")
    (R2 / "r2_plan.json").write_bytes(raw)
    (R2 / "r2_plan.sha256").write_text(sha256_bytes(raw) + "  r2_plan.json\n", encoding="utf-8")
    print("plan", len(jobs), sha256_bytes(raw))


# ------------------------------------------------------------------ smoke test (mock simulator, non-counted seeds)
def mock_sim_fn(U):
    """Deterministic fake AT trace from the input table (no MATLAB): t, y = [speed, rpm, gear]."""
    U = np.asarray(U, float)
    t = np.linspace(0.0, 50.0, 501)
    thr = np.interp(t, U[:, 0], U[:, 1]); brk = np.interp(t, U[:, 0], U[:, 2])
    speed = np.cumsum(0.0045 * thr - 0.0012 * brk) * 0.1 * 10
    speed = np.maximum(speed, 0.0)
    rpm = 900 + 28.0 * thr + 6.0 * speed
    gear = 1 + np.minimum(3, (speed // 30))
    return t, np.column_stack([speed, rpm, gear])


def smoke():
    _stub_threadpoolctl()
    sys.path.insert(0, str(ROOT))
    from experiments.laya_v6 import direct_edit as DE
    from experiments.laya_v13.pc_stage3_run import run_stage3_campaign
    inp = load_inputs()
    sha = (R2 / "r2_inputs.sha256").read_text(encoding="utf-8").split()[0]
    out = ROOT / "results" / "laya_v20" / "R2_smoke"
    out.mkdir(parents=True, exist_ok=True)
    for p in out.glob("*"):
        p.unlink()
    rep = dict(note="mock simulator (no MATLAB), non-counted seeds 99001-99002; checks code paths only", rows=[])
    for spec in ALLOWED:
        for seed in (99001, 99002):
            for arm in ARMS:
                sut = make_crit_sut(spec, sim_fn=mock_sim_fn)
                camp = run_one(spec, seed, arm, sut, out, inp, sha)
                rows = [json.loads(l) for l in (out / f"{spec}_{arm}_s{seed}.jsonl").read_text().splitlines()]
                steps = [r for r in rows if r.get("cand_source") == arm]
                camp["n_router_steps"] = len(steps)
                camp["crit_found_all"] = all(r["parent_crit_found"] for r in steps)
                camp["prob_ok"] = all(r["choice_prob"] is not None and 0 < r["choice_prob"] <= 1 for r in steps)
                rep["rows"].append(camp)
            # U identity: same choices as the v13 Stage-3 U loop on the same mock simulator
            sut2 = make_crit_sut(spec, sim_fn=mock_sim_fn)
            rec2 = DE.Recorder(None, {})
            run_stage3_campaign(spec, seed, "U", sut2, rec2, priors=None, budget=BUDGET)
            mine = [json.loads(l) for l in (out / f"{spec}_U_s{seed}.jsonl").read_text().splitlines()]
            same = len(mine) == len(rec2.rows) and all(a["x"] == b["x"] for a, b in zip(mine, rec2.rows))
            rep.setdefault("u_identity", {})[f"{spec}_s{seed}"] = dict(same_inputs=bool(same), n=len(mine))
    # C vs C-flat use the same stream; flat ctx must give uniform prior
    (out / "smoke_report.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    ok = all(r["prob_ok"] for r in rep["rows"]) and all(v["same_inputs"] for v in rep["u_identity"].values())
    print(json.dumps(dict(ok=ok, n=len(rep["rows"]), u_identity=rep["u_identity"],
                          crit_found_all=all(r["crit_found_all"] for r in rep["rows"]),
                          router_p95_max=max((r["router_ms_p95"] or 0) for r in rep["rows"]),
                          attempted=[(r["property"], r["seed"], r["arm"], r["attempted"], r["outcome"]) for r in rep["rows"]])))
    return ok


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "build":
        build()
    elif cmd == "smoke":
        raise SystemExit(0 if smoke() else 1)
    elif cmd == "plan":
        make_plan()
    else:
        raise SystemExit("usage: build | plan | smoke")
