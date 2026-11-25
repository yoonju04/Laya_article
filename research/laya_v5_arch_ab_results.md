# S1 hints in GP candidate generation: first-counterexample A vs B — results

Pre-registration: `research/laya_v5_arch_ab_prereg.md` (committed in `b7326fe`, before this campaign).
Scoring uses the locked rules: TTFF right-censored at 101; pooled two-sided sign test on per-seed TTFF
pairs (ties dropped); “S1 helps” only if that test has p < 0.05 with B better **and** no spec has
FR(B) below FR(A) by ≥ 3/30. Settings were not changed after seeing results.

Raw campaigns: `results/laya_v5/arch_ab/main/` (per-spec folders) and
`results/laya_v5/arch_ab/main/campaigns.jsonl`. Numeric summary:
`results/laya_v5/arch_ab/main_scores.json`.

## Run

- **When:** started 1:26:35–1:26:41 PM PST, 24 Nov 2026, on the PC (4 MATLAB lanes, one spec each).
  Last campaign finished at **6:12:25 PM PST** (`CC4` B seed 30). Clock time **4 h 45 min 50 s**.
- **What ran:** specs AT6b, AT6c, CC4, CC5; seeds 1–30; arms A (`B1_gp`) and B (`B1_gp` + 25 % S1
  edit candidates, F6 off); budget 100; stop at first ρ < 0. **240 / 240** campaigns completed.
  AT6a / AT6abc were not run.
- **Table:** the S1 ARCH probability table
  (`results/laya_v5/arch_ab/s1_arch_table.jsonl`, sha256 `496c225c…1bd3a43`). Every B campaign
  records `table_source = S1`.
- **Interruptions:** the PC slept or dropped the agent connection several times (about 1:29–3:11 PM
  PST, and shorter gaps later). The four original MATLAB engines kept their PIDs through the first
  long stall; after 3:11 PM they resumed and finished. Per-campaign `wall_s` is therefore
  **not comparable across arms** (arm A of each seed ran first and absorbed most of the stall).
  Outcome and TTFF are not affected: arm A reproduced the earlier v2 `B1_gp` run on all 120
  campaigns (same outcome and same TTFF on every spec and seed).
- **Errors:** 15,221 simulation attempts, **0 invalid**, **0 duplicates**. No runner crashes. The
  three finished lanes (AT6b, AT6c, CC5) exited on their own after seed 30; CC4’s original MATLAB
  PID 69168 and runner PID 74680 exited after the last campaign. Nothing was killed.

## Per spec and arm (primary numbers)

TTFF mean and median use the pre-registered right-censoring: a budget-exhausted seed is counted as
101. “Falsified only” is shown in parentheses and is *not* the decision metric. Wilson 95 % CIs are
on the falsification rate.

| Spec | Arm | FR | Wilson 95 % CI | mean TTFF (censored) | median TTFF (censored) | mean / median TTFF among falsified |
|---|---|---|---|---:|---:|---|
| AT6b | A | **18/30** | [0.423, 0.754] | 71.90 | 80.0 | 52.50 / 61.0 (n=18) |
| AT6b | B | **19/30** | [0.455, 0.781] | 68.40 | 80.5 | 49.53 / 48.0 (n=19) |
| AT6c | A | **25/30** | [0.664, 0.927] | 59.10 | 52.0 | 50.72 / 51.0 (n=25) |
| AT6c | B | **22/30** | [0.556, 0.858] | 66.03 | 72.5 | 53.32 / 57.0 (n=22) |
| CC4 | A | **1/30** | [0.006, 0.167] | 99.37 | 101.0 | 52 / 52 (n=1) |
| CC4 | B | **1/30** | [0.006, 0.167] | 100.83 | 101.0 | 96 / 96 (n=1) |
| CC5 | A | **30/30** | [0.886, 1.000] | 21.40 | 18.5 | 21.40 / 18.5 (n=30) |
| CC5 | B | **30/30** | [0.886, 1.000] | 23.47 | 18.0 | 23.47 / 18.0 (n=30) |

