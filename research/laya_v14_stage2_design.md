# Laya v14 Stage 2 design (NOT RUN — awaiting 윤주 님's confirmation)

Trigger: v14 protocol section 6, "If any router passes". The only passing router is **R3** (v13 fine-tuned Laya). R5 and R6 failed, so no v14-native router enters Stage 2.

## Default plan (protocol section 6)
- **Seeds and specs:** new seeds 21–30 on AT6b and AT6c, giving 20 campaigns per arm. They do not overlap v9 (1–10) or v13 Stage 3 (11–20).
- **Arms:** U, A (GP), R3. Budget 100, stop at the first ρ < 0, TTFF censored at 101. The structure matches v13 Stage 3: Sobol-12 initial design shared across arms (CRN), v6 parent pool of the 4 lowest-ρ points, and v7 16-candidate edits.
- **R3 router:** rank-1 candidate from order-symmetrized pairwise scoring. That is 240 ordered pairs per step when there are 16 candidates.
- **R3 checkpoint:** v13 requires retraining on all seeds 1–10 before a Stage 3 arm. The same retrained checkpoint would be used here, so it is shared with the pending v13 Stage 3 R arm.
- **Tests:** paired sign tests, ties dropped, Holm-corrected over the family R3 vs U and R3 vs A.
  - R3 vs U: R3 faster with p_Holm < 0.05.
  - R3 vs A: R3 faster with p_Holm < 0.05 AND FR(R3) ≥ FR(A).

## Cost estimate
Measured rates:
- R3 training: 24,039.5 s for 42,362 items, or 0.5675 s/item.
- Laya scoring: about 36 ordered pairs/s, about 6.4 s per 16-candidate step.
- MATLAB: v13 Stage 3 took 3,477 sims in about 55 min wall, about 1 s/sim.

| Item | Amount | Time |
|---|---|---|
| R3 retrain on seeds 1–10 (shared with the v13 R arm) | 70,158 items × 4 epochs | ~11.1 h GPU |
| MATLAB sims, 3 arms × 20 campaigns | ≤ 6,000 cap (expected ~3,500, based on v13) | ~1 h |
| R3 Laya scoring in campaigns | ≤ 88 steps × 20 = 1,760 steps × 240 pairs (≤ 422k questions) | worst ~3.2 h, expected ~1.6–2 h |
| LLM API | 0 | – |
| **Total** | | **~13.5–15.5 h, almost all GPU** |

- **If the v13 Stage 3 R arm (seeds 11–20) runs on the same checkpoint:** add ≤ 2,000 sims and about 1.5–3 h GPU. Combined, that is roughly 15–18.5 h.
- **Optional R3 cross-spec checks (v13 protocol):** about 11.1 h more GPU (6.4 h + 4.7 h training, plus about 35 min scoring).
- **If R6 were in Stage 2 instead:** the same 240 questions per step at about 6.4–6.6 s/step, with no training. It failed, so it is not included.
- **Before starting:** check that the PC is on AC power with sleep disabled. Every step must be resumable; the scorer and stage runners already resume from checkpoint files.
