# Laya v19 deviations (append-only)

Each entry: time stamp (PST, UTC−8), what differs from `research/laya_v19_protocol.md` or from the spec (t580u), why.

[0] 2026-11-30 10:55 PST. Spec "실행 순서 2" says the GPU is used for B' scoring and for the v18 S Laya start-point
ranking while E2 runs. v18 S was cancelled by the user (t578u, "S는 하지마"), so the S start-point ranking slot is not
used. B' scoring had already finished (handled outside v19).

[1] 2026-11-30 10:52 PST. Correction of entry [0]: its time stamp "10:55 PST" is wrong; it was written at 10:28 PST
(commit ddb8f8c3). Content unchanged.

[2] 2026-11-30 10:41 PST. Correction of entry [1]: its time stamp "10:52 PST" is also wrong; it was written at
10:36 PST (commit b19f626e). From now on every stamp is read from the clock before writing.

[3] 2026-11-30 10:41 PST. E2 lanes: the spec says 3–4 E2 lanes in parallel with L. At launch (10:37 PST) v18 L ran 4
campaigns (4 MATLAB engines; user rule ≤ 5) with about 7.9 GB available RAM, so only **1** E2 lane fits
(5th engine; RAM − 2.4 GB ≥ 4 GB). L is not reduced (L has priority; parent instruction). The E2 orchestrator
(`sil_bench_laya_v19_E2` scheduled task, `control.json` max_lanes 1) adds lanes only through the §0 gates; raising
max_lanes is possible once L finishes. Label definitions, plan and seeds are unchanged; only wall time is affected.

[4] 2026-11-30 10:58 PST. User t584u: one auxiliary, non-decisive E4 metric is added — R3 scored with the 5C model
summary and without the SEARCH STATE block ("R3-5C"), compared with R3 (L4) on seeds 6–10 mean rank, to separate the
summary-shortening effect from the R7 results. Added to the protocol's E4 section as a marked addendum (the protocol
text is otherwise unchanged; no existing rule altered; not used for model choice, scoring method, or any verdict).
Also from t584u: the earlier "hold v19 GPU training" note (v20 prompt) is cancelled; E3 proceeds after E2 as planned.
MATLAB order per user: v18 L > v19 E2 > v20 R2 online > v19 E5 online.

[5] 2026-11-30 11:02 PST. User t585u: v18 L drained from 10:59:57 PST so E2 can use the freed MATLAB slots
(see `research/laya_v18_deviations.md` entry [L], same time). E2 `control.json` max_lanes 1 → 5; the E2 orchestrator
reads it live (heartbeat showed max_lanes 5 at 11:00:23 PST) and adds a lane per freed slot through its gates.
L resumes automatically when E2_DONE exists (watcher task `sil_bench_laya_v19_L_drain_watcher`, latest 2026-12-01
12:00 PST). E2 labels, plan and rules unchanged.

[6] 2026-11-30 12:46 PST. PC suspended (no reboot; last boot 2026-11-14) from about 11:30 to 12:44 PST: the E2 lane's
state 88 (AT6b_s5_e20) shows wall 4,466 s, and every heartbeat (E2, L, watcher) has a 74-minute gap. All processes
resumed by themselves (E2 orchestrator pid 9052, worker pid 67008, watcher pid 46676); nothing restarted, nothing
rerun. State 88 is a normal completed state (the suspension only lengthened its wall time; labels unaffected).
Power plan (read-only): sleep on AC = never, on battery = 180 s, hibernate never; the PC has a battery (on AC at
12:45 PST). Settings not changed.

[7] 2026-11-30 15:40 PST. E2 finished at 15:21:30 PST (499/499 states, 32,439 sims). No deviation in the labels; the
121 fewer simulations than planned are within-lane cache hits of identical inputs as the protocol allows
(`results/laya_v19/E2/verification.md`). For the E3 training JSONL the R3 trainer `experiments/laya_v13/pc_stage2_train.py`
is used unchanged (`--micro-batch 2`, as R3), so the config is identical by construction.

