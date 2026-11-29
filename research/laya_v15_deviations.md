# Laya v15 deviations log (shared by parts A and B; append only, timestamped)

## 2026-11-27 11:50 CST — [B] pre-start eval-spec check (df89e44)
- Check: `research/eval_spec_selection.md` at commit `df89e44` lists `AT51` and `AT54` **only in §4 "Excluded Specs &
  Benchmarks"** (reason given there: flat 0.5 robustness, redundant with AT52/AT53 for external comparison). They are not in
  §1 dev, §2 final confirmation/held-out, or §3 external comparison. `AT6b_thr`, `AT6c_thr`, `AT6b_ren`, `AT6c_ren` do not
  appear in that file.
- The B executor stopped and asked, because the literal stop rule ("if AT51/AT54 ... appears there") was met.
- Decision by 윤주 님, 2026-11-27 11:47 CST: "제외 목록에 있는 건 괜찮으니 B 진행해줘. 이 판단은 deviations에 적어줘" —
  appearing only in the Excluded list does not trigger the stop rule; part B proceeds.
- Also noted: an earlier draft brief (step-1-only feasibility doc `research/laya_at5x_explore.md`) was superseded by the v15
  spec before anything was written; that file was never created or committed, and no AT5x simulation had been run.

## 2026-11-27 12:05 CST — [A] pre-start notes (before any part A simulation or API call)
- **Cost cap:** her A spec says $50 total; the session gpt-5-mini cap is $60 with ≈ $19.26 already spent, so A1 uses a
  hard cap of **$40** (no new campaign once spent + $1.2 × (running + 1) would exceed $40). Reason: stay inside the $60
  session cap she set. Expected A1 spend from v2-final §15 (same 4 specs, 40 campaigns, seeds 1–10): ≈ $5.7.
- **LLM-F config:** the four variant specs were already added to LLM-F in v2-final §15
  (`llm-falsifier/archcomp/autotrans_contam_specs.py`, same as `experiments/sf/pc/autotrans_contam_specs.py`), with
  neutral `_ren` input descriptions and no output descriptions. Part A reuses it unchanged instead of adding new code.
- **Prior variant data:** LLM-F already ran these four variants at seeds 1–10 in v2-final (`results/raw/v2_contam_b3`,
  exp-surrogate-falsif a0acacc). Part A runs only seeds 11–20 as specified; seeds 1–10 are neither pooled nor rerun.
- **LLM-F vs SUT ρ pre-flight:** done on 3 logged inputs per variant spec from v2_contam_b3 (LLM-F's own ρ from the
  same script and commit) instead of 3 new LLM-F calls, so it costs no API calls.
- **A2 RNG streams:** the v13 U loop is called with the base spec name (AT6b/AT6c), so the streams match the v13 U runs
  (common random numbers); only the SUT's ρ is the `_thr` requirement.
- **Order:** A1 lane 1 starts first, then A2, then A1 lanes 2–3, all behind the RAM / MATLAB-count / ② step-rate gates.
- **RAM at 11:42 CST:** 6.0 GB available (< 8 GB rule) and commit 54.9 / 61.6 GB, before any v15 MATLAB process. So
  MATLAB work waits behind the RAM gate (available − 2.5 GB per engine ≥ 8 GB).

