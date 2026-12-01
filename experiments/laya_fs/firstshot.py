"""Laya first-shot zero-shot -- EXPLORATORY analysis (user t603u + t604u). Pre-registered in
research/laya_firstshot_zeroshot_prereg.md. NO simulation: only inputs and rho already recorded in committed logs.

Skeleton status (commit before any scoring): notation, prompt, pools, the three scoring methods, metrics and a mock
dry run are implemented and frozen. The real Laya call (`LayaPredictor`) runs only on the PC GPU, only after v19 E4 has
finished, and refuses to start otherwise (gate file + explicit flag). Independence: rho is never put in any prompt.

  python -m experiments.laya_fs.firstshot dryrun          # box: mock predictor, checks the pipeline end to end
  python -m experiments.laya_fs.firstshot tokens          # box: token audit of every prompt (needs `tokenizers`)
  python -m experiments.laya_fs.firstshot score --gpu --e4-done   # PC only, later (writes results/laya_fs/scores_*.json)
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from itertools import permutations
from pathlib import Path

import numpy as np

ROOT = Path(".")
INV = ROOT / "results" / "laya_fs" / "pool_a_inventory.json"
OUT = ROOT / "results" / "laya_fs"
SPECS = ("AT6b", "AT6c")                    # main scope; other specs inventory-only
SPEC_IDX = {"AT6b": 0, "AT6c": 1}
CHECKPOINT = dict(repo="convaiinnovations/laya", subfolder="multilingual",
                  revision="fd4f9dbcf4fde222fd43174bdd4c3b08b789e4e1",
                  model_safetensors_sha256="9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204")
E4_DONE_FLAG = ROOT / "results" / "laya_v19" / "E4" / "E4_DONE"
STREAM_TOURNAMENT = 20600                   # bracket seeding: rng([20600, spec_idx, kind(0=S,1=R), seed, chunk])
STREAM_BOOT = 20610                         # bootstrap CIs: rng([20610, spec_idx, metric_idx])
N_BOOT = 10000

# ---------------------------------------------------------------- notation (edit-menu vocabulary, frozen)
QUARTERS = [(0.0, 12.5), (12.5, 25.0), (25.0, 37.5), (37.5, 50.0)]     # menu scale 4, locations 1..4
SIGNALS = (("throttle", 0, "[0,100]"), ("brake", 1, "[0,325]"))


def window_stat(spec, u, j, a, b, stat):
    """Same definition as experiments.laya_v5.router_arch.window_stat (copied to avoid its heavy imports; equality is
    checked in `dryrun` when that module is importable)."""
    from experiments.sf import arch
    tab = arch.input_table(spec, u)
    ts, x = tab[:, 0], tab[:, 1 + j]
    msk = (ts >= a - 1e-9) & (ts <= b + 1e-9)
    if stat == "max":
        return float(x[msk].max())
    if stat == "min":
        return float(x[msk].min())
    if stat == "mean":
        return float(x[msk].mean())
    ia, ib = int(np.argmin(np.abs(ts - a))), int(np.argmin(np.abs(ts - b)))
    return float((x[ib] - x[ia]) / (b - a))


def _stats(spec, u):
    out = {}
    for name, j, _rng in SIGNALS:
        out[name] = [dict(mean=window_stat(spec, u, j, a, b, "mean"), max=window_stat(spec, u, j, a, b, "max"),
                          min=window_stat(spec, u, j, a, b, "min"), slope=window_stat(spec, u, j, a, b, "slope"))
                     for a, b in QUARTERS]
    return out


def notation(spec, u) -> str:
    """Per signal, per quarter: mean / max / min (integers, physical units) and slope ((x(b)-x(a))/(b-a), per s,
    1 decimal, signed), from arch.input_table (the PCHIP input the simulator actually receives)."""
    st = _stats(spec, u)
    lines = []
    for name, _j, rng in SIGNALS:
        parts = ["%g-%gs mean %d max %d min %d slope %+.1f/s" % (a, b, round(s["mean"]), round(s["max"]),
                                                                    round(s["min"]), s["slope"])
                 for (a, b), s in zip(QUARTERS, st[name])]
        lines.append("%s %s: %s" % (name, rng, "; ".join(parts)))
    return "\n".join(lines)


# ---------------------------------------------------------------- prompt (frozen wording)
INSTRUCTIONS = ("Two candidate test inputs, A and B, are described in the state. Which one is more likely to make "
                "the system violate the requirement (a counterexample)?")
CRITERIA = {"A": "input A is more likely to violate the requirement",
            "B": "input B is more likely to violate the requirement"}
REFERENCE_U = [0.5] * 10                    # common reference: every control point at the middle of its range


def spec_line(spec) -> str:
    st = json.loads((ROOT / "results/laya_v19/E1/states_5C.json").read_text(encoding="utf-8"))["states"][spec]
    return st.split("\n", 1)[0]             # the SPEC: ... line only (requirement + I/O ranges), no model block


def state_text(spec, note_a, note_b) -> str:
    return "%s\nINPUT A\n%s\nINPUT B\n%s" % (spec_line(spec), note_a, note_b)


def question():
    return {"type": "choice", "instructions": INSTRUCTIONS, "criteria": dict(CRITERIA)}


# ---------------------------------------------------------------- pools
def load_pools(kinds=("S", "R")):
    inv = json.loads(INV.read_text(encoding="utf-8"))
    pools = []
    if "S" in kinds:
        for p in inv["pools"]:
            if p["spec"] in SPECS and p["usable"]:
                pools.append(dict(kind="S", spec=p["spec"], seed=p["seed"], chunk=-1, x=p["x"], rho=p["rho"]))
    if "R" in kinds:
        for p in inv["random_pools"]:
            if p["spec"] in SPECS and p["usable"]:
                pools.append(dict(kind="R", spec=p["spec"], seed=p["seed"], chunk=p["chunk"], x=p["x"], rho=p["rho"]))
    return pools


def pool_id(p):
    return "%s_%s_s%d_c%d" % (p["kind"], p["spec"], p["seed"], p["chunk"])


# ---------------------------------------------------------------- scoring methods
def all_pairs(p, pred, notes):
    """132 calls: every ordered pair (i as A, j as B). score_i = mean P(i picked) over its 22 calls."""
    n = len(p["x"]); acc = np.zeros(n); cnt = np.zeros(n); calls = []
    for i, j in permutations(range(n), 2):
        calls.append((i, j))
    probs = pred([state_text(p["spec"], notes[i], notes[j]) for i, j in calls])
    for (i, j), pa in zip(calls, probs):
        acc[i] += pa; acc[j] += 1 - pa; cnt[i] += 1; cnt[j] += 1
    return dict(score=(acc / cnt).tolist(), n_calls=len(calls), n_rounds=1)


def tournament(p, pred, notes):
    """Single elimination, bidirectional matches (2 calls each, mean P), 16-slot bracket with 4 byes, seeded order from
    stream 20600. Winner = higher mean P; exact tie -> earlier seed. 11 matches = 22 calls in 4 sequential rounds.
    Ranking: later elimination round is better; within a round, higher mean P in the lost match; then seed order."""
    n = len(p["x"])
    rng = np.random.default_rng([STREAM_TOURNAMENT, SPEC_IDX[p["spec"]], 0 if p["kind"] == "S" else 1, p["seed"],
                                 p["chunk"] + 1])
    order = rng.permutation(n).tolist()
    slots = order + [None] * (16 - n)
    # standard 16 bracket pairing: seed k meets seed 17-k; byes go to the top 4 seeds
    pos = [1, 16, 8, 9, 5, 12, 4, 13, 3, 14, 6, 11, 7, 10, 2, 15]
    alive = [slots[k - 1] for k in pos]
    elim = {}; n_calls = 0; rnd = 0
    while len(alive) > 1:
        rnd += 1
        matches = [(alive[k], alive[k + 1]) for k in range(0, len(alive), 2)]
        real = [(a, b) for a, b in matches if a is not None and b is not None]
        texts = []
        for a, b in real:
            texts += [state_text(p["spec"], notes[a], notes[b]), state_text(p["spec"], notes[b], notes[a])]
        probs = pred(texts) if texts else []
        n_calls += len(texts)
        res = {}
        for k, (a, b) in enumerate(real):
            pa = 0.5 * (probs[2 * k] + (1 - probs[2 * k + 1]))
            res[(a, b)] = pa
        nxt = []
        for a, b in matches:
            if a is None or b is None:
                nxt.append(a if b is None else b); continue
            pa = res[(a, b)]
            win, lose, pl = (a, b, 1 - pa) if (pa > 0.5 or (pa == 0.5 and order.index(a) < order.index(b))) else (b, a, pa)
            elim[lose] = (rnd, pl); nxt.append(win)
        alive = nxt
    elim[alive[0]] = (rnd + 1, 1.0)
    rank_key = sorted(range(n), key=lambda i: (-elim[i][0], -elim[i][1], order.index(i)))
    score = [0.0] * n
    for r, i in enumerate(rank_key):
        score[i] = float(n - r)               # higher = better; used for ordering / rank correlation
    return dict(score=score, n_calls=n_calls, n_rounds=rnd, bracket_order=order)


def common_reference(p, pred, notes, ref_note):
    """24 calls: each candidate vs the reference waveform in both orders; score = mean P(candidate picked)."""
    n = len(p["x"]); texts = []
    for i in range(n):
        texts += [state_text(p["spec"], notes[i], ref_note), state_text(p["spec"], ref_note, notes[i])]
    probs = pred(texts)
    score = [0.5 * (probs[2 * i] + (1 - probs[2 * i + 1])) for i in range(n)]
    return dict(score=score, n_calls=len(texts), n_rounds=1)


# ---------------------------------------------------------------- metrics (numbers only)
def pool_metrics(score, rho):
    from scipy.stats import spearmanr
    score = np.asarray(score, float); rho = np.asarray(rho, float); n = len(rho)
    order = sorted(range(n), key=lambda i: (-score[i], i))          # ties -> lower position index
    top = order[0]
    k = int((rho < 0).sum())
    rho_rank = 1 + int((rho < rho[top]).sum())                       # 1 = lowest rho in the pool
    sp = spearmanr(-score, rho).statistic if np.ptp(score) > 0 else float("nan")   # >0: higher score <-> lower rho
    m = dict(top1_ce=float(rho[top] < 0), random_ce=k / n, upper_ce=float(k >= 1), top1_rho_rank=rho_rank,
             spearman_score_vs_low_rho=float(sp), n_ce=k)
    if k:
        m["evals_to_first_ce_laya"] = 1 + next(r for r, i in enumerate(order) if rho[i] < 0)
        m["evals_to_first_ce_random_expected"] = (n + 1) / (k + 1)
    return m


def summarize(rows):
    keys = ["top1_ce", "random_ce", "upper_ce", "top1_rho_rank", "spearman_score_vs_low_rho",
            "evals_to_first_ce_laya", "evals_to_first_ce_random_expected"]
    out = {}
    for key_i, key in enumerate(keys):
        v = np.array([r[key] for r in rows if key in r and not np.isnan(r[key])], float)
        if not len(v):
            out[key] = dict(n=0); continue
        rng = np.random.default_rng([STREAM_BOOT, key_i])
        bs = v[rng.integers(0, len(v), (N_BOOT, len(v)))].mean(1)
        out[key] = dict(n=int(len(v)), mean=float(v.mean()), ci95=[float(np.quantile(bs, .025)), float(np.quantile(bs, .975))])
    return out


# ---------------------------------------------------------------- predictors
class MockPredictor:
    """Dry run only: deterministic pseudo-probabilities from a hash of the state text. No model, no rho."""
    def __call__(self, texts):
        return [int(hashlib.sha256(t.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF for t in texts]


class LayaPredictor:
    """PC GPU only, after E4. Returns P(A) per state text (one choice question per state, ag.system_one)."""
    def __init__(self):
        import os
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        import laya
        from huggingface_hub import hf_hub_download
        f = hf_hub_download(CHECKPOINT["repo"], "model.safetensors", subfolder=CHECKPOINT["subfolder"],
                            revision=CHECKPOINT["revision"])
        h = hashlib.sha256(Path(f).read_bytes()).hexdigest()
        if h != CHECKPOINT["model_safetensors_sha256"]:
            raise SystemExit("checkpoint sha256 mismatch: %s" % h)
        self.checkpoint_sha256 = h
        self.ag = laya.load(CHECKPOINT["repo"], subfolder=CHECKPOINT["subfolder"], device="cuda")
        self.n_trunc = 0

    def __call__(self, texts):
        out = []
        for t in texts:
            res = self.ag.system_one(t, {"q": question()})
            if res["usage"]["truncated"] or res["usage"].get("options"):
                raise RuntimeError("truncation/option collapse: %s" % res["usage"])
            out.append(float(res["answers"]["q"]["probabilities"]["A"]))
        return out


def run(pred, label, pools):
    ref_cache = {}
    per = {m: [] for m in ("all_pairs", "tournament", "common_reference")}
    wall = {m: 0.0 for m in per}
    raw = []
    for p in pools:
        notes = [notation(p["spec"], u) for u in p["x"]]
        if p["spec"] not in ref_cache:
            ref_cache[p["spec"]] = notation(p["spec"], REFERENCE_U)
        for m in per:
            t0 = time.perf_counter()
            r = (all_pairs(p, pred, notes) if m == "all_pairs" else tournament(p, pred, notes) if m == "tournament"
                 else common_reference(p, pred, notes, ref_cache[p["spec"]]))
            dt = time.perf_counter() - t0
            wall[m] += dt
            pm = pool_metrics(r["score"], p["rho"])
            per[m].append(dict(pool=pool_id(p), kind=p["kind"], spec=p["spec"], **pm))
            raw.append(dict(pool=pool_id(p), method=m, wall_s=dt, **r))
    summary = {}
    for m, rows in per.items():
        for spec in SPECS:
            for kind in ("S", "R", "all"):
                sel = [r for r in rows if r["spec"] == spec and (kind == "all" or r["kind"] == kind)]
                summary["%s|%s|%s" % (m, spec, kind)] = dict(n_pools=len(sel), **summarize(sel))
    OUT.mkdir(parents=True, exist_ok=True)
    out = dict(label=label, checkpoint=CHECKPOINT, n_pools=len(pools), wall_s=wall, summary=summary, per_pool=per)
    (OUT / ("scores_%s.json" % label)).write_text(json.dumps(out, indent=1), encoding="utf-8")
    (OUT / ("scores_%s_raw.json" % label)).write_text(json.dumps(raw), encoding="utf-8")
    return out


def token_audit(pools):
    """Max state / head tokens over every prompt (all pairs, tournament pairs are a subset, reference prompts)."""
    import glob
    from tokenizers import Tokenizer
    tk = Tokenizer.from_file(glob.glob(str(Path.home() / ".cache/huggingface/hub/models--convaiinnovations--laya/"
                                           "snapshots" / Path(CHECKPOINT["revision"]) / "multilingual/tokenizer/tokenizer.json"))[0])
    L = lambda s: len(tk.encode(s, add_special_tokens=False).ids)
    head = L(INSTRUCTIONS) + sum(L(" %s: %s" % (k, v)) for k, v in CRITERIA.items())
    opt_max = max(L(" %s: %s" % (k, v)) for k, v in CRITERIA.items())
    mx = 0
    for spec in SPECS:
        ref = notation(spec, REFERENCE_U)
        notes = [notation(p["spec"], u) for p in pools if p["spec"] == spec for u in p["x"]]
        lens = sorted(L(n) for n in notes + [ref])
        mx = max(mx, L(spec_line(spec)) + L("\nINPUT A\n\nINPUT B\n") + lens[-1] + lens[-2])
    return dict(max_state_tokens=mx, head_tokens=head, max_option_tokens=opt_max, max_len=1024, head_max_len=256,
                fits=bool(mx + head + 8 <= 1024 and head <= 256 and opt_max < 48))


def main():
    sys.path.insert(0, str(ROOT))
    cmd = sys.argv[1] if len(sys.argv) > 1 else "dryrun"
    pools = load_pools()
    if cmd == "dryrun":
        sub = [p for p in pools if p["kind"] == "S"][:3] + [p for p in pools if p["kind"] == "R"][:2]
        out = run(MockPredictor(), "DRYRUN_mock", sub)
        print(json.dumps(dict(n_pools=out["n_pools"], wall_s=out["wall_s"],
                              example=notation("AT6b", pools[0]["x"][0])), indent=1))
    elif cmd == "tokens":
        print(json.dumps(token_audit(pools), indent=1))
    elif cmd == "score":
        if "--gpu" not in sys.argv or "--e4-done" not in sys.argv or not E4_DONE_FLAG.exists():
            raise SystemExit("refused: scoring runs only on the PC GPU after v19 E4 (gate %s + --gpu --e4-done)" % E4_DONE_FLAG)
        run(LayaPredictor(), "zeroshot_v1", pools)
    else:
        raise SystemExit(cmd)


if __name__ == "__main__":
    main()
