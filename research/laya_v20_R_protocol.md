# Laya v20 R — routers over parallel Laya outputs (R0 protocol: R1 offline + R2 online)

Committed **before** any R1 replay number is computed and before any R2 simulation. Never edited after this commit;
every departure goes to `research/laya_v20_deviations.md` (append-only, PST stamps read from the clock).
Source: 윤주 님's v20 spec (t583u) and update t584u. Design basis: `research/v20_router_design_external.md`
(commit d1694e7d, sha256 `06c05463b627126aa4513444f8c2864d6474cc3b46de2f495b91b043dd626490`), hereafter "the report".
**The report's "모든 후보가 공유하는 계약", candidates A–G ("결정과 업데이트", "추천 3개와 의사코드") and "평가 계획"
(§1 오프라인 개발과 동결, §2 온라인 캠페인과 가설 판정, 판정 문구, 지연 합격 기준) are adopted verbatim by reference.**
This file lists only (i) the changes the spec orders, and (ii) the operational choices needed because the report leaves
them open or does not match the frozen generator; each such choice is also logged as a deviation entry.
Results only under `results/laya_v20/`. Earlier versions are not modified. Exploratory/confirmatory status as in the report.

## 0. Common rules (unchanged from v17–v19)
Specs AT6b, AT6c only (forbidden specs refused). Counterexample ρ < 0; TTFF censored at 101; budget 100. ≤ 5 MATLAB
engines, free RAM ≥ 4 GB after a new engine. MATLAB order (t584u): v18 L > v19 E2 > **v20 R2** > v19 E5.
**No GPU in v20** (t584u): Laya enters only through the precomputed probability table below. R1 is CPU-only, no simulation.
Independence: robustness / simulation outcomes never enter Laya or any LLM prompt. Routers do use the chosen child's
outcome (reward) and parent margins / critical times, exactly as the report defines their inputs.

## 1. Generator check (spec R0, done before this protocol)
See `results/laya_v20/R0/generator_check.md`. The report's "16개 실현된 후보" generator is the frozen v7 exp-2 menu
(`experiments/laya_v7/exp2_candidates.candidates`: {throttle, brake} × {raise, lower} × cells C1 (scale 2, loc 1,
[0,25] s, mean), C2 (4,1,[0,12.5],mean), C3 (4,2,[12.5,25],mean), C4 (1,[0,50],slope)), realised by
`experiments/laya_v13/pc_stage3_run.generate_step_candidates` (one δ ~ U(0.1,0.3) per step, stream 13200;
effectiveness check; de-dup). That is exactly the generator of the v13 Stage-3 / v17 A **U** arm. No Laya call is
involved in candidate generation → **PASS**; the comparison is not "conditional on a Laya generator".

## 2. Expert table (fixed)
"Laya 확률표" = the precomputed S1 architecture table `results/laya_v6/direct_edit/tables/s1_arch_table.jsonl`
(sha256 `496c225c63ae7a0e98ec256bbb12336f694972149745dafe9618930381bd3a43`), the table every earlier "Laya probabilities"
analysis (v6 L1, v7, v8, v9) used. Families: F1 = Q1 (signal), F2 = Q2 (scale), F3 = Q3/Q4/Q5 (location within scale),
F4 = Q6 (statistic), F5 = Q7 (direction: P(margin higher | input raised)); F6 excluded. Conditions: p0 (RPM, preserve),
p1 (speed, violate). No new Laya inference.

## 3. Operationalisation of the contract for this generator (logged as deviation [1]–[6])
- **Per-condition support.** For condition c and candidate i: L_f^c(i) = M·p′, p′ = normalise(sqrt(max(p, 1e-6))) over the
  M options of that question (report). F3 with scale 1 → neutral (L=1). F3 windows of the menu coincide exactly with the
  Laya scale/location grid, so the overlap rule is never needed. F5 role mapping: preserve (p0): raise ← P(higher),
  violate (p1): raise ← P(lower); lower = 1 − that (report/v6).
