"""Synthetic worst-case E1 inputs for the online arm (protocol E1.4): every one of the 16 edit types listed as
'no gain', 3-digit step counts, 4-digit signed margins with decimals, 2-digit times, longest delta/parent line.
Box CPU, .venv-sil. Output: results/laya_v19/E1/e1_worstcase_texts.json (same format as e1_plan_texts.json)."""
from __future__ import annotations

import json
from pathlib import Path

from experiments.laya_v7 import exp2_candidates as E2
from experiments.laya_v19 import e1_text as T


def main():
    out = []
    for spec in ("AT6b", "AT6c"):
        tpl = E2.candidates(spec)
        failed = [dict(signal=c["signal"], window=list(c["window"]), statistic=c["statistic"], direction=int(c["direction"])) for c in tpl]
        for rho in (-1888.8, 1888.8):
            asum = [dict(min_margin=-1888.8, t_min=29.9), dict(min_margin=-58.8, t_min=19.9)]
            block = T.situation_block(spec, rho, asum, -1888.8, 100, 100, failed)
            pl = T.format_parent_line([0.999] * 7 + [0.999] * 3, 0.299) + block
            out.append(dict(sid=f"worst_{spec}_{rho}", spec=spec, parent_line=pl,
                            options=[T.format_edit_option(c, 0.299) for c in tpl], split="synthetic", source="synthetic",
                            atom_summary_known=True, n_failed=16))
    Path("results/laya_v19/E1/e1_worstcase_texts.json").write_text(json.dumps(dict(
        protocol="laya_v19_E1_worstcase", question=T.QUESTION, base_option=T.BASE_OPTION, states=out), indent=1), encoding="utf-8")
    print(len(out))


if __name__ == "__main__":
    main()
