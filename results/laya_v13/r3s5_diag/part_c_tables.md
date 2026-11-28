# R3-s5 diagnosis part c — log only (no simulations)

Requested by 윤주 님 (t557u, 2026-11-28 13:19 CST). Nothing here is charged to the Stage 3 budget, and no value flows back into Laya.

## Definitions

- **Same edit:** the v7 exp-2 candidate id (0–15), exactly as in part a (`edit['cand']` for R3-s5 and U; `edit['oracle_cand']` for the v9 oracle). This is the *template* (signal, segment, statistic, direction), not the numeric input. Delta is redrawn every step, so a 'repeat' is a new magnitude of the same edit type on (possibly) a new parent.
- **Same parent:** the same logged `parent_eval_idx` (parent input id). The v6 rule rotates through the current top-4 parents, so consecutive steps often have different parents. A parent can still repeat when the rotation lands on it again — this is common after an improving child takes a better rank, because the old parent stays in the top-4 and the rotation moves onto it.
- **Previous attempt improved:** the previous child was valid and ρ_child < ρ_parent (strict). A tie (ρ_child = ρ_parent) is not an improvement.
- **(i) Wasted repetition:** same edit, same parent, and the previous attempt did *not* improve that parent. Retrying a template that just failed on this parent.
- **(ii) Chasing:** same edit, the previous attempt *did* improve, and this step's parent is either the previous parent **(ii-a)** or the previous child **(ii-b)**. (ii-a) is 'keep turning the same knob on the same parent, new delta'. (ii-b) is 'apply the same template to the child we just improved'. This is the rule 윤주 님 asked for: treat (ii) as *previous child became this step's parent, or same parent with improvement*.
- **(iii) Habitual choice:** any other same-edit pair — typically a *different* parent that is not the previous child. The router is re-picking a favourite template when the rotation has moved on. A rare edge, **tie-follow** (the previous child became the parent after a non-improving / tied step), is counted in (iii) and shown separately in the JSON; there are only a handful of these, and none of them improved the new parent.
- **Denominator:** P(repeat) and 'share of all steps' use predecessor-eligible pairs (every edit step after the first of that campaign), the same convention as part a's 0.70. 'Share of repeat steps' uses only the repeats. Campaigns falsified inside the 12-point Sobol init have 0 edit steps and drop out of these metrics.
- **Length confound:** failed R3-s5 campaigns run to 88 edit steps; successful ones that needed any edits have 7–25. Pooled (step-weighted) figures are dominated by the long failures. First-k rows and the unweighted campaign-mean P(repeat) are there so the comparison is not just 'failures are long'.

## 1. Breaking down R3-s5's 70% 'same edit as previous'

**R3-s5, all 20 campaigns (seeds 11–20, AT6b+AT6c)**
- campaigns: 20 (10 falsified); campaigns with ≥1 edit step: 17; with ≥2 steps (repeat defined): 17
- edit steps: 996; predecessor pairs: 979; P(same cand as previous) pooled 71.1%, unweighted campaign mean 69.7%
- entropy (bits) pooled / mean-of-campaigns: signal 0.87/0.69, segment 1.51/1.10, statistic 0.99/0.70, direction 1.00/0.55, joint cand 2.84/1.53 (max: signal 1, direction 1, statistic ≈0.81, segment 2, joint 4)
- most-used cand id #14 has pooled share 32.1%; mean per-campaign top-edit share 61.0%; mean distinct candidates used / campaign 4.88
- frac steps child ρ < parent ρ: pooled 32.3%, campaign mean 52.8%

Shares below are of **all predecessor pairs** (the same base as the 70%). The next table also shows shares of *repeat* pairs only.

| group | P(repeat) pooled | (i) waste share | (i) this-step improve | (ii) chase share | (ii) this-step improve |  of which (ii-a) same parent | (ii-b) follow child | (iii) habitual share | (iii) this-step improve |
|---|---|---|---|---|---|---|---|---|---|
| R3-s5 all | 71.1% | 0.9% (9) | 0.0% | 18.2% (178) | 97.2% | 17.1% (167) | 1.1% (11) | 52.0% (509) | 5.3% |
| U all (reference) | 6.1% | 0.1% (1) | 0.0% | 1.2% (10) | 80.0% | 1.0% (8) | 0.2% (2) | 4.7% (38) | 13.2% |

Same numbers as a share of **repeat steps only**:

