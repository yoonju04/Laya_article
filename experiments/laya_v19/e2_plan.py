"""Laya v19 E2 plan (box, CPU only, no simulation): states, candidate children, grandchildren inputs, reuse map.

Frozen by research/laya_v19_protocol.md section E2. Writes results/laya_v19/E2/plan.json (+ sha256) and
results/laya_v19/E1/e1_plan_texts.json (texts for the tokenizer audit).

  /workspace/.venv-sil/bin/python -m experiments.laya_v19.e2_plan
"""
from __future__ import annotations

import collections
import glob
import hashlib
import json
from pathlib import Path

import numpy as np

from experiments.laya_v5.router_arch import apply_edit, check_edit
from experiments.laya_v6 import direct_edit as DE
from experiments.laya_v7 import exp2_candidates as E2
from experiments.laya_v13.pc_stage3_run import generate_step_candidates
from experiments.laya_v19 import e1_text as T

ROOT = Path(".")
OUT = ROOT / "results" / "laya_v19"
V9_DS = ROOT / "results/laya_v13/v9_oracle_dataset.json"
V9_LOGS = "results/laya_v9/lane*/{spec}_ORBEST_s{seed}.jsonl"
V14_TRAJ = ROOT / "results/laya_v14/parent_traj.npz"
DIRECT_SOURCES = {  # source_idx: (label, glob, edit cand_source)
    1: ("R3-s5", "results/laya_v13/r3s5_diag/r3s5_stage3_logs/*/*_R3-s5_s*.jsonl", "R"),
    2: ("R3-D", "results/laya_v17/A/*_R3-D_s*.jsonl", "R3-D"),
}
SPEC_IDX = {"AT6b": 0, "AT6c": 1}
STREAM_GC = 19200          # grandchild generator
STREAM_SAMPLE = 19300      # direct-state sampling
N_DIRECT = 200
N_GC = 4
GC_MAX_TRIES = 20
DEAD_RUN = 3
STEP_BINS = [(1 + 10 * k, 10 + 10 * k) for k in range(9)]   # rounds 1-10, ..., 81-90
VERIFY_EVERY = 10           # oracle reuse check: every 10th oracle state (plan order) re-simulates its lowest-id child


def key(u) -> str:
    return np.round(np.clip(np.asarray(u, float), 0.0, 1.0), 12).tobytes().hex()


def rng(*k):
    return np.random.default_rng(np.random.SeedSequence([int(x) for x in k]))


def read_jsonl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


def grandchildren(spec: str, src: int, seed: int, eval_idx: int, cand: int, parent_u, child_u) -> list[dict]:
    """4 random edits of the child with the U generator (v7 16-template menu, delta ~ U(0.1, 0.3), uniform over
    effective templates), RNG fixed by (state, candidate)."""
    g = rng(STREAM_GC, src, SPEC_IDX[spec], seed, eval_idx, cand)
    tpl = E2.candidates(spec)
    seen = {key(parent_u), key(child_u)}
    out = []
    for j in range(N_GC):
        got = None
        for _ in range(GC_MAX_TRIES):
            delta = float(g.uniform(*DE.DELTA))
            eff = []
            for t_idx, t in enumerate(tpl):
                u1 = apply_edit(spec, np.asarray(child_u, float), t, delta)
                if not check_edit(spec, np.asarray(child_u, float), u1, t)["effective"]:
                    continue
                if key(u1) in seen:
                    continue
                eff.append((t_idx, np.clip(u1, 0.0, 1.0)))
            if not eff:
                continue
            t_idx, u1 = eff[int(g.integers(len(eff)))]
            got = dict(j=j, tpl=t_idx, delta=delta, x=[float(v) for v in u1])
            seen.add(key(u1))
            break
        out.append(got if got is not None else dict(j=j, tpl=None, delta=None, x=None))
    return out


def tpl_info(spec, cand):
    c = E2.candidates(spec)[int(cand)]
    return dict(cand=int(cand), signal=c["signal"], window=[float(c["window"][0]), float(c["window"][1])],
                statistic=c["statistic"], direction=int(c["direction"]), scale=int(c["scale"]), location=int(c["location"]))


