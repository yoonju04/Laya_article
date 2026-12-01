"""v19 E4 part A3: direct-state validation set from R3 campaigns that supplied no training state (user t601u, t602u).

Box, CPU only, no simulation. Writes results/laya_v19/A3/a3_states.json (+ .sha256) and a3_strata.json.
Clean campaigns (19; 17 plain-R3 campaigns sharing spec+seed with an R3-D training source are excluded):
  R3-s5 (v13) AT6b/AT6c s12, s14, s20; R3-D (v17 A) AT6b 27, 33, 36, AT6c 22, 29, 31, 35, 36, 38, 39;
  plain R3 (v17 A) AT6b s27, AT6c s22, AT6c s29.
Extraction (fixed before simulation): stratify by spec, campaign and search phase (child eval index 13-41 early,
42-70 mid, 71-100 late); per spec the target (60) is spread evenly over campaigns with at most 8 per campaign
(water-filling); within a campaign the quota is spread evenly over phases (water-filling); within a (campaign, phase)
cell states are drawn without replacement with SeedSequence([19400, spec_idx, src, seed, phase]) (19400: extraction
seed, unused elsewhere). Candidate set = the step's logged candidate set: the logs do not store the candidate inputs,
so it is reproduced deterministically from the log (parent input, logged delta, inputs evaluated before the step,
the frozen generator) and accepted only if it matches the log exactly (delta, candidate count, the logged child input
is in the set, and for top-1 R3 arms the logged child = candidate r3_order_local[0]). Situation block = the E2 code
(e1_text.search_record on the campaign log up to that step; atom summary from the parent re-simulation in the runner).
Dead end = E2 definition (third consecutive non-improving router application on the same parent), reported only.

  python -m experiments.laya_v19.a3_plan
"""
from __future__ import annotations

import collections
import hashlib
import json
from pathlib import Path

import numpy as np

from experiments.laya_v13.pc_stage3_run import generate_step_candidates
from experiments.laya_v19 import e1_text as T
from experiments.laya_v19.e2_plan import DEAD_RUN, key, read_jsonl, tpl_info

ROOT = Path(".")
OUT = ROOT / "results" / "laya_v19" / "A3"
STREAM_A3 = 19400
SPEC_IDX = {"AT6b": 0, "AT6c": 1}
TARGET_PER_SPEC, CAP = 60, 8
PHASES = ((13, 41), (42, 70), (71, 100))
R3S5 = "results/laya_v13/r3s5_diag/r3s5_stage3_logs/{d}/{spec}_R3-s5_s{seed}.jsonl"
V17 = "results/laya_v17/A/{spec}_{arm}_s{seed}.jsonl"
CLEAN = (  # (src, label, path, router cand_source, top1)
    [(1, "R3-s5", R3S5.format(d=sp.lower(), spec=sp, seed=s), "R", True) for sp in ("AT6b", "AT6c") for s in (12, 14, 20)]
    + [(2, "R3-D", V17.format(spec="AT6b", arm="R3-D", seed=s), "R3-D", False) for s in (27, 33, 36)]
    + [(2, "R3-D", V17.format(spec="AT6c", arm="R3-D", seed=s), "R3-D", False) for s in (22, 29, 31, 35, 36, 38, 39)]
    + [(3, "R3", V17.format(spec="AT6b", arm="R3", seed=27), "R", True),
       (3, "R3", V17.format(spec="AT6c", arm="R3", seed=22), "R", True),
       (3, "R3", V17.format(spec="AT6c", arm="R3", seed=29), "R", True)]
)


def phase_of(e):
    for k, (lo, hi) in enumerate(PHASES):
        if lo <= e <= hi:
            return k
    raise ValueError(e)


def waterfill(target, caps):
    alloc = [0] * len(caps)
    while sum(alloc) < target:
        open_ = [i for i in range(len(caps)) if alloc[i] < caps[i]]
        if not open_:
            break
        m = min(alloc[i] for i in open_)
        for i in open_:
            if alloc[i] == m and sum(alloc) < target:
                alloc[i] += 1
    return alloc


def steps_of(src, label, path, csrc):
    rows = read_jsonl(path)
    spec, seed = rows[0]["property"], int(rows[0]["seed"])
    rho = {int(r["eval_idx"]): (r["robustness"] if r["status"] == "valid" else None) for r in rows}
    runs = collections.defaultdict(int)
    out = []
    for r in rows:
        if r.get("cand_source") != csrc:
            continue
        e, p = int(r["eval_idx"]), int(r["parent_eval_idx"])
        ok = rho[e] is not None and rho[p] is not None and rho[e] < rho[p]
        runs[p] = 0 if ok else runs[p] + 1
        out.append(dict(src=src, source=label, file=path, spec=spec, seed=seed, eval_idx=e, round=int(r["round"]),
                        parent_eval_idx=p, phase=phase_of(e), dead_end_log=(runs[p] == DEAD_RUN)))
    return rows, out