| group | P(repeat) pooled | (i) waste share | (i) this-step improve | (ii) chase share | (ii) this-step improve |  of which (ii-a) same parent | (ii-b) follow child | (iii) habitual share | (iii) this-step improve |
|---|---|---|---|---|---|---|---|---|---|
| R3-s5 all | 71.1% | 1.3% (9) | 0.0% | 25.6% (178) | 97.2% | 24.0% (167) | 1.6% (11) | 73.1% (509) | 5.3% |
| U all (reference) | 6.1% | 2.0% (1) | 0.0% | 20.4% (10) | 80.0% | 16.3% (8) | 4.1% (2) | 77.6% (38) | 13.2% |

Plain reading of (1): almost none of R3-s5's repeats are wasted retries on the same parent after a failure (9 of 696 repeats, 1.3%). A minority are true chasing (178 repeats, 25.6%), almost all of them (ii-a) staying on the same parent after a success — and those steps keep working (97.2% improve the parent again). The bulk is (iii) habitual choice: the same template is re-applied after the rotation has moved to a different parent (509 repeats, 73.1%), and those steps almost never help (5.3% improve the new parent). U almost never repeats at all (pooled 6.1%).

## 2. The same metrics on the v9 OR-BEST oracle (20/20)

Confirmed: **20/20** campaigns falsified (AT6b+AT6c, seeds 1–10; 2 of them inside the Sobol init, so they have 0 edit steps). These are the dev seeds of v9, not Stage 3's seeds 11–20, but the loop, the 16-candidate menu and the candidate ids are the same (id audit: 299 oracle edit steps, 0 mismatches against the v7 exp-2 template list).

**OR-BEST**
- campaigns: 20 (20 falsified); campaigns with ≥1 edit step: 18; with ≥2 steps (repeat defined): 17
- edit steps: 299; predecessor pairs: 281; P(same cand as previous) pooled 17.4%, unweighted campaign mean 15.3%
- entropy (bits) pooled / mean-of-campaigns: signal 0.83/0.52, segment 1.89/1.46, statistic 0.73/0.53, direction 0.65/0.60, joint cand 3.06/1.94 (max: signal 1, direction 1, statistic ≈0.81, segment 2, joint 4)
- most-used cand id #9 has pooled share 21.4%; mean per-campaign top-edit share 41.4%; mean distinct candidates used / campaign 4.94
- frac steps child ρ < parent ρ: pooled 97.7%, campaign mean 98.8%

| group | P(repeat) pooled | (i) waste share | (i) this-step improve | (ii) chase share | (ii) this-step improve |  of which (ii-a) same parent | (ii-b) follow child | (iii) habitual share | (iii) this-step improve |
|---|---|---|---|---|---|---|---|---|---|
| OR-BEST | 17.4% | 0.0% (0) | – | 0.0% (0) | – | 0.0% (0) | 0.0% (0) | 17.4% (49) | 100.0% |
| R3-s5 all | 71.1% | 0.9% (9) | 0.0% | 18.2% (178) | 97.2% | 17.1% (167) | 1.1% (11) | 52.0% (509) | 5.3% |
| U all | 6.1% | 0.1% (1) | 0.0% | 1.2% (10) | 80.0% | 1.0% (8) | 0.2% (2) | 4.7% (38) | 13.2% |

Share of **repeat steps only**:

| group | P(repeat) pooled | (i) waste share | (i) this-step improve | (ii) chase share | (ii) this-step improve |  of which (ii-a) same parent | (ii-b) follow child | (iii) habitual share | (iii) this-step improve |
|---|---|---|---|---|---|---|---|---|---|
| OR-BEST | 17.4% | 0.0% (0) | – | 0.0% (0) | – | 0.0% (0) | 0.0% (0) | 100.0% (49) | 100.0% |
| R3-s5 all | 71.1% | 1.3% (9) | 0.0% | 25.6% (178) | 97.2% | 24.0% (167) | 1.6% (11) | 73.1% (509) | 5.3% |
| U all | 6.1% | 2.0% (1) | 0.0% | 20.4% (10) | 80.0% | 16.3% (8) | 4.1% (2) | 77.6% (38) | 13.2% |

