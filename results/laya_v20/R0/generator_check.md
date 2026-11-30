# v20 R0: candidate-generator check (2026-11-30 ~11:03 PST) — PASS

Question (spec R0): is the report's 16-candidate generator the same uniform generator as the U arm, or are candidates
produced by Laya?

Report: "후보 발생기는 기존 구현을 동결하고 16개 *실현된* 후보 중 하나를 고른다" (계약), and the control row of §2
fixes the "16개 후보 생성기" shared across arms.

Code trace (box repo at d1694e7d):
- v17 A arm **U** (`experiments/laya_v17/a_run.py`) and v13 Stage-3 U (`experiments/laya_v13/pc_stage3_run.py`) both
  call `pc_stage3_run.generate_step_candidates(spec, seed, step, parent_u, taken)`:
  δ = U(0.1, 0.3) from `SeedSequence([13200, spec_idx, seed, step])`, templates = `laya_v7.exp2_candidates.candidates(spec)`
  (fixed list: {throttle, brake} × cells C1 (2,1,[0,25],mean), C2 (4,1,[0,12.5],mean), C3 (4,2,[12.5,25],mean),
  C4 (1,1,[0,50],slope) × direction {+1, −1} = 16), each realised by `laya_v5.router_arch.apply_edit`
  (deterministic knot shift + clip) and kept if `check_edit` says effective and the input is new. U then draws uniformly
  (stream 13300) among the kept candidates.
- `apply_edit` / `check_edit` are pure NumPy input transforms; neither, nor `candidates()`, calls Laya, an LLM, or any
  probability table. (The S1 table enters `exp2_candidates` only in `s1_weight`/`plan_parent`, i.e. the v7 EXP2
  diagnostic, not in `generate_step_candidates`.)
- The offline oracle states used by R1 (v9 OR-BEST, `laya_v9/oracle_v9.py`) use the **same templates, apply_edit and
  check_edit**; only the δ stream (`DE.STREAM["MAG"]`) and the parent rule (v6 rounds) differ, which affects which states
  exist, not how candidates are made.

Verdict: candidates are not produced by Laya; the generator is the frozen U-arm generator. Proceed (not the STOP case).
