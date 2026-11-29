"""A4: bit-identical check of batched R3 scoring vs the existing (chunk=1) method.

Uses experiments.laya_v13.r3_score_server.score_request, the R3-s5 checkpoint, and the frozen
fixture results/laya_v17/A/a4_fixture.json. Must be committed under results/laya_v17/A/ before
the first R3 / R3-D campaign.

  python -u -m experiments.laya_v17.a4_check --ckpt results/laya_v13/r3_ckpt_s1_5 \
      --fixture results/laya_v17/A/a4_fixture.json --out results/laya_v17/A/a4_bitid.json \
      --i-am-launching
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")


def _eq(a, b) -> bool:
    if type(a) is not type(b) and not (isinstance(a, float) and isinstance(b, float)):
        if isinstance(a, (int, float)) and isinstance(b, (int, float)):
            return float(a) == float(b)
        return False
    if isinstance(a, float):
        return a == b  # bit-identical after JSON float round-trip is not required here; in-process ==
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ckpt", default="results/laya_v13/r3_ckpt_s1_5")
    ap.add_argument("--fixture", default="results/laya_v17/A/a4_fixture.json")
    ap.add_argument("--out", default="results/laya_v17/A/a4_bitid.json")
    ap.add_argument("--tag", default="r3s5")
    ap.add_argument("--batch-chunk", type=int, default=64, help="batched size (r3_score_server default)")
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args(argv)
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")

    import laya
    from experiments.laya_v13.r3_score_server import score_request

    fx = json.loads(Path(a.fixture).read_text(encoding="utf-8"))
    fx_sha = hashlib.sha256(Path(a.fixture).read_bytes()).hexdigest()
    t_load = time.time()
    ag = laya.load(a.ckpt, device="cuda")
    load_s = time.time() - t_load
    print(f"loaded {a.ckpt} in {load_s:.1f}s", flush=True)

    rows = []
    all_ok = True
    for it in fx["items"]:
        state = fx["states"][it["spec"]] + it["parent_line"]
        req = dict(cmd="score", state=state, instruction=fx["instruction"],
                   options=it["options"], tie_id=it["step_id"])
        t0 = time.time()
        u = score_request(ag, a.tag, req, chunk=1)
        t1 = time.time()
        b = score_request(ag, a.tag, req, chunk=a.batch_chunk)
        t2 = time.time()
        if u.get("error") or b.get("error"):
            ok = False
        else:
            ok = _eq(u["scores"], b["scores"]) and _eq(u["order_local"], b["order_local"])
        all_ok = all_ok and ok
        rec = dict(step_id=it["step_id"], spec=it["spec"], n_valid=it["n_valid"],
                   ok=ok, scores_unbatched=u.get("scores"), scores_batched=b.get("scores"),
                   order_unbatched=u.get("order_local"), order_batched=b.get("order_local"),
                   error_unbatched=u.get("error"), error_batched=b.get("error"),
                   s_unbatched=round(t1 - t0, 3), s_batched=round(t2 - t1, 3),
                   audit_u=u.get("audit"), audit_b=b.get("audit"))
        rows.append(rec)
        print(json.dumps(dict(step_id=it["step_id"], ok=ok, n=it["n_valid"],
                              s1=rec["s_unbatched"], s64=rec["s_batched"])), flush=True)

    out = dict(
        protocol="laya_v17_A4",
        ckpt=a.ckpt,
        tag=a.tag,
        fixture=str(a.fixture),
        fixture_sha256=fx_sha,
        unbatched_chunk=1,
        batched_chunk=a.batch_chunk,
        method="experiments.laya_v13.r3_score_server.score_request",
        bit_identical=all_ok,
        load_s=round(load_s, 2),
        n=len(rows),
        rows=rows,
    )
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(dict(bit_identical=all_ok, out=a.out), indent=2), flush=True)
    if not all_ok:
        sys.exit(2)


if __name__ == "__main__":
    main()
