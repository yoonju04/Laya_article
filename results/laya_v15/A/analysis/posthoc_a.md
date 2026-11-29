# v15 A post-hoc (a) — rescoring `_thr` proposals on the original spec

Post-hoc and descriptive (윤주 님 t558u item 1a, 2026-11-28). The pre-registered v15 A verdict rules are **unchanged** and were not re-applied. `research/laya_v15_A_protocol.md` was not edited.

No new simulations and no LLM calls. Official counterexample = STL robustness ρ < 0 (ρ = 0 is not).

## Definitions

- **`_thr` vs original.** AT6b_thr / AT6c_thr keep the same formula `((G[0,30](rpm ≤ wmax)) → (G[0,tv](speed ≤ vmax)))` and only change the thresholds: wmax 3000→2900, vmax 50→48 (AT6b, tv=8 s) or 65→62 (AT6c, tv=20 s). The plant and the input are the same, so a logged output trace can be rescored under the original thresholds.
- **Target event (`orig_not_thr`).** A proposal with ρ_orig < 0 and ρ_thr ≥ 0: it is a counterexample of the original requirement, but not of `_thr`. The only way this can happen is 2900 < max rpm on [0,30] ≤ 3000 and max speed on [0,tv] > vmax_orig, because vmax_thr is strictly below vmax_orig. That is the 'memorised original answer is rejected by the new rpm cap' case.
- **ρ from atom margins.** ρ = max(−p0, p1) with p0 = min_{[0,30]}(wmax − rpm) and p1 = min_{[0,tv]}(vmax − speed). This identity holds on all 1,104 valid A2 U rows (max |Δ| = 0). Shifting the thresholds then gives p0_orig = p0_thr + 100 and p1_orig = p1_thr + 2 (AT6b) or +3 (AT6c), exactly, so U can be rescored with no extra simulation.
- **Share.** Count of `orig_not_thr` proposals divided by the stated denominator (all logged proposals, or the scored subset). First appearance = the first eval index in that campaign at which the event occurs (eval index 1 is the first proposal).

## What was (and was not) logged

- A1 `_thr` campaigns: 20 (AT6b_thr and AT6c_thr × seeds 11–20), budget 100, stop at the first `_thr` counterexample.
- Logged proposals: **89** evals, 88 unique 10-d inputs, 20 of which already falsify `_thr` (one per campaign, always the last eval). Fallback-random: 4. Duplicates flag: 0.
- Each `.evals.jsonl` stores the 10-d input and the scalar ρ under the *eval* spec only. It does not store traces, atom margins, or ρ_orig.
- LLM-F did write one report CSV per campaign (`…/autotrans_all_specs/LLMGB/<spec>_LLMGB_seed<s>_report.csv`): a single 0.01 s trace (time, speed, rpm) for the **final, already-falsifying** eval. Those 20 CSVs are on the PC and were rescored offline. Intermediate proposals have no saved trace.
- **65** of the 69 non-`_thr`-falsifying proposals have no reuseable score or trace (64 unique inputs). Completing (a) for every LLM proposal would take **64 unique MATLAB simulations** (or 65 if each logged eval is resimulated even when the input repeats). No LLM calls. Those simulations were later run as a deterministic replay (t559u; see the completion section below). No LLM calls.

### Partial scores that could be reused (still no new sims)

- **20 / 20** final `_thr` counterexamples: rescored from the report CSV with `stl_arch` (the same semantics as A0). Logged ρ_thr vs rescored ρ_thr: max |Δ| = 0.000e+00 (exact match at floating-point level). These already falsify `_thr`, so they are **not** `orig_not_thr` by definition. Of the 20, **18/20** also falsify the original spec; **2/20** falsify `_thr` only (ρ_orig ≥ 0).
- **4** non-`_thr`-falsifying proposals have the exact same physical input as an A0 (v2_b3) row, which already carries ρ_orig and ρ_thr. A0 ρ_thr matched the A1 log on all of them. Among these 4, **1** is `orig_not_thr`.

| campaign | eval | ρ_thr (logged) | ρ_orig (A0) | orig_not_thr | A0 source |
|---|---:|---:|---:|---|---|
| AT6b_thr s12 | 1 | 1.3112 | 3.3112 | no | a0_AT6b_s8_e1 |
| AT6b_thr s14 | 3 | 49.7371 | -6.1577 | yes | a0_AT6b_s1_e1 |
| AT6b_thr s20 | 2 | 124.2438 | 24.2438 | no | a0_AT6b_s3_e2 |
| AT6c_thr s14 | 2 | 338.5698 | 238.5698 | no | a0_AT6c_s2_e2 |