- **Candidates carry no condition tag** (the menu edits are not tied to p0 or p1). Hence:
  L_f(i) = ½·Σ_c L_f^c(i) (the same ½-per-atom pooling as the v7 S1 weight); J(i) = ½·Σ_c Π_{f∈{1,2,3,5}} L_f^c(i);
  A_f(i) = L_f(i)/Σ_j L_f(j), A_J likewise, uniform row 1/K. advice = 7×K matrix [F1..F5, J, U].
- **Groups (A, C).** g = (signal, window-centre half, direction) — the report's tuple without the condition axis —
  centre ≥ 25 s → back half. Menu groups: C1–C3 front, C4 back → 8 groups, G = number of groups present in the pool.
  Prior m_g: enumerate the report's 480 edits (2 conditions × 2 signals × 15 intervals × 4 statistics × 2 directions),
  each with the geometric mean of its five L_f^c, average by g pooling both conditions, mid-rank percentile u_g over the
  8 groups (all equal → 0.5), m_g = .25 + .5·u_g, κ = 2. Within-group draw ∝ geometric mean of the five L_f(i).
- **D keys.** k = (signal, interval id, direction) (= the 16 menu templates), h = (signal, direction).
- **E / F / G "조건×신호×방향" one-hot** → signal×direction one-hot (4). "부모 임계 시점이 후보 구간 안인가" → two
  indicators (p0, p1 argmin time inside the candidate's nominal window). F "부모의 해당 조건 여유×방향" → two features
  m0·dir and m1·dir. F "임계 시점 포함 여부" → the same two indicators.
- **Parent margins and critical times** (E, F, G): m0 = parent p0, m1 = parent p1 from the oracle log; argmin times t0, t1
  from `results/laya_v14/v14_features.json` (parent re-simulation, 121 parents, 0 mismatches; 299/299 steps covered),
  so no missing-time indicator is needed offline. Progress = eval_idx/100 of the evaluation being chosen.

## 4. R1 offline replay (report §1, unchanged except as listed)
- **Data.** v9 OR-BEST oracle states (`results/laya_v13/v9_oracle_dataset.json`, sha256 8dd5220f…; 299 parent states,
  ≤ 16 valid simulated children each). Development seeds 1–5 (179 states), evaluation seeds 6–10 (120 states).
  AT6b s7 and AT6c s3 have no states (falsified during the 12 init points); they simply contribute nothing.
- **Replay.** Per spec, seed, router: the recorded state sequence in eval_idx order, 100 router RNGs
  `default_rng(SeedSequence([20100, spec_idx, seed, router_idx, rep]))`. At each state the router chooses among the
  valid children with child outcomes hidden, then updates only on the chosen child's ρ (r = 1[ρ_child < ρ_parent − 1e-9]).
  The next state uses the recorded oracle parent. History is reset per campaign.
- **Metrics.** Report §1.3 (B = strictly better children, E = ties incl. the choice; mean rank B+(E+1)/2;
  top-k = clip((k−B)/E, 0, 1), k = 1, 3), averaged RNG → state → seed → spec (macro over the two specs). Also per seed,
  and per spec: edit-key repeat rate (same template as the previous choice), realised child-input duplicate rate (chosen
  child input equal, after clipping and 12-decimal rounding, to an earlier chosen child in the replay), new-best rate
  (chosen ρ < min(all recorded parent ρ so far, earlier chosen children)). Uniform reference: (K+1)/2, 1/K, 3/K exactly.
- **Selection of P (report §1.4, unchanged).** Among pure candidates A–D: minimum two-spec macro mean rank on seeds 6–10;
  tie → max top-3; tie → order B, A, D, C. C is the adaptive-pursuit basic form. E is frozen as the learning comparator.
- **EXP4 η (spec change).** η ∈ {0.005, 0.02, 0.05, 0.1}, chosen by leave-one-seed-out over seeds 1–5 replay: B has no
  fitted parameters, so the held-out score of η in fold s is the macro (over specs present) mean rank of B(η) on seed s;
  CV score = mean over the 5 folds; pick the minimum; ties → the smaller η. B's other hyperparameters are the report
  defaults. The chosen η is fixed before seeds 6–10 are replayed for B.
- **E training (report).** Seeds 1–5 only; mock histories: per campaign 10 fixed RNGs
  (`SeedSequence([20200, spec_idx, seed, r])`) that reveal one uniformly chosen child per recorded state. Loss: softplus
  over strictly ordered child pairs within a parent, mean per parent, mean per (spec, seed) campaign, mean over campaigns;
  L2 = .01 on all parameters (W, b, β); inputs (z and non-binary v columns) standardised on seeds 1–5; init 0; L-BFGS-B,
  max 200 iterations, full batch. Deploy .9·softmax(s) + .1/K; parameters frozen; history features updated online
  (deque of 8 (group, r); recent improvement rate .5 when empty; same-combination ratio = share of deque entries with the
  candidate's group, 0 when empty). Auxiliary: E with time features masked (t0, t1 and the two in-window indicators set 0).
- **F (LinUCB) and G (ridge)** exactly as the report, with §3's feature mapping; standardisation on seeds 1–5, F's numeric
  features clipped to ±3; G: L2 = 1 (intercept unpenalised), target and inputs standardised on seeds 1–5, each oracle state
  weight 1 (1/K per child), online observation weight 1, ε = .1 uniform else argmin predicted ρ.
- **Auxiliary offline rows (not decisive).** P-flat (P with F1–F5 rows uniform), B with weights fixed at h = 0, B without
  J; and the spec's two extra metrics:
  - **SP\*** = add-one-smoothed frequency over the 480 (condition, signal, interval, statistic, direction) cells of the
    seeds 1–5 oracle-best edits (condition = the parent's deciding atom, argmax of (−m0, m1); exact ρ ties split 1/n);
    a candidate's score = Σ_c P(c, its cell); choice = argmax (router-RNG tie break). Mean rank on seeds 6–10 =
    "고정 라우팅의 천장".
  - **Logistic router on the Laya table only:** features = the 10 values log L_f^c(i) (f = F1..F5, c = p0, p1),
    standardised on seeds 1–5; label = child is an oracle-best of its state; L2-regularised logistic regression
    (objective ½‖w‖² + Σ logloss, i.e. C = 1, intercept unpenalised), trained on seeds 1–5; choice = argmax probability.
- **Latency (report 지연 합격 기준).** On the execution PC with `.venv-bench` Python/NumPy (no installs), thread settings as
  used by campaigns, 100 warm-up + 10,000 timed route+update calls (candidate feature/advice build included,
  `perf_counter_ns`), cycling seeds 6–10 states; median and p95 in ms; pass p95 ≤ 100 ms. If the PC is unreachable, the box
  is used and this is logged.

## 5. R2 online (fixed now; starts only after v18 L ends; ≤ 4 lanes)
Report §2 table verbatim: seeds 10001–10080 for both specs (unused: `results/laya_v20/R0/seed_check_10001_10080.md`),
arms U, P, P-flat, E (P-flat merged with U if P-flat ≡ U, i.e. if P = B), shared Sobol-12 init and order, budget 100,
top-4 parent rotation of the v13 Stage-3 U loop, PCHIP + clipping, the §1 generator and δ stream, separate RNGs for init,
parent ties, proposals ((seed, step, slot)) and router; early stop for all arms if the init finds ρ < 0. Confirmatory:
per spec, one-sided paired sign tests P vs U and P vs P-flat, D = TTFF_comparator − TTFF_P, p = Pr[Binom(W+L, .5) ≥ W],
W+L = 0 → p = 1, one Holm family of up to 4 (2 if merged), α = .05. Verdict sentences exactly as the report's
"판정 문구". E is exploratory. Logging as the report's "기록" row. The R2 runner and its launch plan are committed
before its first campaign.

---

## Addendum 1 (user t586u, 2026-11-30 11:16 PST) — exploratory R2 arm LOGIT (R1 결과를 본 뒤 추가한 탐색적 분석)
Appended before any R2 campaign; sections 0–5 above are unchanged. **The R2 decision structure is unchanged**: arms
U, P = C, P-flat = C-flat, E; one Holm family of 4 (P vs U, P vs P-flat, per spec); verdict sentences as the report.
- **Arm LOGIT** (exploratory, outside the decision family, never entered into Holm): the deviation-[13](ii)
  "LR-desc+Laya" logistic router, trained per spec on seeds 1–5 oracle states; frozen parameters and per-template
  scores in `results/laya_v20/R2/logit_frozen.json` (sha256 `dc7e536e03568a8270a755e6e111ad03ec6c28d49bf6f26dcc44df6a442b19d0`), produced by
  `experiments/laya_v20/r1x_offline.py`. Choice at each step: sample from 0.9·softmax(score over the current pool of
  effective candidates) + 0.1/K (`experiments/laya_v20/routers_x.StochScore`); no online update.
- Same controls as the other arms (§5): seeds 10001–10080 per spec, shared Sobol-12 init and order, budget 100, top-4
  parent rotation, the U-arm generator and δ stream, early stop if the init finds ρ < 0. Router stream for LOGIT:
  SeedSequence([20510, spec_idx, seed, step]) (used nowhere else).
- Scheduling: LOGIT campaigns are queued after every decision-arm campaign of R2, so they never delay the decision
  family. MATLAB order unchanged: v18 L > v19 E2 > v20 R2 > v19 E5; ≤ 4 R2 lanes. Extra cost ≤ 2 × 80 × 100 = 16,000 sims.
- Reporting (descriptive only): successes/80, mean TTFF (101 censored), median paired TTFF difference and W/L/T vs U and
  vs C per spec, with unadjusted one-sided sign-test p labelled "exploratory, not in the Holm family". No verdict
  sentence is attached to LOGIT.

---

## Addendum 2 (user t590u, 2026-11-30 12:46 PST) — exploratory R2 arm C-BASE (R1 결과를 본 뒤 추가한 탐색적 분석)
Appended before any R2 campaign; sections 0–5 and Addendum 1 are unchanged. **The R2 decision structure is unchanged**
(U, P = C, P-flat = C-flat, E; one Holm family of 4).
- **Arm C-BASE** (exploratory, outside the decision family, never entered into Holm): router C (adaptive pursuit basic
  form, report §"C · AOS", identical code `experiments/laya_v20/routers.AOS`) with the **base-Laya** expert table
  `results/laya_v6/direct_edit/tables/l0_base_table.jsonl` (sha256 a51f1500ee328019dded3bfc87b8f02826c5cfffa68e8be2d4c2475e36fa63fb)
  in place of the S1 table; support and group prior computed exactly as §3 (same scaling as offline C-baseLaya,
  deviation [19]). Frozen per-spec tables (templates, supports, groups, prior m_g) in
  `results/laya_v20/R2/cbase_frozen.json` (sha256 `b12e55c175e141271109e0c78cbea842dd96c9ee9c6add052ece60dcbb6dca2c`), produced by `experiments/laya_v20/r1x3_offline.py`.
- Same controls as the other arms (§5): seeds 10001–10080 per spec, shared Sobol-12 init and order, budget 100, top-4
  parent rotation, the U-arm generator and δ stream, early stop if the init finds ρ < 0. Router stream:
  SeedSequence([20520, spec_idx, seed, step]) (used nowhere else).
- Scheduling: queued with LOGIT after every decision-arm campaign of R2 (never delays the decision family). MATLAB order
  unchanged: v18 L > v19 E2 > v20 R2 > v19 E5; ≤ 4 R2 lanes. Extra cost ≤ 16,000 sims.
- Reporting (descriptive only): successes/80, mean TTFF (101 censored), median paired TTFF difference and W/L/T vs U and
  vs C-flat per spec, with unadjusted one-sided sign-test p labelled "exploratory, not in the Holm family". No verdict
  sentence is attached to C-BASE.