def oracle_states(traj) -> list[dict]:
    ds = json.loads(V9_DS.read_text(encoding="utf-8"))
    logs = {}
    states = []
    for st in ds["steps"]:
        spec, seed = st["spec"], int(st["seed"])
        lk = (spec, seed)
        if lk not in logs:
            fs = glob.glob(V9_LOGS.format(spec=spec, seed=seed))
            assert len(fs) == 1, fs
            logs[lk] = read_jsonl(fs[0])
        rows = logs[lk]
        pk = f"{spec}_s{seed}_e{st['parent_eval_idx']}"
        asum = T.atom_summaries(spec, traj[pk])
        assert abs(asum[0]["min_margin"] - st["parent_p0"]) <= 1e-6 * max(1, abs(st["parent_p0"])), pk
        assert abs(asum[1]["min_margin"] - st["parent_p1"]) <= 1e-6 * max(1, abs(st["parent_p1"])), pk
        rec = T.search_record(rows, int(st["eval_idx"]), int(st["parent_eval_idx"]), "oracle_cand")
        cands = []
        for c in st["valid_cands"]:
            cu = np.clip(apply_edit(spec, np.asarray(st["parent_u"], float), E2.candidates(spec)[int(c["cand"])], float(st["delta"])), 0, 1)
            cands.append(dict(tpl_info(spec, c["cand"]), x=[float(v) for v in cu], rho1_reuse=float(c["robustness"]),
                              reuse_src="v9_oracle"))
        states.append(dict(sid=st["step_id"], source="v9_oracle", src=0, split="train" if seed <= 5 else "val",
                           spec=spec, seed=seed, eval_idx=int(st["eval_idx"]), round=int(st["round"]),
                           parent_eval_idx=int(st["parent_eval_idx"]), parent_u=[float(v) for v in st["parent_u"]],
                           parent_rho=float(st["parent_rho"]), parent_margins=[float(st["parent_p0"]), float(st["parent_p1"])],
                           delta=float(st["delta"]), atom_summary=asum, atom_summary_known=True, record=rec,
                           dead_end_oracle=bool(min(c["robustness"] for c in st["valid_cands"]) >= st["parent_rho"]),
                           cands=cands))
    return states


def direct_all() -> list[dict]:
    """Every direct-search state (one per router edit step) of R3-s5 (seeds 11-20) and R3-D (seeds 21-40)."""
    out = []
    for src, (label, pat, csrc) in DIRECT_SOURCES.items():
        for f in sorted(glob.glob(pat)):
            rows = read_jsonl(f)
            spec = rows[0]["property"]; seed = int(rows[0]["seed"])
            assert spec in SPEC_IDX
            assert (11 <= seed <= 20) if src == 1 else (21 <= seed <= 40)
            rho = {int(r["eval_idx"]): (r["robustness"] if r["status"] == "valid" else None) for r in rows}
            byidx = {int(r["eval_idx"]): r for r in rows}
            runs = collections.defaultdict(int)
            for r in rows:
                if r.get("cand_source") != csrc:
                    continue
                e, p = int(r["eval_idx"]), int(r["parent_eval_idx"])
                ok = rho[e] is not None and rho[p] is not None and rho[e] < rho[p]
                runs[p] = 0 if ok else runs[p] + 1
                out.append(dict(file=f, src=src, source=label, spec=spec, seed=seed, eval_idx=e, round=int(r["round"]),
                                parent_eval_idx=p, dead_end_log=(runs[p] == DEAD_RUN), rows_ref=None))
    return out