Paired by seed (B better = smaller TTFF, including 101 for no falsification):

| Spec | B better | A better | ties | FR(A) − FR(B) | ≥ 3/30 drop? |
|---|---:|---:|---:|---:|---|
| AT6b | 10 | 9 | 11 | −1 (B finds one more) | no |
| AT6c | 9 | 14 | 7 | **+3** | **yes** |
| CC4 | 0 | 1 | 29 | 0 | no |
| CC5 | 7 | 10 | 13 | 0 | no |
| **Pooled** | **26** | **34** | **60** | — | — |

## Decision (pre-registered)

- **Pooled two-sided sign test** (60 decisive pairs, 60 ties dropped): B better 26, A better 34,
  p = **0.366**. The point direction favours A, and p is not below 0.05.
- **FR drop check:** AT6c has FR(B) = 22/30 against FR(A) = 25/30, a drop of **3/30**, which meets
  the “≥ 3/30” flag. No other spec has a drop of that size (AT6b is +1 for B; CC4 and CC5 are tied).
- **Verdict: S1 does not help** (neither of the two required conditions holds).

This is a development result on the four pre-registered specs and seeds 1–30. It does not change the
locked criteria, and it does not say anything about later boundary-estimation work.

## v2 side by side (reference only, not part of the A/B test)

These are the existing v2-final campaigns (`results/raw/v2_main`, same specs, seeds 1–30, budget 100).
O3_gp_laya puts base-Laya hints into the GP features and ARD length-scale prior; it does not use the
S1 candidate-generation path tested here.

| Spec | A (this run) | v2 B1_gp | v2 O3_gp_laya | B (this run) |
|---|---|---|---|---|
| AT6b FR / mean TTFF | 18/30, 71.90 | 18/30, 71.90 | **27/30**, 61.73 | 19/30, 68.40 |
| AT6c FR / mean TTFF | 25/30, 59.10 | 25/30, 59.10 | **27/30**, 56.43 | 22/30, 66.03 |
| CC4 FR / mean TTFF | 1/30, 99.37 | 1/30, 99.37 | 1/30, 100.23 | 1/30, 100.83 |
| CC5 FR / mean TTFF | 30/30, 21.40 | 30/30, 21.40 | 29/30, 24.53 | 30/30, 23.47 |

Arm A of this run matches v2 `B1_gp` on all 120 campaigns (outcome and TTFF). That is the expected
sanity check: A is the unchanged v2 GP code path.

## Refill, S1 picks, and time in the editor

On arm B only (120 campaigns):

- S1 slots in the candidate pools: 73,015. Regular-candidate **refill: 49 slots (0.07 %)**. Well
  under the pilot target of 20 %.
- Edit attempts: 85,397, of which 12,431 (14.56 %) were logged as no effective change or duplicate
  and then resampled (up to 5 tries, then refill).
- After the 12-point initial design, the GP picked an S1 edit in **1,001 / 6,361** post-init
  evaluations (15.7 %). Of the 72 B falsifications, **9** came from an S1-edit pick.
- Editor + feature time: mean 0.194 s per round, max 0.461 s (under the 1 s pilot target).

## Notes (not used for the verdict)

- CC4 remains hard for the pool methods, as in v2: both arms found a first counterexample in only
  1 of 30 seeds.
- CC5 is easy for both arms (30/30); most of the 17 decisive CC5 pairs favour A on TTFF, but the
  medians are almost the same (18.5 vs 18.0).
- The 3/30 FR drop on AT6c is exactly the pre-registered flag threshold.
- Per-campaign wall times are omitted from the comparison because of the PC stalls (a few campaigns
  recorded ~10,000 s of clock time while the machine was asleep). Simulation and TTFF accounting
  were unchanged, as the exact match of arm A to v2 `B1_gp` shows.