[8] 2026-11-30 15:48 PST. E3 started: scheduled task `sil_bench_laya_v19_E3` (chain pid 38984; build → R7a → R7b,
`experiments/laya_v19/pc_e3_chain.py`). PC-built JSONLs match the box build: R7a 77,444 rows (38,722 pairs, 379 states,
sha256 e9cf454e…), R7b 77,376 rows (38,688 pairs, sha256 9da87a44…). R7a training (pid 33296) started 15:39:23 PST,
steps advancing (~4.6 steps/s at 15:46–15:48 PST); GPU memory 7.8 / 8.15 GB (2.4 GB of it held by desktop apps; no
other GPU job; R3 server not running). Correction: entries [7] here and [L3] in v18 carry "15:40 PST" but were
written at 15:37 PST.

[9] 2026-11-30 17:35 PST — E3 speed monitor; checkpoint request; speed correction (user t592u).
- Speed monitor (read-only, own pid only): `experiments/laya_v19/pc_e3_speed_monitor.py`, launched by
  `experiments/laya_v19/e3_speed_launch.cmd` as Task Scheduler job `sil_bench_laya_v19_E3_speed` (allowed on battery,
  no time limit; started 17:30:56 PST, pid 58636). Every 60 s it converts the last `epoch e/E step s` line of the
  active `train_r7a.out` / `train_r7b.out` to a global micro-step ((e-1)·ceil(items/micro_batch)+s; the trainer resets
  `step` each epoch) and alerts when both the trailing-10-min and trailing-5-min speeds are < 2.5 steps/s
  (`speed_monitor_config.json`, re-read each minute). Alert file `results/laya_v19/E3/speed_alert.json` (PST time,
  speeds, nvidia-smi query + process table, per-process dedicated GPU memory from Windows counters, AC state),
  history `speed_alerts.log`, heartbeat `speed_monitor_heartbeat.json`. Exits on `E3_DONE`, chain stop, or chain gone.
  Changes no training input or computation.
- Periodic checkpoints for R7b: NOT applied. Neither `experiments/laya_v13/pc_stage2_train.py` (args: train_jsonl,
  out_ckpt, --micro-batch) nor `laya.train.TrainConfig` has a save_steps/save-interval option; `finetune` only writes
  `checkpoint_latest` at each epoch end (already on for R3/R7a/R7b). Adding interval saving would need a code edit, so
  per the user's rule nothing was changed; R7b runs exactly like R7a.
- Speed correction to [8]: the trainer's `step` counts micro-batches (micro_batch 2), 38,722 per epoch for R7a
  (154,888 over 4 epochs). Measured average 15:39–17:26 PST = 10,850 steps / ~6,400 s ≈ 1.7 steps/s, ~1.67 steps/s
  at 17:25–17:26 PST. The PC went from AC to battery at 16:19:34 PST (Kernel-Power event 105); since then the GPU runs
  at P4 with a 50 W enforced power limit (default 80 W) and throttle reason SW Power Cap. R3 trained at 84,724 /
  24,040 s ≈ 3.5 steps/s on AC. The R7a/R7b ETAs in the t592u report (≈01:00 / ≈10:30 Dec 1 PST) assumed ~4.6
  steps/s and are wrong at the current speed (≈25 h per model on battery).

[10] 2026-11-30 18:16 PST — v18 L stopped by user (t595u); see v18 deviations [L4]. The L drain watcher task is
Disabled. No v19 component (E3 training, speed monitor) was touched.

[11] 2026-11-30 18:32 PST — E5 cancelled, replaced by v21; reason: 교수님 설계 "병렬 Laya 출력 + 라우터"에 맞추기 위함 (t600u).
E3 and E4 continue as planned. v21 = R7 as a situational expert inside an EXP4 router together with base-Laya fixed advice
and uniform. v21 is gated on E4: the selected R7's normalized improvement capture > R3's AND its direct-state mean rank
better than R3's. The v21 protocol is written only after E4. The R3 server no longer needs restarting for E5. v18 L seeds
16–30 stay on hold (t599u).

[12] 2026-11-30 18:28 PST — correction: entry [11] carries "18:32 PST" but was written at about 18:25 PST.