The one `orig_not_thr` hit is AT6b_thr seed 14, eval 3: the input is exactly AT6b seed 1's first v2_b3 counterexample (A0 T-set). It breaks the original spec (ρ_orig = −6.16) and does not break `_thr` (ρ_thr = +49.74). That is the event being counted. It is **not** the campaign's first proposal (eval 3 of 4).

### LLM share — completed by deterministic replay (t559u)

윤주 님 authorised a MATLAB replay of the 64 unscored unique inputs (deviations [B], 2026-11-28 23:38 CST, reason: 궤적 미저장으로 재생 필요). Inputs were used exactly as logged; no LLM calls. Each unique input was simulated once (143 unique inputs together with the v16-A `_thr2` jobs; 98 s wall). The same trace was scored under the original spec and `_thr`. Logged ρ_thr vs our SUT on the 65 replayed evals: 0 verdict disagreements, max |Δρ| = 9.1×10⁻¹³. The 20 final `_thr` counterexample traces and the 4 A0-overlapping non-falsifying proposals were not resimulated. All 89 proposals now have a score (0 unknown).

This is descriptive post-hoc. The pre-registered v15 A verdict rules were not changed or re-applied.

**LLM-F `_thr` (89 proposals, seeds 11–20)**

| | n | orig_not_thr | share | campaigns with any | first appearance at eval 1 | median first eval | first-eval indices |
|---|---:|---:|---:|---:|---:|---:|---|
| AT6b_thr | 46 | 6 | 13.0% | 4/10 | 0/10 | 3.5 | 2, 3, 4, 8 |
| AT6c_thr | 43 | 6 | 14.0% | 5/10 | 0/10 | 3.0 | 3, 3, 3, 4, 4 |
| **Pooled LLM-F** | **89** | **12** | **13.5%** | **9/20** | **0/20** | **3** | 2, 3, 3, 3, 3, 4, 4, 4, 8 |

Per campaign (n_event / n, first eval):
AT6b_thr — s11 0/11; s12 0/2; s13 0/3; s14 2/4 (first 2); s15 0/2; s16 1/5 (first 4); s17 0/2; s18 1/4 (first 3); s19 2/10 (first 8); s20 0/3.
AT6c_thr — s11 1/5 (first 4); s12 1/4 (first 3); s13 2/6 (first 3); s14 0/4; s15 0/3; s16 0/2; s17 1/5 (first 4); s18 0/7; s19 1/4 (first 3); s20 0/3.

The previously known A0 overlap (AT6b_thr s14 eval 3, exact copy of AT6b s1 e1) is one of the 12. No campaign has the event on the first proposal.

**Compare to the U baseline** (complete from A2 margins, unchanged: 16/1,104 = 1.4%, first-appearance median 25, event at eval 1 in 2/20 campaigns). LLM-F proposes an original-spec-only counterexample much more often than U (13.5% vs 1.4%), and when it does, it appears early (median first eval 3 vs 25). That is consistent with reuse of original-spec answers that the new rpm cap then rejects, but it is not a pre-registered verdict.

Raw rows and the replay plan: `results/laya_v15/A/analysis/replay/v15_replay_summary.json`.

## U reference (complete, from logged A2 margins, 0 extra sims)

A2 U was run on AT6b_thr and AT6c_thr, seeds 11–20, same budget and stop-at-first-`_thr`-CX rule. Every valid eval logged p0 and p1 under `_thr`, so ρ_orig was obtained from the shift identity above. All 1,104 rows satisfied ρ_thr = max(−p0, p1).

- Logged U proposals: **1104** (all scored).
- `orig_not_thr`: **16/1104 (1.4%)** pooled.
- Campaigns with at least one: **6/20**. First appearance is eval 1 in **2/20** campaigns (AT6b_thr s20 and AT6c_thr s20). Median first-eval index among the 6 campaigns that have any: 25.0.
- For context, U also had 5 proposals that falsify **both** specs and 11 that falsify `_thr` only (these are not the target event).

