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

## R1 결과를 본 뒤 추가한 탐색적 분석 (user t586u; exploratory, added after seeing R1)
R2's decision structure is unchanged (arms U, C, C-flat, E; one Holm family of 4). Nothing below enters it.
Definitions written here before any of these numbers were computed. Outputs only under `results/laya_v20/R1x/`
(R1 files are not modified). New replay stream: SeedSequence([20400, spec_idx, seed, row_idx, rep]), 100 reps.

[12] 2026-11-30 11:14 PST. R1 결과를 본 뒤 추가한 탐색적 분석 — 1a **C-SP\***: router C unchanged except that the group prior m_g comes
from SP* instead of the Laya table: per spec, the SP* group mass = Σ of the add-one-smoothed SP* probabilities of the
60 cells (both conditions) in group g; then the same mid-rank percentile → m_g = .25 + .5·u_g transform as the Laya prior.

[13] 2026-11-30 11:14 PST. R1 결과를 본 뒤 추가한 탐색적 분석 — 1b two logistic routers, per spec, seeds 1–5, same label (child is an
oracle-best of its state), same objective (C = 1, intercept unpenalised), standardisation on seeds 1–5:
(i) **LR-desc**: edit description only, 7 features [is_brake, direction, is_brake·direction, is_slope, log2 scale,
window start/50, window end/50]; (ii) **LR-desc+Laya**: those 7 + the 10 per-condition log L_f^c of R1's logistic.
Each reported two ways: argmax (as R1's logistic) and stochastic 0.9·softmax(score) + 0.1/K (score = linear predictor).

[14] 2026-11-30 11:14 PST. R1 결과를 본 뒤 추가한 탐색적 분석 — 1c per-signal share of oracle-best edits (exact ρ ties split 1/n), seeds
1–5 and 6–10 separately, per spec and pooled (state-weighted).

[15] 2026-11-30 11:14 PST. R1 결과를 본 뒤 추가한 탐색적 분석 — 1d the full R1 table re-reported per spec (AT6b, AT6c) with state and
seed counts; R1 rows are copied from `results/laya_v20/R1/r1_results.json`, new rows from R1x.

[16] 2026-11-30 11:16 PST. R1 결과를 본 뒤 추가한 탐색적 분석 — protocol Addendum 1: exploratory R2 arm LOGIT (frozen file
`results/laya_v20/R2/logit_frozen.json`, sha256 dc7e536e03568a8270a755e6e111ad03ec6c28d49bf6f26dcc44df6a442b19d0), outside the Holm family, queued after the decision arms.
Committed before any R2 run. R2 itself is not started (waits for v18 L; MATLAB order L > v19 E2 > v20 R2 > v19 E5).

[17] 2026-11-30 11:16 PST. User t586u item 3: the latency folder `C:\Users\omen\sil_bench\tmp_v20_latency` (created for deviation [11])
was deleted; `Test-Path` → False. The committed `results/laya_v20/R1/r1_latency_pc.json` is the retained copy.
Nothing else on the PC was touched.

## R1 결과를 본 뒤 추가한 탐색적 분석, batch 2 (user t588u; exploratory, added after seeing R1)
Decision structure unchanged. Definitions written before computing. Outputs: new files under `results/laya_v20/R1x/`.

[18] 2026-11-30 11:21 PST. R1 결과를 본 뒤 추가한 탐색적 분석 — S1 training-label distribution. Source: the S1 per-family training files
`/workspace/laya-ft-shared/s1/F{1..5}_*/train.jsonl` (box, outside the repo; sha256 recorded in the output), aligned to
`ft_b1_v2/train_meta.jsonl` (row-identity checked). "Correct answer" = argmax of the gold probability vector; exact ties
split 1/n and counted. F1 options are mapped to roles via meta `throttle_name` / `brake_name`. Also the mean gold
probability per option. F3 is reported per question type (Q3/Q4/Q5), F5 raw (lower/higher).

[19] 2026-11-30 11:21 PST. R1 결과를 본 뒤 추가한 탐색적 분석 — base-Laya table. A base-Laya (no fine-tune) table with the same questions
and the same inference script as S1 already exists and is committed: `results/laya_v6/direct_edit/tables/l0_base_table.jsonl`
(sha256 a51f1500…, manifest: laya 0.4.17 multilingual base, same F*.jsonl questions as S1 with identical sha256, 0
truncated rows, PC RTX 5070, 2026-11-24). It is reused; **no new GPU job is run** (no GPU contention with v19). Comparison
with S1: per-family option distributions (AT6b, AT6c, per condition) and the brake/throttle ratio of F1. Router
**C-baseLaya** = C with the support/prior computed from this table exactly as protocol §3 (replay stream 20400, new row index).

[20] 2026-11-30 11:21 PST. R1 결과를 본 뒤 추가한 탐색적 분석 — two extra replay metrics for every R1 and R1x router: mean improvement of the
chosen child, mean over states of max(0, ρ_parent − ρ_child) (same RNG → state → seed → spec averaging), shown with
top-3; references: oracle-best (max over the pool) and uniform (mean over the pool). R1 rows are re-replayed with their
original streams/indices (20100) and R1x rows with theirs (20400), so mean rank / top-k reproduce the committed numbers.

## R1 결과를 본 뒤 추가한 탐색적 분석, batch 3 (user t590u; exploratory, added after seeing R1)
Decision structure unchanged (U, C, C-flat, E; Holm family of 4). Definitions written before computing.

[21] 2026-11-30 12:45 PST. R1 결과를 본 뒤 추가한 탐색적 분석 — offline **capture** metric. Per state s and replay rep:
capture = max(0, ρ_parent − ρ_chosen) / max(0, ρ_parent − ρ_best), ρ_best = min over the pool; states with
max(0, ρ_parent − ρ_best) = 0 are excluded. Mean over reps per state → mean over eligible states per (spec, seed)
→ mean over seeds per spec (seeds with no eligible state drop out) → macro = mean of the two specs. Uniform reference =
mean capture over the pool; oracle = 1. **Median improvement** (absolute, ρ units): median over all (state, rep) values
of max(0, ρ_parent − ρ_chosen) pooled per spec (all states, incl. non-improvable ones); macro = mean of the two spec
medians; uniform reference = median over all (state, child) pairs; oracle = median over states of the best improvement.
Rows: every R1 and R1x row (same streams and row indices as committed, so mean rank reproduces), C-BASE (= C-baseLaya,
stream 20400 index 6) and the single fixed edit FIX-T1 = template 1 (throttle mean [0,25] lower; the argmax-logistic
template) chosen whenever it is in the pool, otherwise a uniform choice (stream 20400 index 7). Seeds 6–10.

[22] 2026-11-30 12:45 PST. R1 결과를 본 뒤 추가한 탐색적 분석 — protocol Addendum 2: exploratory R2 arm **C-BASE** (C with the base-Laya
table `l0_base_table.jsonl` as the expert table; same §3 scaling as offline C-baseLaya), frozen in
`results/laya_v20/R2/cbase_frozen.json`; router stream SeedSequence([20520, spec_idx, seed, step]); outside Holm; runs
after the decision-arm campaigns together with LOGIT. Committed before any R2 run. R2 not started.

[23] 2026-11-30 12:45 PST. R1 결과를 본 뒤 추가한 탐색적 분석 — documentation `results/laya_v20/findings_f1_label_skew.md` (offline,
exploratory finding for the paper's methods lessons); linked from `results/laya_v20/README.md` (new).

## R2 runner and launch plan (committed before the first R2 campaign; users t596u, t599u)

[24] 2026-11-30 18:32 PST. Scheduling: protocol §5 says R2 "starts only after v18 L ends". User t596u: start R2 as soon as the 4
L campaigns running at the t595u pause have ended; t599u: L seeds 16–30 are on hold until her explicit instruction.
So R2 starts while L is paused, not finished (see v18 deviations [L4]). R2 lanes ≤ 4, ≤ 5 MATLAB engines in total,
free RAM ≥ 4 GB after a new engine (2.4 GB per engine assumed), 150 s between lane starts.

[25] 2026-11-30 18:32 PST. Router RNG streams not fixed by §5 (only LOGIT 20510 and C-BASE 20520 were). Fixed now, per step
(the choice at a step depends only on (spec, seed, step) and the router's own history): U = `DE._rng(13300, spec_idx,
seed, step)`, i.e. exactly the v13/v17 U-arm draw (mock check: identical inputs to `run_stage3_campaign(arm="U")` on all
4 smoke campaigns); C and C-flat share SeedSequence([20500, spec_idx, seed, step]) (common random numbers; report "P-flat
shares reward, groups, exploration, generator with P"); E = SeedSequence([20530, spec_idx, seed, step]). 20500/20530
were unused anywhere in the repo. Router update() (incl. AOS's random argmax) uses the same step RNG after the draw.

[26] 2026-11-30 18:32 PST. Operational choices in the runner (`experiments/laya_v20/r2_run.py`):
(i) parent selection and ties exactly as the v13 Stage-3 U loop (`np.argsort` on valid ρ, top-4 rotation), so no separate
parent-tie RNG is needed (the report's "parent ties RNG" is the deterministic v13 rule); (ii) when the step has no effective
candidate, the v13 fallback Sobol point (stream 13400) is evaluated and no router is called; (iii) an invalid child
(simulator error) gives no router update; (iv) E's online parent inputs: m0, m1 = the parent's recorded margins; t0, t1 = the
first argmin times of the p0/p1 margins on the parent's own 0.01 s grid from its evaluation in this campaign
(`laya_v14.crit_features.parent_crisis` on the same `at_margins` output the v14 re-simulation used; no extra simulation;
duplicates reuse the cached result); progress = (index of the evaluation being chosen)/100; (v) logged per step: pool
(templates), choice, choice probability (U 1/K; C/C-flat/C-BASE P(group)/n_group; E and LOGIT from their mixture),
parent ρ/margins/times, δ, child input hash, route latency; per campaign: outcome, end reason (falsified_init / falsified /
budget), TTFF (101 censored), invalid/fallback/duplicate counts, router latency median/p95.
(vi) Inputs bundle `results/laya_v20/R2/r2_inputs.json` (sha256 2e9d35f7…) built from the committed frozen files with their
sha256 checked (S1 spec tables from r1_states.json, E gate from r1_models.json, logit_frozen.json, cbase_frozen.json).
(vii) Job plan `results/laya_v20/R2/r2_plan.json` (sha256 d398f5b2…, 960 campaigns): decision family first (seed-major
10001→10080, then AT6b, AT6c, then U, C, C-flat, E), then LOGIT and C-BASE in the same order.

[27] 2026-11-30 18:32 PST. Smoke test (no counted seed): mock simulator (deterministic fake AT trace, no MATLAB) on seeds
99001–99002 × both specs × all 6 arms, box and PC (`.venv-bench`): all 24 campaigns ran the full budget, choice
probabilities valid, parent times found at every router step, U arm identical to the v13 U loop, router p95 ≤ 0.53 ms.
Outputs `results/laya_v20/R2_smoke/` (box) and PC `results\laya_v20\R2\pc_smoke.out`. No MATLAB smoke was run (one more
engine would have broken the RAM ≥ 4 GB rule while L's 4 campaigns run); the first real campaign is the first MATLAB run.

[28] 2026-11-30 18:32 PST. Launch: Task Scheduler `sil_bench_laya_v20_R2_watcher` (`pc_r2_watcher.py`) waits until the 4 L
campaigns' worker pids are gone and L lists no running campaign, writes `results/laya_v20/R2/L_campaigns_check.json`, then
runs task `sil_bench_laya_v20_R2` (`pc_r2_orchestrator.py` → `pc_r2_worker.py` lanes). It never touches v18 L (t599u);
the t596u "resume L after R2" step was removed before launch.

[29] 2026-11-30 18:28 PST. Correction: entries [24]–[28] carry "18:32 PST" but were written at about 18:25 PST (clock read
afterwards). Watcher task `sil_bench_laya_v20_R2_watcher` started 18:27:12 PST (pid 9584); task `sil_bench_laya_v20_R2`
registered, not yet run (both allowed on battery, no time limit).