[13] 2026-11-30 18:36 PST — E4 analysis rules revised by user t601u (v21 revision part A; replaces the earlier "additions
6–9"). Written BEFORE any E4 result exists or is viewed (E4 has not been run; R7a still training). Supersedes the t600u
gate wording in [11] where they differ.
- A1. The v21 gate and the R7a/R7b selection are both judged on the **one-step label (ρ1)**. R7b is chosen only if it is
  not worse than R7a on the one-step metric (otherwise R7a). (This replaces protocol E4's "lower mean V2 rank, tie → R7b"
  rule for model selection.)
- A2. Two capture metrics are reported: (i) the existing normalized improvement capture; (ii) among states with ≥ 1
  improving candidate (ρ1 < parent ρ), the fraction where the top-1 pick improves on the parent. The number of states with
  no improving candidate is reported separately. Also the expected value of (ii) when the candidate is sampled from A_R7
  (the model's distribution over the candidates) instead of the argmax.
- A3. Direct-state condition: check whether R3 campaigns NOT used for the 200 direct training states exist. If yes, sample
  states from them (campaign-level split), simulate only ρ1 of the 16 candidates to build a validation set, and judge the
  direct-state condition on it. If none exist, mark the condition "undetermined" and gate on A2 only.
  Check result (read-only, 18:35 PST): **they exist** — see [14].
- A4. If reference-view (32-call) scoring is used, report the entropy of A_R7 on the validation states vs all-pairs
  scoring (check whether the scores collapse to near-uniform).
- A5. If possible: in states where R7a and R7b picked different candidates — the R7b child's immediate counterexample rate,
  its top-4 entry rate at that time, and the fraction where it is ahead in the two-step evaluation only because of its
  grandchildren. If the top-4 ρ at that time is not stored, report "not verifiable". E4 is not delayed for A5.
- The v21 plan (parts B–E) is saved as a draft, not the frozen protocol: `research/laya_v21_plan_draft.md`; it supersedes
  the t600u v21 design in [11]. The v21 protocol is committed after E4 and before any v21 run.

[14] 2026-11-30 18:36 PST — A3 check (read-only; box copies of the logs; plan `results/laya_v19/E2/plan.json`). The 200
direct training states came from 14 of the 20 R3-s5 campaigns (127 states) and 30 of the 40 R3-D campaigns (73 states).
R3 campaigns that contributed no training state:
- R3-s5 (v13, seeds 11–20): AT6b and AT6c seeds 12, 14, 20 — 6 campaigns, 29 router steps (13, 7, 0 / 9, 0, 0).
- R3-D (v17 A): AT6b 27, 33, 36; AT6c 22, 29, 31, 35, 36, 38, 39 — 10 campaigns, 345 router steps.
- plain R3 (v17 A, seeds 21–30, 20 campaigns, 1,023 router steps): never a source of states. But 17 of them share
  (spec, seed), hence the same Sobol-12 init and possibly the same early parents, with an R3-D campaign that did
  supply training states. Strictly clean (no training state from the same spec and seed): AT6b s27 (9 steps), AT6c s22
  (88), AT6c s29 (0).
- Strictly clean pool: 19 campaigns, 471 router steps (29 + 345 + 97). So the A3 validation set can be built
  (campaign-level split). It needs MATLAB: per state, a parent re-simulation (for the situation block's atom summary, as
  in E2) plus ρ1 of up to 16 candidates, i.e. ≤ 17 simulations per state (for example 120 states ≈ 2,000 simulations,
  roughly 0.5 h on one lane). Its sampling rule and size are fixed before it runs (not yet: needs a decision, see the
  report), and it runs in the MATLAB order after the current R2 start.

[13a] 2026-11-30 18:43 PST — addendum to [13] (A3 validation set), user t602u, fixed BEFORE any A3 simulation.
1. Size and extraction: from the 19 clean campaigns (471 router steps), ~120 states, stratified evenly by spec, campaign
   and search phase (early / mid / late = child eval index 13–41 / 42–70 / 71–100), at most 8 per campaign. Fixed
   extraction seed: SeedSequence([19400, spec_idx, source_idx, seed, phase]) (19400 unused elsewhere). Allocation: per spec
   a target of 60 spread over campaigns by water-filling with cap 8, then within a campaign over phases by water-filling;
   draws without replacement inside each (campaign, phase) cell. Code `experiments/laya_v19/a3_plan.py`; state list
   `results/laya_v19/A3/a3_states.json` (sha256 115cfc65…), strata `a3_strata.json`; committed before simulation.
   **Result: 101 states, not ~120**: the cap of 8 per campaign binds (most clean campaigns falsified early; capacity with
   cap 8 = 47 AT6b + 54 AT6c = 101), so every clean campaign contributes min(8, its steps). Phases: early 77, mid 16,
   late 8 (most clean campaigns ended before eval 42). Sources: R3-s5 23, R3-D 62, plain R3 16. 1,599 candidates.
2. All 17 ambiguous plain-R3 campaigns (same spec + seed as an R3-D training source) are excluded; the 3 strictly clean
   plain-R3 campaigns (AT6b s27, AT6c s22, AT6c s29) are among the 19.
3. Input reconstruction: the situation block is built from the campaign log up to that step with the E2 code
   (`e1_text.search_record`; atom summary from the parent re-simulation, `e1_text.atom_summaries`, exactly as for E2's
   direct states). Candidates: the actual logged candidate set is used, not a new draw. Note: the logs record the
   candidate count, the chosen child and R3's top-5 local order, but not the candidate inputs themselves; the set is
   therefore reproduced deterministically from the log (parent input, logged δ, the inputs evaluated before that step,
   the frozen generator) and accepted only if it matches the log exactly — δ identical, candidate count = logged
   n_valid_cands, the logged child input is in the set, and for the top-1 R3 arms (R3-s5, plain R3) candidate
   r3_order_local[0] is exactly the logged child. All 101 states passed every check. No random regeneration is involved.
4. Reporting (gate rules stay A1–A2): dead-end states (E2 definition) are counted and their subset ranks reported
   separately, not in the gate (the drawn list contains 0 dead-end states; the clean pool has 4, all in AT6c plain R3 s22);
   campaign-level bootstrap 95% CI for the R7-vs-R3 mean-rank difference, reported only.
5. MATLAB: after R2, before E4; must finish before R7b ends (~18:30 PST Dec 1). If R2 will not finish by Dec 1 morning,
   lanes are split and A3 runs in parallel with R2 (within ≤ 5 engines, RAM ≥ 4 GB). L priority unchanged (seeds 16–30
   on hold, t599u). Cost: 101 parent re-runs + 1,599 candidates = 1,700 simulations (~25 min on one lane).
   Runner `experiments/laya_v19/pc_a3_worker.py` (mock smoke OK: 3 states, 17 sims each, atom summaries built).

[13b] 2026-11-30 19:20 PST — user approval (19:17 PST): A3 proceeds with the 101-state list of [13a] (cap 8 per campaign
binding), and the user confirmed the candidate reconstruction (deterministic reproduction from the log with exact
checks, all 101 passed) as satisfying rule 3. A3 runs automatically after R2: Task Scheduler `sil_bench_laya_v19_A3`
(`experiments/laya_v19/pc_a3_watcher.py`, started 19:18:54 PST, pid 31212; allowed on battery, no time limit) starts
A3 lanes (`pc_a3_worker.py`) when `results/laya_v20/R2/R2_DONE` exists, up to 4 lanes, each only if MATLAB engines + 1
≤ 5, free RAM − 2.4 GB ≥ 4 GB and ≥ 150 s since the last start. Rule 5 implemented as: if R2_DONE is absent at 06:00 PST
Dec 1, A3 starts on 1 lane alongside R2 (raised to 4 once R2_DONE appears). Must finish before R7b ends (~18:30 PST
Dec 1). PC copy of a3_states.json verified (sha256 115cfc65…); PC mock smoke (2 states) OK. Heartbeat
`results/laya_v19/A3/watcher_heartbeat.json`; results `results/laya_v19/A3/states/`, `A3_DONE` at the end.

[13c] 2026-11-30 21:20 PST — v21 gate-failure rule changed by user t608u (21:18 PST), written BEFORE any E4 result
exists or is viewed (E4 not run; R7a still training). Replaces the "v21 runs only if the E4-selected R7 passes the gate"
consequence in [11]/[13] (the gate criteria A1–A3 themselves are unchanged). If R7 fails the E4 gate, v21 still runs with
three arms only: U, FULL (Laya category start, then M−R7 search) and M−R7 (M with the R7 slot replaced by uniform: base
Laya + uniform + uniform). Primary: FULL vs U (two-sided paired TTFF sign test); secondary Holm family of 2: FULL vs
M−R7, M−R7 vs U. If R7 passes, the full v21 design applies (`research/laya_v21_plan_draft.md`, still a draft; frozen after
E4 and the T-25 results, before any v21 run).
**Superseded by [13e] (2026-11-30 22:56 PST): the M-design arms above no longer exist.**

[13d] 2026-11-30 22:42 PST — R7b dropped; E4 and the gate on R7a alone (user t610u, 22:38 PST). Written BEFORE any E4
result exists or is viewed (E4 not run; R7a still training; no result was viewed for this decision).
- E3: R7a keeps training unchanged. **R7b is not trained.** Its GPU time goes to v21 ① (training-free "family Laya with
  state", offline) and ② (conditional family-Laya training plan); see `research/laya_v21_plan_draft.md`.
- Mechanism (PC, 22:39:52 PST): the skip marker `results/laya_v19/E3/train_r7b.DONE` and the note `R7B_SKIPPED.txt` were
  written, using the chain's built-in rule (`pc_e3_chain.py` skips a step whose `.DONE` exists). No process was killed
  and no code was edited. R7a was at micro-step ~43,400 / 154,888 when the decision was made.
- Consequences: `ckpt_r7b` will not exist; `E3_DONE` will mean "R7a finished" only. E4 starts from `train_r7a.DONE` plus
  `results/laya_v19/E3/ckpt_r7a/r3_train_run.json` (not from any R7b artefact).
- E4 and the gate (A1–A3 of [13]) are judged on **R7a alone**. Rules that referred to R7b are read as follows (this entry
  is the only change; the frozen protocol text is not edited):
  - protocol E4 "Models: … R7a, R7b" → R3 and R7a (plus the t584u R3-5C addendum, unchanged);
  - protocol E4 "Online model (fixed): lower mean V2-rank, tie → R7b" and [13] A1 "R7b is chosen only if it is not worse
    than R7a on the one-step metric" → no selection; the E4 model is R7a. The scoring-speed rule is applied to R7a;
  - [13] A4 applies to R7a; [13] A5 (R7a-vs-R7b disagreement diagnostics) → not run;
  - protocol E3 "Order: R7a, then R7b" and [13a] rule 5 "A3 must finish before R7b ends" → the A3 deadline is "before
    E4 starts" (E4 needs A3 for the direct-state condition);
  - protocol §0 purpose (2) "R3 was trained on one-step-ahead labels only": **one-step vs two-step training
    comparison: not evaluated.** V2 metrics in E4 are still reported for R7a as descriptive output.
- Reason (user): the original question is whether a router combines the answers well when several Laya models answer
  different questions; M (a single R7 plus uniform advisers) does not fit that question.
- [13c] (gate-failure branch) was written for the M design and must be revised for the new v21 arms before the v21
  freeze; see the v21 draft §G.

[13e] 2026-11-30 22:56 PST — v21 gate-failure rule for the new arms (user t611u, 22:48 PST); supersedes [13c]. Written
BEFORE any E4 result exists or is viewed (E4 not run; R7a still training). If R7a fails the E4 gate (A1–A3 judged on
R7a alone, [13d]), only the **R7a arm** is dropped; v21 runs U, P, P-fixed and FULL (category start + P). Primary: P vs
U (two-sided paired TTFF sign test); secondary Holm family of 2: P vs P-fixed, FULL vs P. If R7a passes, the v21 design
in `research/laya_v21_plan_draft.md` applies (primary Holm family of 2: P vs U, P vs R7a; secondary P vs P-fixed, FULL
vs P). Also confirmed by the user (t611u): the A3 deadline in [13d] is "before E4 starts".

[15] 2026-12-01 10:50 PST — E4 implementation choices where the frozen text leaves a detail open. Written BEFORE any E4
scoring or E4 result exists or is viewed (E4 not launched; the Defender full and offline scans come first and E4 starts
only after the user says so). The protocol text is not edited; this entry only fixes readings, in advance.
- Start key: `E3/train_r7a.DONE` plus `E3/ckpt_r7a/r3_train_run.json` (and `A3/A3_DONE`), as [13d] says; `E3_DONE` and any R7b
  artefact are not used. R7a facts (information, not a deviation): train_r7a ended 2026-12-01 10:46:20 PST (chain.log
  `END train_r7a rc=0`, `CHAIN DONE`); r3_train_run.json: 77,444 rows, wall 68,794.3 s, peak allocated 6.55 GB, epoch loss
  1.879 / 1.529 / 1.030 / 0.747.
- Code: `experiments/laya_v19/e4_common.py` (prompts), `pc_e4_score.py` (GPU scorer; guard file `E4/E4_GO` created by hand
  after the user's go), `e4_analyze.py` (CPU analysis), `e4_launch.cmd`, `tests/test_laya_v19_e4.py` (fabricated scores
  only). Tested without the GPU: prompts, a CPU smoke with the BASE Laya (1 state, 5 candidates; not R7a, nothing kept) and
  the analysis on fabricated scores.
- R7a prompt = 5C summary + labels.json `parent_line` (identical to the training format). R7a is also scored on the 101 A3
  states (E1 block rebuilt from the logged search record and the A3 parent re-simulation, rule A full no-gain list; text
  verified identical to `experiments/laya_v21/dev_states.py`). All ordered pairs, order-symmetrised, chunk 1, via
  `r3_score_server.score_request` unchanged; tie tag `v19_r7a`. A zero-truncation audit over every planned pair (incl. the
  base-option pairs) runs before scoring; any hit stops the run (E1.4).
- Base-option scoring (scoring-speed rule): per candidate two calls (candidate as A and as B vs `no edit (keep the parent as
  is)`); p_i = mean order-symmetrised probability of preferring the candidate, s_i = p_i / (p_i + q_i) with q_i the same for
  the base option (the normalisation `rank_step` applies to pairs); raw p_i, q_i are stored. Rank by s_i, tie-break
  SHA-256 `v19_base|{state}`. Run on the 120 val states only; rule: use base-option scoring iff mean V2-rank(base top-1) −
  mean V2-rank(all-pairs top-1) < 0.3.
- A_R7 (A2 (ii) expected value, A4 entropy): A_R7(i) = score_i / Σ_j score_j over the state's candidates (the model's
  win-probability distribution; for base-option scoring s_i / Σ s_j). A4 reports the mean entropy / log K, base-option vs
  all-pairs, on the val states.
- Gate (R7a alone, [13d]), literal reading of [11] + [13] + [13d]: G_capture = R7a normalised improvement capture (i) >
  R3's on the 120 val states (R3 from `r3_scores_s6_10.json`); G_direct = R7a mean top-1 ρ1 rank < R3's on the 101 A3
  states (R3 top-1 = candidate `r3_order_local[0]` of the logged R3 order); the gate passes iff both hold. A2 (ii), expected
  (ii), the per-set and per-spec numbers, and the A3 campaign-level bootstrap 95% CI of the R7a−R3 mean-rank difference
  (campaign = source + spec + seed; 10,000 resamples; RNG SeedSequence([19500, 0]), 19500 unused elsewhere) are reported
  alongside; sign tests on campaign means are descriptive only. An A3 candidate without a valid ρ1 counts as +inf (worst).
- R3-5C (t584u addendum): R3 checkpoint `results/laya_v13/r3_ckpt_s1_5`, 5C summary + R3's own PARENT line with its PARENT
  RESULT line (taken from `r3_eval_s6_10.jsonl`), no SEARCH STATE block; option texts asserted identical to R7a's.
- Output files: `results/laya_v19/E4/{r7a_val,r7a_a3,r7a_base_val,r3_5c_val}.jsonl`, `e4_audit.json`, `e4_results.{json,md}`,
  `r7a_scores_for_v21.json` (R7a scores per dev state, the input `dev_eval --r7a` expects).
