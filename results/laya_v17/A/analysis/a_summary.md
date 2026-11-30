# Laya v17 part A results (official)

AT6b / AT6c only. Counterexample = official ρ < 0; TTFF = 101 if none in 100.
Analysed 2026-11-30 08:39 PST (America/Los_Angeles) from the complete PC logs (`results/laya_v17/A/`, 140/140 `.done`).
Script: `python -m experiments.laya_v17.a_analyze`. No interpretation rule or pair was changed.

All 140 preregistered campaigns finished. Last campaign: AT6c R3 seed 30 at 2026-11-30 00:06:48 PST.
No jsonl / `campaigns.jsonl` TTFF mismatch; no jsonl without `.done`; no watchdog quarantine.
No mid-campaign `t_wall` gap ≥ 5 min. The later overnight sleep (watchdog idle stamps 03:57–10:36 CST = 01:57–08:36 PST) was after A had already finished, so A wall-clock values are not inflated by that sleep.

## Per-arm successes and mean TTFF (pooled, as pre-registered)

| arm | n | successes | mean TTFF | fresh-start sims | exhausted-parent events | entropy (pooled, bits) | entropy (campaign-mean, bits) | same-as-prev (pooled) | same-as-prev (campaign-mean) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| U | 40 | 28 | 58.15 | 0 | 0 | 3.9900328010598587 | 3.456938634019788 | 0.06437534097108565 | 0.053010935583042665 |
| U-D | 40 | 27 | 71.83 | 201 | 201 | 3.993421627885706 | 3.6548971734037017 | 0.0642791551882461 | 0.0642916430902859 |
| R3-D | 40 | 14 | 77.55 | 11 | 11 | 3.5530122203505674 | 2.8097610375547215 | 0.12886996904024767 | 0.11687332579185152 |
| R3 | 20 | 10 | 63.65 | 0 | 0 | 2.6301852257677862 | 1.498082527905012 | 0.5880626223091977 | 0.609027174088026 |

## Per-spec successes and mean TTFF (same logs; display only, not a new test)

| spec | arm | n | successes | mean TTFF |
|---|---|---:|---:|---:|
| AT6b | U | 20 | 15 | 57.55 |
| AT6b | U-D | 20 | 12 | 77.35 |
| AT6b | R3-D | 20 | 5 | 86.75 |
| AT6b | R3 | 10 | 6 | 56.6 |
| AT6c | U | 20 | 13 | 58.75 |
| AT6c | U-D | 20 | 15 | 66.3 |
| AT6c | R3-D | 20 | 9 | 68.35 |
| AT6c | R3 | 10 | 4 | 70.7 |

## Primaries (Holm over 2, paired two-sided sign test on TTFF; both-101 ties excluded)

Seeds 21–40, both specs pooled as 40 pairs. W = R3-D faster (smaller TTFF). Pass if Holm p < 0.05.

- **Primary 1  R3-D vs U-D**: W/L/T = 10/20/10 (n_tested=30), p = 0.0987371, Holm p = 0.0987371, **FAIL** (pass = False).
- **Primary 2  R3-D vs U**: W/L/T = 9/21/10 (n_tested=30), p = 0.0427739, Holm p = 0.0855479, **FAIL** (pass = False).

Neither primary passes. (Raw p for primary 2 is < 0.05 before Holm, in the direction of R3-D being slower: L = 21, W = 9.)

## Auxiliary (descriptive, not a verdict)

- **R3-D vs R3 (seeds 21–30, 20 pairs)**: W/L/T = 2/9/9 (n_tested=11), p = 0.0654297. W = R3-D faster.
- **U-D vs U (seeds 21–40, 40 pairs)**: W/L/T = 9/24/7 (n_tested=33), p = 0.013531. W = U-D faster.
- Edit-type Shannon entropy and same-as-previous-step rates are in the pooled arm table (pooled and campaign-mean, as pre-registered). Fresh-start simulations and exhausted-parent event counts are also there (U and R3 have none, because device D is not applied to those arms).