def detail(s, rows, top1):
    byidx = {int(r["eval_idx"]): r for r in rows}
    r, p = byidx[s["eval_idx"]], byidx[s["parent_eval_idx"]]
    spec, seed = s["spec"], s["seed"]
    parent_u = np.asarray(p["x"], float)
    taken = {np.round(np.clip(np.asarray(q["x"], float), 0, 1), 12).tobytes() for q in rows if int(q["eval_idx"]) < s["eval_idx"]}
    delta, cands = generate_step_candidates(spec, seed, s["round"], parent_u, taken)
    chk = dict(delta=abs(delta - float(r["delta"])) < 1e-12, count=len(cands) == int(r["n_valid_cands"]),
               chosen_in_set=any(key(u) == key(r["x"]) for u, _ in cands))
    if top1:
        chk["top1_is_logged_child"] = key(cands[int(r["r3_order_local"][0])][0]) == key(r["x"])
    assert all(chk.values()), (s, chk)
    logged = {key(q["x"]): q for q in rows}
    cl = []
    for u, c in cands:
        q = logged.get(key(u))
        cl.append(dict(tpl_info(spec, c["cand"]), x=[float(v) for v in u],
                       rho1_logged=(None if q is None else (float(q["robustness"]) if q["status"] == "valid" else "invalid")),
                       logged_eval_idx=None if q is None else int(q["eval_idx"])))
    mg = p["margins"]
    return dict(sid=f"A3_{s['source']}_{spec}_s{seed}_e{s['eval_idx']}", source=s["source"], src=s["src"], split="a3_val",
                spec=spec, seed=seed, eval_idx=s["eval_idx"], round=s["round"], phase=["early", "mid", "late"][s["phase"]],
                parent_eval_idx=s["parent_eval_idx"], parent_u=[float(v) for v in parent_u],
                parent_rho=float(p["robustness"]), parent_margins=[float(mg["p0"]), float(mg["p1"])], delta=float(delta),
                record=T.search_record(rows, s["eval_idx"], s["parent_eval_idx"], "cand"),
                dead_end_log=bool(s["dead_end_log"]), logged_choice_tpl=int(r["edit"]["cand"]),
                r3_order_local=r.get("r3_order_local"), recon_checks=chk, cands=cl)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    camps = []
    for src, label, path, csrc, top1 in CLEAN:
        rows, st = steps_of(src, label, path, csrc)
        camps.append(dict(src=src, label=label, path=path, top1=top1, rows=rows, steps=st,
                          spec=rows[0]["property"], seed=int(rows[0]["seed"])))
    assert len(camps) == 19 and sum(len(c["steps"]) for c in camps) == 471, sum(len(c["steps"]) for c in camps)
    chosen, strata = [], []
    for spec in ("AT6b", "AT6c"):
        cs = [c for c in camps if c["spec"] == spec]
        quota = waterfill(TARGET_PER_SPEC, [min(CAP, len(c["steps"])) for c in cs])
        for c, q in zip(cs, quota):
            cells = [[s for s in c["steps"] if s["phase"] == k] for k in range(3)]
            pq = waterfill(q, [len(x) for x in cells])
            for k, (cell, n) in enumerate(zip(cells, pq)):
                if n:
                    idx = np.random.default_rng(np.random.SeedSequence(
                        [STREAM_A3, SPEC_IDX[spec], c["src"], c["seed"], k])).choice(len(cell), size=n, replace=False)
                    for i in sorted(int(i) for i in idx):
                        chosen.append(detail(cell[i], c["rows"], c["top1"]))
            strata.append(dict(spec=spec, source=c["label"], seed=c["seed"], steps=len(c["steps"]),
                               steps_by_phase=[len(x) for x in cells], quota=q, taken_by_phase=pq,
                               dead_end_steps=sum(s["dead_end_log"] for s in c["steps"])))
    for i, s in enumerate(chosen):
        s["idx"] = i
    raw = json.dumps(dict(protocol="laya_v19_E4_A3", extraction_stream=STREAM_A3, cap_per_campaign=CAP,
                          target_per_spec=TARGET_PER_SPEC, phases=PHASES, n=len(chosen), states=chosen)).encode("utf-8")
    (OUT / "a3_states.json").write_bytes(raw)
    (OUT / "a3_states.sha256").write_text(hashlib.sha256(raw).hexdigest() + "  a3_states.json\n", encoding="utf-8")
    summ = dict(n=len(chosen), by_spec=collections.Counter(s["spec"] for s in chosen),
                by_source=collections.Counter(s["source"] for s in chosen),
                by_phase=collections.Counter(s["phase"] for s in chosen),
                dead_end=sum(s["dead_end_log"] for s in chosen), n_cands=sum(len(s["cands"]) for s in chosen),
                n_cands_logged=sum(c["rho1_logged"] is not None for s in chosen for c in s["cands"]),
                campaigns=strata, sha256=hashlib.sha256(raw).hexdigest())
    (OUT / "a3_strata.json").write_text(json.dumps(summ, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in summ.items() if k != "campaigns"}))
    for c in strata:
        print(c)


if __name__ == "__main__":
    main()