def sample_direct(allst: list[dict]) -> list[dict]:
    dead = [s for s in allst if s["dead_end_log"]]
    rest_n = N_DIRECT - len(dead)
    assert rest_n >= 0, f"dead-end states {len(dead)} exceed {N_DIRECT}"
    chosen = list(dead)
    quota = {1: (rest_n + 1) // 2, 2: rest_n // 2}
    for src in (1, 2):
        pool = [s for s in allst if s["src"] == src and not s["dead_end_log"]]
        bins = [[s for s in pool if lo <= s["round"] <= hi] for lo, hi in STEP_BINS]
        nb = len(bins)
        alloc = [quota[src] // nb + (1 if k < quota[src] % nb else 0) for k in range(nb)]
        carry = 0
        for k in range(nb):
            want = alloc[k] + carry
            b = sorted(bins[k], key=lambda s: (s["spec"], s["seed"], s["eval_idx"]))
            take = min(want, len(b))
            carry = want - take
            idx = rng(STREAM_SAMPLE, src, k).choice(len(b), size=take, replace=False) if take else []
            chosen += [b[i] for i in sorted(int(i) for i in idx)]
        assert carry == 0, f"source {src}: {carry} states could not be allocated"
    return chosen


def direct_state_detail(s: dict, cache_rows: dict) -> dict:
    rows = cache_rows.setdefault(s["file"], read_jsonl(s["file"]))
    byidx = {int(r["eval_idx"]): r for r in rows}
    r = byidx[s["eval_idx"]]; p = byidx[s["parent_eval_idx"]]
    spec, seed = s["spec"], s["seed"]
    parent_u = np.asarray(p["x"], float)
    taken = {np.round(np.clip(np.asarray(q["x"], float), 0, 1), 12).tobytes() for q in rows if int(q["eval_idx"]) < s["eval_idx"]}
    delta, cands = generate_step_candidates(spec, seed, s["round"], parent_u, taken)
    assert abs(delta - float(r["delta"])) < 1e-12, (s, delta, r["delta"])
    assert len(cands) == int(r["n_valid_cands"]), (s, len(cands), r["n_valid_cands"])
    evaluated = {key(q["x"]): q for q in rows}
    chosen_key = key(r["x"])
    assert any(key(u) == chosen_key for u, _ in cands), s
    cl = []
    for u, c in cands:
        q = evaluated.get(key(u))
        reuse = None
        if q is not None:
            reuse = float(q["robustness"]) if q["status"] == "valid" else "invalid"
        cl.append(dict(tpl_info(spec, c["cand"]), x=[float(v) for v in u], rho1_reuse=reuse,
                       reuse_src=(f"log_e{q['eval_idx']}" if q is not None else None)))
    rec = T.search_record(rows, s["eval_idx"], s["parent_eval_idx"], "cand")
    mg = p["margins"]
    return dict(sid=f"{s['source']}_{spec}_s{seed}_e{s['eval_idx']}", source=s["source"], src=s["src"], split="train",
                spec=spec, seed=seed, eval_idx=s["eval_idx"], round=s["round"], parent_eval_idx=s["parent_eval_idx"],
                parent_u=[float(v) for v in parent_u], parent_rho=float(p["robustness"]),
                parent_margins=[float(mg["p0"]), float(mg["p1"])], delta=float(delta),
                atom_summary=[dict(min_margin=float(mg["p0"]), t_min=29.9), dict(min_margin=float(mg["p1"]), t_min=29.9)],
                atom_summary_known=False, record=rec, dead_end_log=bool(s["dead_end_log"]), cands=cl)


def add_grandchildren(st: dict) -> None:
    for c in st["cands"]:
        if c["rho1_reuse"] == "invalid":
            c["gc"] = []
            continue
        c["gc"] = grandchildren(st["spec"], st["src"], st["seed"], st["eval_idx"], c["cand"], st["parent_u"], c["x"])


def e1_texts(st: dict, failed_cap=None) -> dict:
    rec = st["record"]
    block = T.situation_block(st["spec"], st["parent_rho"], st["atom_summary"], rec["best_rho"], rec["steps_since_impr"],
                              rec["n_tried"], rec["failed_types"], failed_cap)
    return dict(sid=st["sid"], spec=st["spec"], parent_line=T.format_parent_line(st["parent_u"], st["delta"]) + block,
                options=[T.format_edit_option(c, st["delta"]) for c in st["cands"]])


def main():
    (OUT / "E2").mkdir(parents=True, exist_ok=True); (OUT / "E1").mkdir(parents=True, exist_ok=True)
    traj = np.load(V14_TRAJ)
    ost = oracle_states(traj)
    dall = direct_all()
    dsel = sample_direct(dall)
    cache = {}
    dst = [direct_state_detail(s, cache) for s in dsel]
    states = [s for s in ost if s["split"] == "train"] + dst + [s for s in ost if s["split"] == "val"]
    for i, st in enumerate(states):
        add_grandchildren(st)
        st["idx"] = i
        st["verify_child"] = bool(st["src"] == 0 and i % VERIFY_EVERY == 0)
    n_child_sims = sum(1 for s in states for c in s["cands"] if c["rho1_reuse"] is None)
    n_gc = sum(1 for s in states for c in s["cands"] for g in c["gc"] if g["x"] is not None)
    n_gc_missing = sum(1 for s in states for c in s["cands"] for g in c["gc"] if g["x"] is None)
    n_parent = sum(1 for s in states if s["src"] != 0)
    n_verify = sum(1 for s in states if s["verify_child"])
    summary = dict(
        n_states=len(states),
        n_oracle_train=sum(s["split"] == "train" and s["src"] == 0 for s in states),
        n_direct=len(dst), n_direct_dead_end_log=sum(s["dead_end_log"] for s in dst),
        n_direct_by_source={lbl: sum(s["source"] == lbl for s in dst) for lbl, _, _ in DIRECT_SOURCES.values()},
        n_direct_pool=len(dall), n_direct_pool_dead_end_log=sum(s["dead_end_log"] for s in dall),
        n_oracle_val=sum(s["split"] == "val" for s in states),
        n_oracle_dead_end=dict(train=sum(s.get("dead_end_oracle", False) for s in ost if s["split"] == "train"),
                               val=sum(s.get("dead_end_oracle", False) for s in ost if s["split"] == "val")),
        n_candidates=sum(len(s["cands"]) for s in states),
        sims_planned=dict(parent_resim=n_parent, children=n_child_sims, grandchildren=n_gc, verify=n_verify,
                          total=n_parent + n_child_sims + n_gc + n_verify),
        grandchildren_unavailable=n_gc_missing,
        children_reused=sum(1 for s in states for c in s["cands"] if c["rho1_reuse"] is not None),
    )
    plan = dict(protocol="laya_v19_E2_plan", summary=summary, states=states)
    raw = json.dumps(plan, separators=(",", ":")).encode("utf-8")
    (OUT / "E2" / "plan.json").write_bytes(raw)
    (OUT / "E2" / "plan.sha256").write_text(hashlib.sha256(raw).hexdigest() + "  plan.json\n", encoding="utf-8")
    (OUT / "E2" / "plan_summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    texts = dict(protocol="laya_v19_E1_texts", question=T.QUESTION, base_option=T.BASE_OPTION,
                 states=[dict(e1_texts(s), split=s["split"], source=s["source"], atom_summary_known=s["atom_summary_known"],
                              n_failed=len(s["record"]["failed_types"])) for s in states])
    (OUT / "E1" / "e1_plan_texts.json").write_text(json.dumps(texts, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