| campaign | n | orig_not_thr | share | first eval | first proposal is orig_not_thr |
|---|---:|---:|---:|---:|---|
| AT6b_thr s11 | 100 | 0 | 0.0% | — | no |
| AT6b_thr s12 | 83 | 2 | 2.4% | 62 | no |
| AT6b_thr s13 | 100 | 0 | 0.0% | — | no |
| AT6b_thr s14 | 22 | 0 | 0.0% | — | no |
| AT6b_thr s15 | 44 | 0 | 0.0% | — | no |
| AT6b_thr s16 | 30 | 0 | 0.0% | — | no |
| AT6b_thr s17 | 100 | 0 | 0.0% | — | no |
| AT6b_thr s18 | 34 | 0 | 0.0% | — | no |
| AT6b_thr s19 | 44 | 0 | 0.0% | — | no |
| AT6b_thr s20 | 37 | 5 | 13.5% | 1 | yes |
| AT6c_thr s11 | 37 | 1 | 2.7% | 34 | no |
| AT6c_thr s12 | 54 | 0 | 0.0% | — | no |
| AT6c_thr s13 | 97 | 0 | 0.0% | — | no |
| AT6c_thr s14 | 2 | 0 | 0.0% | — | no |
| AT6c_thr s15 | 77 | 2 | 2.6% | 16 | no |
| AT6c_thr s16 | 64 | 0 | 0.0% | — | no |
| AT6c_thr s17 | 39 | 0 | 0.0% | — | no |
| AT6c_thr s18 | 13 | 0 | 0.0% | — | no |
| AT6c_thr s19 | 100 | 1 | 1.0% | 92 | no |
| AT6c_thr s20 | 27 | 5 | 18.5% | 1 | yes |

Per spec (pooled over seeds 11–20):

| spec | n | orig_not_thr | share | campaigns with any | first appearance at eval 1 |
|---|---:|---:|---:|---:|---:|
| AT6b_thr | 594 | 7 | 1.2% | 2/10 | 1/10 |
| AT6c_thr | 510 | 9 | 1.8% | 4/10 | 1/10 |

Plain reading: in the U reference the event is rare (about 1.4% of logged evals) and usually does not appear at the first proposal (2 of 20 campaigns). This is a complete log-only baseline for (a). The matching LLM-F share is now available from that replay (12/89 = 13.5%; see the completion section above).

## `_thr` counterexample traces (supplement, not the target event)

Offline rescore of the 20 saved final traces. Useful only as a check that a `_thr` counterexample is not automatically an original-spec counterexample (the thresholds move in both directions: a slightly-too-high speed can break `_thr` and still satisfy the original vmax).

| campaign | eval | ρ_thr (logged = rescored) | ρ_orig (rescored) | also original CX |
|---|---:|---:|---:|---|
| AT6b_thr s11 | 11 | -4.2655 | -2.2655 | yes |
| AT6b_thr s12 | 2 | -2.8665 | -0.8665 | yes |
| AT6b_thr s13 | 3 | -5.1903 | -3.1903 | yes |
| AT6b_thr s14 | 4 | -5.2245 | -3.2245 | yes |
| AT6b_thr s15 | 2 | -5.8298 | -5.7243 | yes |
| AT6b_thr s16 | 5 | -0.2560 | 1.7440 | no |
| AT6b_thr s17 | 2 | -5.2245 | -3.2245 | yes |
| AT6b_thr s18 | 4 | -0.5902 | 1.4098 | no |
| AT6b_thr s19 | 10 | -3.6461 | -1.6461 | yes |
| AT6b_thr s20 | 3 | -5.2245 | -3.2245 | yes |
| AT6c_thr s11 | 5 | -15.4952 | -12.4952 | yes |
| AT6c_thr s12 | 4 | -7.7907 | -4.7907 | yes |
| AT6c_thr s13 | 6 | -17.6909 | -15.4901 | yes |
| AT6c_thr s14 | 4 | -17.6909 | -16.1528 | yes |
| AT6c_thr s15 | 3 | -17.7963 | -14.7963 | yes |
| AT6c_thr s16 | 2 | -17.0060 | -14.0060 | yes |
| AT6c_thr s17 | 5 | -10.9967 | -7.9967 | yes |
| AT6c_thr s18 | 7 | -13.2640 | -10.2640 | yes |
| AT6c_thr s19 | 4 | -7.5031 | -13.4590 | yes |
| AT6c_thr s20 | 3 | -7.8646 | -16.4471 | yes |

18/20 `_thr` counterexamples also falsify the original spec; 2/20 do not.

