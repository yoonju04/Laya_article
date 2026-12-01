"""Step-2 offline scorer, category-based first-input experiment (EXPLORATORY, t605u).

  python -m experiments.laya_cat.offline_score score [--dir D]   every saved trace -> rho for AT1, AT51, AT54, AT6b, AT6c
                                                                  (arch.robustness_from_trace, the harness formula) ->
                                                                  D/rho_offline.json (+ .sha256)
  python -m experiments.laya_cat.offline_score agree [--dir D]   offline vs D/harness_check.json (>= 20 sims x 5 specs)
                                                                  -> D/harness_agreement.json
The step-2 report contains only counts, validity and agreement (max |delta rho|). CE rates are first computed in step
4 (analysis.py), after the step-3 Laya scores are written and hashed (protocol §2.5).
Agreement rule: |rho_offline - rho_harness| <= 1e-6 * max(1, |rho_harness|) and the same validity, for every pair.
Otherwise the run is re-scored from the harness (pc_cat_worker --harness-all) and the harness values are used.
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CAT = ROOT / "results" / "laya_cat"
SPECS = ("AT1", "AT51", "AT54", "AT6b", "AT6c")


def score_trace(path):
    from experiments.sf import arch
    z = np.load(path)
    out = {}
    for s in SPECS:
        try:
            r = arch.robustness_from_trace(s, z["t"], z["y"])
            out[s] = float(r) if math.isfinite(r) else None
        except Exception:  # noqa: BLE001
            out[s] = None
    return out


def cmd_score(d):
    plan = json.loads((CAT / "sim_plan.json").read_text(encoding="utf-8"))
    rows, missing = [], []
    for it in plan["items"]:
        mf = d / "items" / f"{it['id']:04d}.json"
        if not mf.exists():
            missing.append(it["id"]); continue
        meta = json.loads(mf.read_text(encoding="utf-8"))
        tf = d / "traces" / f"{it['id']:04d}.npz"
        if meta["status"] != "valid":
            rows.append(dict(id=it["id"], kind=it["kind"], cat=it["cat"], status="invalid", rho={s: None for s in SPECS})); continue
        if hashlib.sha256(tf.read_bytes()).hexdigest() != meta["trace_sha256"]:
            raise SystemExit(f"trace hash mismatch {tf}")
        rho = score_trace(tf)
        rows.append(dict(id=it["id"], kind=it["kind"], cat=it["cat"], status="valid" if all(v is not None for v in rho.values()) else "invalid", rho=rho))
    raw = json.dumps(dict(source="offline (arch.robustness_from_trace on saved raw traces)", specs=list(SPECS), rows=rows), indent=0).encode("utf-8")
    (d / "rho_offline.json").write_bytes(raw)
    (d / "rho_offline.sha256").write_text(hashlib.sha256(raw).hexdigest() + "  rho_offline.json\n", encoding="utf-8")
    print(json.dumps(dict(n_scored=len(rows), n_invalid=sum(r["status"] != "valid" for r in rows), n_missing=len(missing))))


def cmd_agree(d):
    off = {r["id"]: r for r in json.loads((d / "rho_offline.json").read_text(encoding="utf-8"))["rows"]}
    hc = json.loads((d / "harness_check.json").read_text(encoding="utf-8"))
    pairs, bad, mx = 0, [], 0.0
    for r in hc["rows"]:
        for s in SPECS:
            h = r["harness"][s]; o = off[r["id"]]["rho"][s]
            pairs += 1
            if h["rho"] is None or o is None:
                if (h["rho"] is None) != (o is None):
                    bad.append(dict(id=r["id"], spec=s, harness=h["rho"], offline=o))
                continue
            dd = abs(o - h["rho"]); mx = max(mx, dd)
            if dd > 1e-6 * max(1.0, abs(h["rho"])):
                bad.append(dict(id=r["id"], spec=s, harness=h["rho"], offline=o, abs_diff=dd))
    res = dict(n_sims=len(hc["rows"]), n_pairs=pairs, max_abs_diff=mx, n_disagree=len(bad), disagreements=bad,
               agree=bool(len(hc["rows"]) >= 20 and not bad), rule="|d| <= 1e-6*max(1,|rho_h|), same validity")
    (d / "harness_agreement.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    # printed: agreement only (no rho values, no CE counts)
    print(json.dumps({k: res[k] for k in ("n_sims", "n_pairs", "max_abs_diff", "n_disagree", "agree")}))


def main():
    sys.path.insert(0, str(ROOT))
    cmd = sys.argv[1] if len(sys.argv) > 1 else "score"
    d = Path(sys.argv[sys.argv.index("--dir") + 1]) if "--dir" in sys.argv else CAT
    {"score": cmd_score, "agree": cmd_agree}[cmd](d)


if __name__ == "__main__":
    main()
