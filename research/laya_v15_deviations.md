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
