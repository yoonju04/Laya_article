# Laya v20 deviations (append-only)

Each entry: PST time stamp (read from the clock), what differs from the spec (t583u/t584u) or from the report
(`research/v20_router_design_external.md`), and why.

[0] 2026-11-30 11:02 PST. Spec t584u: v20 uses only precomputed Laya probability tables and no GPU (v19 E3 takes the GPU). The expert
table is the S1 architecture table (sha256 496c225c…, protocol §2). The report never names a table file; S1 is the
table all earlier "Laya probability" analyses used (v6 L1, v7–v9). The base-model table `l0_base_table.jsonl` is not used.

[1] 2026-11-30 11:02 PST. The report assumes each realised candidate carries a condition (p0/p1) tag ("후보 i의 조건에 해당하는 전문가 표").
The frozen U-arm menu edits are not tied to a condition. Resolution (protocol §3): per-family support is the mean over
the two conditions, J is the mean over conditions of the per-condition product (the v7 S1-weight's ½-per-atom pooling).

[2] 2026-11-30 11:02 PST. Same cause as [1]: A/C groups drop the condition axis → g = (signal, half, direction), 8 groups; the A prior
still enumerates the report's 480 edits (incl. both conditions) and pools them per g. D keys: k = (signal, interval id,
direction), h = (signal, direction).

[3] 2026-11-30 11:02 PST. Same cause as [1]: E/F/G "조건×신호×방향" one-hot becomes signal×direction (4); "임계 시점이 후보 구간 안" is
two indicators (p0, p1); F "해당 조건 여유×방향" becomes m0·dir and m1·dir. Nominal window used as "후보 구간".

[4] 2026-11-30 11:02 PST. Parent argmin times for E/F/G come from `results/laya_v14/v14_features.json` (parent re-sim, 0 mismatch);
progress = eval_idx/100. Online (R2) the same quantities are computed from each evaluated parent's trajectory.

[5] 2026-11-30 11:02 PST. Report §1.2 replays "100개 라우터 RNG"; streams fixed as SeedSequence([20100, spec_idx, seed, router_idx, rep])
(replay) and [20200, spec_idx, seed, r] (E mock histories). These stream bases are new and used nowhere else.

[6] 2026-11-30 11:02 PST. Spec change (t583u): EXP4 η chosen by leave-one-seed-out over seeds 1–5 from {0.005, 0.02, 0.05, 0.1}. B has no
fitted parameter, so fold s's held-out score is B(η)'s mean rank on seed s; CV score = mean over folds; ties → smaller η.

[7] 2026-11-30 11:02 PST. Spec additions (non-decisive): SP* (condition = parent's deciding atom; candidate score = Σ_c P(c, cell);
argmax) and a logistic router on the 10 per-condition log-supports (C = 1). Auxiliary B variants (fixed weights, no J)
and offline P-flat are also reported; the report's permuted-option control is left for later (not in this R1).

[8] 2026-11-30 11:02 PST. Latency is measured on the execution PC with .venv-bench (no installs); see protocol §4.

[9] 2026-11-30 11:08 PST. Protocol §4 did not say whether SP* and the logistic router are fitted per spec or pooled. Both are fitted
**per spec** on seeds 1–5 (the expert table is per spec), and replayed on that spec's seeds 6–10. Non-decisive metrics.

[10] 2026-11-30 11:08 PST. Note (no rule change): the report's averaging order (RNG → state → seed → spec) gives equal weight to seeds
with very few states (AT6c s7: 1 state, s9: 2, s10: 2). The AT6c column is therefore noisy; the uniform-simulation row
(U-sim 8.548) differs from the exact uniform expectation (8.381) by this noise alone (checked with 2,000 RNGs: 8.357).

[11] 2026-11-30 11:08 PST. Latency: run on the PC (DESKTOP-S045UOP) with `C:\Users\omen\sil_bench\.venv-bench` Python 3.11.9 / NumPy 2.4.6,
thread env variables unset (as campaigns run), while L and v19 E2 MATLAB lanes were active. The bundle (routers.py,
r1_latency.py, r1_states.json, r1_models.json) was copied to the new folder `C:\Users\omen\sil_bench\tmp_v20_latency`
(outside the repo working tree; no install, nothing else touched). A box run is kept for reference (r1_latency_box.json).