## 2026-11-27 11:55 CST — [A] time-stamp correction and launch state
- The previous [A] entry's "12:05 CST" heading is wrong; it was written at about 11:50 CST (PC clock). No content change.
- Pre-launch `_ren` leak check on the v2-final `_ren` prompt files (seeds 1–10, same LLM-F script): 0 hits of the word list
  in all 20 `_ren` prompt files (responses: "shift" 1–2 times in 5 files, the model's own wording). `_thr` prompts carry
  the real names, as intended. File: `results/laya_v15/A/leak_precheck_v2_s1_10.json`. No template change needed.
- Orchestrator (`a_orchestrator`, PC pid 25568 → 28528) started 11:52 CST in gated mode; at start it waits on the RAM
  gate (available 6.9 GB, commit headroom 7.2 GB). No MATLAB process or API call from part A so far. The orchestrator
  was restarted once at 11:52 (log de-dup fix, before anything launched).

## 2026-11-27 21:10 CST — [A] orchestrator paused and patched (v15.1); ② restarted at micro-batch 1
(Authorised by 윤주 님, 2026-11-27 21:01 CST. Protocol docs untouched; no A1/A2 result or analysis rule changed.)
- **Why:** the ② cross-spec training (v13 Appendix A, step 2b) ran at ≈2.95 s/micro-step (normal 0.284) because an unrelated
  `cmd.exe` process (pid 66324, later 23288; started by a SYSTEM scheduled task `\Microsoft\Windows\Google\GoogleUpdateTaskSYSTEM`,
  not by our scripts) holds ≈1.5 GB of the 8 GB GPU, so ② spilled into shared memory. That process was not killed (source not ours;
  reported to 윤주 님). ② has priority over v15. Also found: the orchestrator's ② baseline (0.3393 step/s) had been measured in the
  slow phase, so it could never have protected ② (threshold 0.305 step/s vs a normal ≈3.5 step/s), and it read a fixed log path.
- **② change (not a v15 protocol item):** chain `gpu_chain_nov27` (pid 54980) and training (21952/69680) were stopped at 21:02:55 CST at
  epoch 2 step 50 (the epoch-1 weights-only `checkpoint_latest` has no optimizer/scheduler state, so no resume). The partial dir was
  renamed `results/laya_v13/r3_ckpt_at6b_s1_5.partial_ep1_stopped_20261127T2102`. ② restarted from scratch 21:03:37 CST via the NEW
  script `gpu_chain_nov27_restart.ps1` (original untouched), steps 2b→3→4, log `s2b_train_restart.out`, with `--micro-batch 1`
  (trainer sets grad_accum = 32 // micro_batch = 32, so the effective batch stays 32 and the 3,140 optimizer updates are unchanged).
  Same data/seed/config otherwise; micro-batching changes only floating-point summation order/padding. Measured 0.300 s per
  micro-step = 3.33 items/s (the old normal at micro-batch 2 was ≈7 items/s), i.e. ≈2× slower per item than normal, ≈8.4 h in total.
- **Orchestrator pause:** no pause switch existed, so the orchestrator (pid 28528, launcher 25568) was stopped at 21:05 CST while
  A1 `AT6b_ren` s11 (pids 17336/5800) and A2 (52572/20092) were running; both children were left alive (the orchestrator does not
  own their lifetime on Windows). A1 finished before the pause: `AT6b_thr` s11, `AT6c_thr` s11 (both with `.done`). No campaign was
  started between 21:05 CST and the relaunch.
- **Fixes (commit "v15.1 orchestrator", `a_orchestrator.py` + `tests/test_v15_orchestrator_fix.py`, 5 MATLAB-free tests):**
  (a) the ② baseline is re-measured only after the (new) training log has run a 10 min warm-up and 15 min of steps, and is reset when
  the newest log changes; rate = micro-steps × micro_batch (parsed from the log header) so a micro-batch change cannot fake a slowdown;
  (b) the training log is the newest `s2b_train*.out` in `results/gpu_chain_nov27`, not a fixed path; (c) while ② is training
  (log written within 20 min and no step-2 `.DONE`), the total number of `MATLAB.exe` on the PC is capped at 2 (counted across all
  jobs); the normal cap 5 applies again when ② stops; (d) on start, still-running A1/A2 children are adopted by command line instead
  of being relaunched, finished campaigns are skipped by their `.done` files as before; (e) `results/laya_v15/A/PAUSE` blocks new launches.
  The 0.9× slowdown rule, cost cap ($40), gate order and A1/A2 definitions are unchanged.

## [A] 2026-11-27 21:40 CST — v15.2 orchestrator crash fix (Korean console encoding)
(Covered by 윤주 님's standing instruction of 21:22 CST "don't ask, get it running". Protocol docs untouched; no A1/A2 result or analysis rule changed.)
- **What happened:** the v15.1 orchestrator (pid 58788) exited at 21:19:01 CST, right after `END A2 rc=0`. `matlab_count()` read
  `tasklist` output with `text=True` (UTF-8 under PYTHONUTF8), but Korean Windows prints CP949; with 0 MATLAB.exe running, tasklist
  prints a Korean "no matching task" message → UnicodeDecodeError (byte 0xc1) → `stdout=None` → AttributeError in `gate("A1")`.
  It had never triggered before because a MATLAB engine was always running (CSV rows are ASCII).
- **State at crash:** A2 finished (A2_DONE, 20 jsonl). A1 finished: `AT6b_thr` s11, `AT6c_thr` s11, `AT6b_ren` s11; 37 left; $0.340 spent.
  No campaign was running, so nothing was lost or interrupted; between 21:19 and the relaunch no campaign started.
- **Fix (commit "v15.2 orchestrator"):** console output (tasklist, PowerShell process list) is captured as bytes and decoded with the
  locale code page → cp949 → utf-8 (never raising); `gate()` and `poll_train()` catch any exception, log a WARNING and retry at the next
  poll instead of exiting. New test `tests/test_v15_orchestrator_cp949.py` (4 tests). Finished campaigns are skipped by `.done` /
  `A2_DONE` exactly as before; nothing is rerun.

## [A] 2026-11-28 13:21 CST — RAM floor 8192 → 4096 MB after ② ended
(Authorised by 윤주 님, 2026-11-28 13:17 CST, t555u. Protocol docs untouched; no A1/A2 or B result or analysis rule changed.)
- **Change:** the G3 free-RAM-after-new-engine floor is lowered from 8192 MB (8 GB) to 4096 MB (4 GB). The check is `available physical RAM − ENGINE_MB (2500) ≥ RAM_FLOOR_MB (4096)`; if it is not, no new lane is started. Running campaigns are never cut. The commit-charge gate is unchanged (`available commit ≥ 2 × ENGINE_MB`). The same 4 GB floor is applied to v15 B launches (a new B lane is not started if free RAM after the new engine would be below 4 GB).
- **Reason:** "② 종료로 규칙 목적 소멸". The 8 GB rule existed to protect ② training; ② finished 08:52 CST.
- **Code:** `experiments/laya_v15/a_orchestrator.py` constant `RAM_FLOOR_MB = 4096` (was a hard-coded 8192); test `tests/test_v15_orchestrator_fix.py::test_ram_floor_g3`.

## [A] 2026-11-28 13:24 CST — G4 must not block after ② DONE on an orchestrator restart
(Covered by the same t555u restart of the v15 A orchestrator. Protocol docs untouched.)
- **What happened:** after copying the v15.3 RAM-floor orchestrator and restarting it (new pid 22052, 13:24:07 CST), it adopted the running A1 campaign (`AT6b_thr` s16) correctly, but then waited on `G4 measuring baseline items/s`. `TrainRate.poll()` had stamped `last_change=now` from the already-finished `s2b_train_restart.out`, so `stopped()` (which only looked at `last_change`) stayed false for 20 minutes even though `s2_train_r3_at6b_s1_5.DONE` exists and `running()` was already false. New A1 lanes would have been stuck until then, so the 4 GB floor would not have taken effect.
- **Fix:** `TrainRate.stopped()` is now `not running()` (DONE marker, missing log, or log idle ≥ 20 min), so G4 is skipped whenever no ② trainer is running. Reason: "② 종료로 규칙 목적 소멸". Test `test_stopped_follows_running`. Cost cap ($40) and MATLAB cap 5 are unchanged.
- **s16 relaunch during the G4-fix restart (13:26:03 CST):** the first v15.3 orch (pid 22052) had adopted `AT6b_thr` s16 (pid 67544). The second restart (pid 50632, logs `orch_v153b_*.log`) deployed the `stopped()` fix. By then pid 67544 was gone and no `.done` file existed, so the new orchestrator started s16 again (13:26:05) instead of adopting it. The first attempt had no `evals.jsonl` (still on the first LLM call); that in-flight call may still have been billed. The new s16 was left running (not killed). Finished campaigns were not rerun. Cost cap $40 and MATLAB cap 5 unchanged.

## 2026-11-28 23:38 CST — [B] post-hoc (a) completion: deterministic replay of 64 unscored unique `_thr` LLM-F proposals
(Authorised by 윤주 님, 2026-11-28 23:37 CST, t559u. Protocol docs untouched; v15 A verdict rules unchanged. This is a descriptive post-hoc analysis, not a new verdict.)
- **Why:** 궤적 미저장으로 재생 필요. A1 `_thr` campaigns logged only the 10-d input and the scalar ρ under `_thr`. Intermediate trajectories were not saved (LLM-F's report CSV stores only the final, already-falsifying `_thr` trace of each campaign). Completing post-hoc (a) — the count and first-appearance of proposals that falsify the original spec but not `_thr` — therefore requires a deterministic MATLAB replay of the **64 unscored unique** logged `_thr` LLM-F inputs (89 logged evals minus the 20 final `_thr` counterexamples already rescored from their report CSVs, minus 4 non-falsifying proposals already scored from matching A0 rows, minus 1 repeated input). Inputs are used exactly as logged. No LLM calls. The same trace is scored under both the original spec and `_thr`.
- U already has a complete log-only baseline from A2 atom margins (16/1,104 = 1.4%, first-appearance median 25) and is not rerun.