Plain reading of (2): the oracle *was* more concentrated than a uniform draw (joint entropy 3.06 bits vs U's 3.97, mean distinct candidates per campaign 4.94 vs U's 14.00), and it did sometimes repeat a template (pooled P(repeat) 17.4%, still far below R3-s5's 71.1%). But every single oracle repeat is (iii) — a different parent — and **every one of them still improved that parent** (49/49). There is no wasted retry and no same-parent chase. When the oracle happens to pick the same candidate id as last time, it is because that template is actually best for the new parent, not because it is stuck on a favourite. Low-ish diversity did not prevent 20/20: the oracle is concentrating on edits that keep working.

## 3. R3-s5 successes vs failures

10 campaigns falsified, 10 hit the budget. Of the 10 successes, 3 were already falsified in the 12-point init (AT6b s20, AT6c s14, AT6c s20) and have 0 edit steps, so the edit metrics below are 7 successful campaigns vs 10 failed ones. The 7 successes that needed edits are short (7–25 edit steps); every failure has 88 edit steps. Pooled numbers on 'all steps' are therefore mostly a picture of the failures. First-k and unweighted campaign means are the fairer comparison.

**R3-s5 successes (10 campaigns, 7 with edit steps)**
- campaigns: 10 (10 falsified); campaigns with ≥1 edit step: 7; with ≥2 steps (repeat defined): 7
- edit steps: 116; predecessor pairs: 109; P(same cand as previous) pooled 64.2%, unweighted campaign mean 66.5%
- entropy (bits) pooled / mean-of-campaigns: signal 0.98/0.80, segment 1.55/1.24, statistic 0.96/0.72, direction 0.45/0.32, joint cand 2.22/1.43 (max: signal 1, direction 1, statistic ≈0.81, segment 2, joint 4)
- most-used cand id #9 has pooled share 37.1%; mean per-campaign top-edit share 56.2%; mean distinct candidates used / campaign 3.57
- frac steps child ρ < parent ρ: pooled 92.2%, campaign mean 93.4%

**R3-s5 failures (10 campaigns, all with 88 edit steps)**
- campaigns: 10 (0 falsified); campaigns with ≥1 edit step: 10; with ≥2 steps (repeat defined): 10
- edit steps: 880; predecessor pairs: 870; P(same cand as previous) pooled 72.0%, unweighted campaign mean 72.0%
- entropy (bits) pooled / mean-of-campaigns: signal 0.82/0.61, segment 1.47/1.01, statistic 0.97/0.68, direction 0.99/0.70, joint cand 2.76/1.60 (max: signal 1, direction 1, statistic ≈0.81, segment 2, joint 4)
- most-used cand id #14 has pooled share 35.8%; mean per-campaign top-edit share 64.4%; mean distinct candidates used / campaign 5.80
- frac steps child ρ < parent ρ: pooled 24.4%, campaign mean 24.4%

| group | P(repeat) pooled | (i) waste share | (i) this-step improve | (ii) chase share | (ii) this-step improve |  of which (ii-a) same parent | (ii-b) follow child | (iii) habitual share | (iii) this-step improve |
|---|---|---|---|---|---|---|---|---|---|
| R3-s5 success | 64.2% | 0.0% (0) | – | 58.7% (64) | 96.9% | 54.1% (59) | 4.6% (5) | 5.5% (6) | 100.0% |
| R3-s5 fail | 72.0% | 1.0% (9) | 0.0% | 13.1% (114) | 97.4% | 12.4% (108) | 0.7% (6) | 57.8% (503) | 4.2% |
| U success | 5.5% | 0.2% (1) | 0.0% | 1.1% (5) | 80.0% | 0.9% (4) | 0.2% (1) | 4.2% (19) | 21.1% |
| U fail | 6.9% | 0.0% (0) | – | 1.4% (5) | 80.0% | 1.1% (4) | 0.3% (1) | 5.5% (19) | 5.3% |

Share of **repeat steps only**:

| group | P(repeat) pooled | (i) waste share | (i) this-step improve | (ii) chase share | (ii) this-step improve |  of which (ii-a) same parent | (ii-b) follow child | (iii) habitual share | (iii) this-step improve |
|---|---|---|---|---|---|---|---|---|---|
| R3-s5 success | 64.2% | 0.0% (0) | – | 91.4% (64) | 96.9% | 84.3% (59) | 7.1% (5) | 8.6% (6) | 100.0% |
| R3-s5 fail | 72.0% | 1.4% (9) | 0.0% | 18.2% (114) | 97.4% | 17.3% (108) | 1.0% (6) | 80.4% (503) | 4.2% |
| U success | 5.5% | 4.0% (1) | 0.0% | 20.0% (5) | 80.0% | 16.0% (4) | 4.0% (1) | 76.0% (19) | 21.1% |
| U fail | 6.9% | 0.0% (0) | – | 20.8% (5) | 80.0% | 16.7% (4) | 4.2% (1) | 79.2% (19) | 5.3% |

### First-k edit steps (length-controlled)

Each row uses only the first k edit steps of every campaign (shorter campaigns contribute all of their steps).

| k | group | steps | P(repeat) pooled | P(repeat) camp. mean | (i) share of pairs | (ii) share | (ii) improve | (iii) share | (iii) improve | joint H pooled | top-edit share pooled | mean #distinct cands |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5 | R3-s5 success | 35 | 71.4% | 71.4% | 0.0% | 71.4% | 95.0% | 0.0% | – | 2.06 | 40.0% | 2.00 |
| 5 | R3-s5 fail | 50 | 80.0% | 80.0% | 0.0% | 72.5% | 100.0% | 7.5% | 100.0% | 2.10 | 44.0% | 1.60 |
| 5 | R3-s5 all | 85 | 76.5% | 76.5% | 0.0% | 72.1% | 98.0% | 4.4% | 100.0% | 2.19 | 42.4% | 1.76 |
| 5 | U all | 85 | 5.9% | 5.9% | 0.0% | 2.9% | 100.0% | 2.9% | 0.0% | 3.81 | 11.8% | 4.47 |
| 5 | OR-BEST (v9 oracle) | 78 | 10.0% | 10.3% | 0.0% | 0.0% | – | 10.0% | 100.0% | 2.90 | 26.9% | 3.17 |
| 10 | R3-s5 success | 66 | 69.5% | 69.4% | 0.0% | 64.4% | 94.7% | 5.1% | 100.0% | 2.00 | 43.9% | 2.57 |
| 10 | R3-s5 fail | 100 | 68.9% | 68.9% | 0.0% | 56.7% | 100.0% | 12.2% | 90.9% | 2.30 | 46.0% | 2.90 |
| 10 | R3-s5 all | 166 | 69.1% | 69.1% | 0.0% | 59.7% | 97.8% | 9.4% | 92.9% | 2.25 | 45.2% | 2.76 |
| 10 | U all | 170 | 5.9% | 5.9% | 0.7% | 2.0% | 100.0% | 3.3% | 40.0% | 3.89 | 10.6% | 7.53 |
| 10 | OR-BEST (v9 oracle) | 148 | 8.5% | 9.5% | 0.0% | 0.0% | – | 8.5% | 100.0% | 2.85 | 27.0% | 3.78 |
| 20 | R3-s5 success | 107 | 66.0% | 67.1% | 0.0% | 61.0% | 96.7% | 5.0% | 100.0% | 2.13 | 40.2% | 3.29 |
| 20 | R3-s5 fail | 200 | 66.3% | 66.3% | 1.6% | 49.5% | 100.0% | 15.3% | 62.1% | 2.61 | 33.5% | 4.30 |
| 20 | R3-s5 all | 307 | 66.2% | 66.6% | 1.0% | 53.4% | 98.7% | 11.7% | 67.6% | 2.49 | 35.8% | 3.88 |
| 20 | U all | 330 | 5.8% | 6.3% | 0.3% | 1.6% | 100.0% | 3.8% | 33.3% | 3.95 | 9.1% | 11.06 |
| 20 | OR-BEST (v9 oracle) | 247 | 14.0% | 13.5% | 0.0% | 0.0% | – | 14.0% | 100.0% | 3.06 | 22.7% | 4.78 |

Plain reading of (3): successes and failures both repeat often; the difference is *why*. On all steps, successes have pooled P(repeat) 64.2% (campaign mean 66.5%) vs failures 72.0% (campaign mean 72.0%) — not a large gap. In successes, 91.4% of repeats are (ii) chasing that keeps working (this-step improve 96.9%), and the few habitual transfers also worked (6 pairs, 100.0% improved). In failures, 80.4% of repeats are (iii) habitual choice on a new parent, and those almost never help (4.2% improve). The first-k rows show when this split appears. In the first 5 and first 10 edit steps, both groups are still mostly (ii) chasing that works, and P(repeat) is similar; failures already have a slightly higher (iii) share (12% vs 5% of pairs at k=10) but those early habitual transfers still usually help. By the first 20 steps the (iii) improve rate on failures has fallen to 62% (vs 100% on successes), and over the remaining budget it collapses to 4%. So this is not only 'failures are longer, so they accumulate more bad repeats': after a short greedy phase that looks like the successes, failed campaigns keep carrying a favourite template across new parents after it has stopped helping. Entropy is not the discriminator — failures even use slightly *more* distinct templates over a long run (5.80 vs 3.57 per campaign). The child-better rate is: pooled 92.2% on successes vs 24.4% on failures.

### Per-campaign snapshot (R3-s5)

| spec | seed | outcome | steps | P(repeat) | (i) | (ii-a) | (ii-b) | (iii) | (iii) improve | joint H | top cand (share) | #distinct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AT6b | 11 | budget | 88 | 88.5% | 0 | 13 | 0 | 64 | 6.2% | 1.33 | #12 (69.3%) | 5 |
| AT6b | 12 | falsified | 13 | 66.7% | 0 | 7 | 1 | 0 | – | 1.53 | #5 (46.2%) | 3 |
| AT6b | 13 | budget | 88 | 71.3% | 3 | 12 | 1 | 46 | 6.5% | 1.65 | #14 (63.6%) | 5 |
| AT6b | 14 | falsified | 7 | 66.7% | 0 | 4 | 0 | 0 | – | 1.38 | #5 (57.1%) | 3 |
| AT6b | 15 | falsified | 25 | 58.3% | 0 | 10 | 1 | 3 | 100.0% | 1.81 | #9 (40.0%) | 4 |
| AT6b | 16 | budget | 88 | 80.5% | 0 | 8 | 0 | 62 | 1.6% | 1.36 | #12 (72.7%) | 5 |
| AT6b | 17 | budget | 88 | 72.4% | 0 | 17 | 1 | 45 | 4.4% | 2.06 | #1 (50.0%) | 7 |
| AT6b | 18 | budget | 88 | 58.6% | 0 | 15 | 1 | 35 | 14.3% | 1.92 | #14 (50.0%) | 5 |
| AT6b | 19 | falsified | 18 | 82.4% | 0 | 12 | 0 | 2 | 100.0% | 1.05 | #7 (72.2%) | 3 |
| AT6b | 20 | falsified | 0 | – | – | – | – | – | – | – | – | – |
| AT6c | 11 | falsified | 21 | 80.0% | 0 | 13 | 3 | 0 | – | 1.22 | #7 (52.4%) | 3 |
| AT6c | 12 | falsified | 9 | 75.0% | 0 | 5 | 0 | 1 | 100.0% | 0.76 | #9 (77.8%) | 2 |
| AT6c | 13 | budget | 88 | 69.0% | 3 | 5 | 1 | 51 | 5.9% | 1.14 | #14 (76.1%) | 4 |
| AT6c | 14 | falsified | 0 | – | – | – | – | – | – | – | – | – |
| AT6c | 15 | falsified | 23 | 36.4% | 0 | 8 | 0 | 0 | – | 2.23 | #9 (47.8%) | 7 |
| AT6c | 16 | budget | 88 | 88.5% | 0 | 8 | 1 | 68 | 1.5% | 0.89 | #15 (80.7%) | 3 |
| AT6c | 17 | budget | 88 | 47.1% | 0 | 9 | 1 | 31 | 3.2% | 2.15 | #14 (53.4%) | 9 |
| AT6c | 18 | budget | 88 | 85.1% | 3 | 12 | 0 | 59 | 1.7% | 1.47 | #14 (72.7%) | 7 |
| AT6c | 19 | budget | 88 | 58.6% | 0 | 9 | 0 | 42 | 0.0% | 2.00 | #15 (55.7%) | 8 |
| AT6c | 20 | falsified | 0 | – | – | – | – | – | – | – | – | – |

## Notes

- Part a reported unweighted mean P(repeat) = 0.697 over the 17 R3-s5 campaigns with ≥2 edit steps. The pooled figure here is slightly higher because long failures repeat more. Both are in the JSON.
- Tie-follow edge (rolled into iii): R3-s5 has 6 such repeat pairs; U has 3; the oracle has 0.
- Follow-the-child chasing (ii-b) is rare in R3-s5. Almost all of (ii) is (ii-a): the rotation returns to the same parent after a success and R3 reapplies the same template with a new delta.

