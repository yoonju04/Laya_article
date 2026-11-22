# v3-acqopt 결과 보고 (AT6b, AT6c; 30 seeds × 5 arms; 사전등록 acqopt-pre = 5f315f0)

**쉬운 말 요약 (5줄)**
1. **무엇을 바꿨나:** 다음에 시뮬레이션할 지점을 "미리 만든 후보 목록"에서 고르지 않고, 입력 공간 전체에서 직접 찾게
   했다. 나머지(모델, 점수 계산, 예산 100회, 시드)는 v2와 똑같다.
2. **무엇이 빨라졌나:** Laya 힌트를 넣은 경우(O3-cont)가 두 사양 모두에서 가장 빨랐다. 위반까지의 중앙값은
   AT6b 46.5회, AT6c 36.5회로 v2 Laya(66회, 62회)보다 빠르다. 반면 힌트 없는 경우(B1-cont)는 오히려 약간
   느려졌다(유의하지 않음).
3. **Laya 덕분인가:** AT6b에서는 힌트 없는 경우와 틀린 힌트 경우보다 통계적으로 확실히 빨랐다. 그러나 미리 정한 첫
   번째 규칙이 걸렸다. 힌트 없는 경우가 기존 방식보다 나아지지 않았으므로 최적화기를 먼저 의심해야 한다. 그래서
   아직 "Laya 덕분"이라고 확정하지 않는다. 무작위 후보 선택(B0g)보다 확실히 낫지도 않았다.
4. **다음에 할 일:** 최적화기 점검은 이미 했다. 구현은 v2를 정확히 재현했고 점수도 실제로 더 좋게 찾았다. 문제는
   고른 점들이 입력 범위의 끝(모서리)으로 몰린다는 것이다. 사용자가 이 점검 결과를 받아들이면 나머지 규칙을
   적용한다. 확증 사양(AT6a, AT6abc)은 승인 전에는 돌리지 않는다.
5. **주의할 점:** 개발 사양은 두 개뿐이고 서로 거의 같은 문제다(gate 순위 상관 0.9997). AT6b의 "틀린 힌트" 대조군은
   차원이 6이 아니라 2라서 비교가 약하다. 이번 결과는 탐색 단계 결과다.

## 1. Completion
- **Campaigns:** 300/300 (AT6b and AT6c × B1/O1/P1/O3/O3-shuffle-cont × seeds 1–30), all `.done`.
  - PC lanes ran 2026-11-21 15:58–17:51 PST.
  - Every jsonl passed the integrity checks: eval_idx is 1..n, there is one config row, and source_commit = 5f315f0.
  - 0 invalid simulations.
- **Reused v2 arms:** B0g, B1-pool, O1-pool, P1-pool and O3-pool, from `results/raw/v2_main` (seeds 1–30).
- **Never touched:** AT6a and AT6abc.

## 2. Main table (`results/v3_acqopt/summary.csv`)
- FR is the fraction of 30 seeds falsified within 100 simulations.
- TTFF is the simulations to first violation, censored at 101 (as v2).
- "best ρ@50" is the median best robustness after 50 simulations.

| spec | arm | source | FR (Wilson 95 %) | TTFF median | TTFF mean (cens.) | best ρ@50 |
|---|---|---|---|---|---|---|
| AT6b | B0g | v2 | 0.80 (0.63–0.91) | 71 | 62.2 | 3.58 |
| AT6b | B1-pool | v2 | 0.60 (0.42–0.75) | 80 | 71.9 | 1.96 |
| AT6b | O1-pool | v2 | 0.67 | 76 | 70.5 | 3.62 |
| AT6b | P1-pool | v2 | 0.83 | 51.5 | 56.3 | 0.48 |
| AT6b | O3-pool | v2 | 0.90 | 66 | 61.7 | 1.09 |
| AT6b | **B1-cont** | v3 | 0.47 (0.30–0.64) | >100 | 82.7 | 6.04 |
| AT6b | **O1-cont** | v3 | 0.63 | 78.5 | 70.5 | 4.58 |
| AT6b | **P1-cont** | v3 | 0.73 | 50 | 54.0 | 0.10 |
| AT6b | **O3-cont** | v3 | 0.87 (0.70–0.95) | **46.5** | **54.0** | **−0.002** |
| AT6b | **O3-shuffle-cont** | v3 | 0.30 | >100 | 90.2 | 6.92 |
| AT6c | B0g | v2 | 0.90 (0.74–0.97) | 61.5 | 57.3 | 1.11 |
| AT6c | B1-pool | v2 | 0.83 (0.66–0.93) | 52 | 59.1 | 1.12 |
| AT6c | O1-pool | v2 | 0.93 | 39.5 | 45.6 | −1.26 |
| AT6c | P1-pool | v2 | 0.93 | 55 | 52.0 | 2.17 |
| AT6c | O3-pool | v2 | 0.90 | 62 | 56.4 | 1.09 |
| AT6c | **B1-cont** | v3 | 0.90 | 68 | 62.1 | 4.26 |
| AT6c | **O1-cont** | v3 | 1.00 (0.89–1.00) | 37 | **39.6** | −2.00 |
| AT6c | **P1-cont** | v3 | 0.90 | 58.5 | 53.3 | 0.89 |
| AT6c | **O3-cont** | v3 | 0.97 (0.83–0.99) | **36.5** | 41.5 | **−2.28** |
| AT6c | **O3-shuffle-cont** | v3 | 0.80 | 57.5 | 60.0 | 2.48 |

## 3. Pre-registered pairs (`pairs.csv`)
Two-sided Mann-Whitney U on censored TTFF. A12 > 0.5 means the first arm is faster. Holm is applied over all 10 tests.

| spec | pair | A12 | p (raw) | p_Holm | verdict |
|---|---|---|---|---|---|
| AT6b | 1. B1-cont vs B1-pool | 0.405 | 0.185 | 0.924 | ≈ |
| AT6b | 2. O3-cont vs B1-cont | 0.760 | 0.00043 | **0.0039** | O3-cont better |
| AT6b | 3. O3-cont vs O3-shuffle-cont | 0.828 | 1e-05 | **0.0001** | O3-cont better |
| AT6b | 4. O3-cont vs B0g | 0.578 | 0.303 | 0.924 | ≈ |
| AT6b | 5. O3-cont vs P1-cont | 0.497 | 0.970 | 1.0 | ≈ |
| AT6c | 1. B1-cont vs B1-pool | 0.465 | 0.646 | 1.0 | ≈ |
| AT6c | 2. O3-cont vs B1-cont | 0.701 | 0.0076 | 0.061 | ≈ |
| AT6c | 3. O3-cont vs O3-shuffle-cont | 0.679 | 0.0175 | 0.123 | ≈ |
| AT6c | 4. O3-cont vs B0g | 0.654 | 0.041 | 0.248 | ≈ |
| AT6c | 5. O3-cont vs P1-cont | 0.596 | 0.206 | 0.924 | ≈ |

## 4. §6 rules applied mechanically (`rules.csv`)

| rule | AT6b | AT6c |
|---|---|---|
| R1 B1-cont ≤ B1-pool → suspect the optimiser first | **fires** | **fires** |
| R2 O3-cont significantly better than both B1-cont and O3-shuffle-cont | fires | no |
| R3 O3-cont ≈ B1-cont | no | fires |
| R4 O3-cont ≈ O3-shuffle-cont | no | fires |
| R5 O3-cont does not beat B0g | fires | fires |

**R1 is the gate.** Per R1, no other conclusion is drawn before the optimiser diagnosis is finished. The diagnosis
below uses only existing logs; no new runs were made.

1. **Same GP as v2.** In all 54 seeds that reached round 1, the shared initial design and the round-1 fitted
   hyperparameters of B1-cont are identical to v2 B1-pool (kernel strings equal).
2. **Same pool and acquisition.** In round 1, v3's "best pool LCB" equals the LCB of v2's chosen point to within
   2.3e-11 (54/54). The v2 generator and LCB are reproduced exactly inside v3.
3. **The optimiser does its job.**
   - The continuous pick has a lower LCB than the best pool point in 99 % of B1-cont picks (96–99 % across arms).
   - The median LCB improvement at round 1 is 38 units.
   - B1-cont had 0 fallbacks.
4. **What changed is where the points go.** On average 69 % (AT6b) and 67 % (AT6c) of the coordinates of B1-cont picks
   lie exactly on the box boundary. v2 B1-pool picks had 20–22 % and v2-O5 B1_fs 9 %. LCB with β = 2 is minimised at
   high-uncertainty corners. Optimising it harder sends B1 there, which is the risk flagged in Phase 0.
   - Arms with an informative hint go there less: O3-cont 41–43 %, P1-cont 39–40 %, O1-cont 42–49 %.
   - Arms without one go there more: O3-shuffle-cont 61 %.

**Diagnosis result.** I found no implementation fault. The B1-cont ≈ B1-pool outcome is an
acquisition-landscape effect (boundary-seeking LCB), not an optimiser bug. **The user should confirm this diagnosis
before R2–R5 are read as conclusions.** Pending that, R2–R5 are recorded as computed:
- **AT6b:** R2 fires: O3-cont beats both B1-cont and O3-shuffle-cont. The rule's wording is "Laya 정보가 후보 생성에
  닿으면 탐색이 빨라진다", with a proposal to run the confirmation specs only after user approval. Caveats:
  - the AT6b shuffle control has 2 dimensions vs O3-cont's 6;
  - R5 also fires: O3-cont is not significantly better than B0g (p_Holm 0.92).
- **AT6c:** R3 and R4 fire. O3-cont is faster in raw terms (A12 0.70 vs B1-cont, 0.68 vs shuffle, FR 0.97), but not
  significantly after Holm. So per the rules: no Laya contribution is claimed, and the result is "a dimension effect /
  overlap with what the GP learns". R5 fires as well.

## 5. Diagnostics (`diag_arm.csv`, `diag.csv`, figures)

| spec | arm | acq-opt s / round | picks improved over pool | boundary frac | fallbacks | L-BFGS-B warnflag≠0 | origin: refined / fallback / pool |
|---|---|---|---|---|---|---|---|
| AT6b | B1-cont | 1.7 | 0.993 | 0.69 | 0 | 707/2126 | 2126 / 0 / 0 |
| AT6b | O1-cont | 18.0 | 0.975 | 0.49 | 21 | 689/1765 | 1744 / 21 / 0 |
| AT6b | P1-cont | 3.1 | 0.977 | 0.39 | 0 | 459/1273 | 1273 / 0 / 0 |
| AT6b | O3-cont | 19.0 | 0.965 | 0.43 | 23 | 569/1275 | 1252 / 23 / 0 |
| AT6b | O3-shuffle-cont | 7.0 | 0.993 | 0.62 | 5 | 798/2345 | 2340 / 5 / 0 |
| AT6c | B1-cont | 1.8 | 0.994 | 0.67 | 0 | 554/1524 | 1524 / 0 / 0 |
| AT6c | O1-cont | 14.5 | 0.961 | 0.42 | 14 | 260/851 | 837 / 14 / 0 |
| AT6c | P1-cont | 3.3 | 0.972 | 0.40 | 1 | 372/1258 | 1257 / 1 / 0 |
| AT6c | O3-cont | 7.0 | 0.962 | 0.41 | 15 | 324/908 | 893 / 15 / 0 |
| AT6c | O3-shuffle-cont | 7.6 | 0.984 | 0.61 | 12 | 594/1457 | 1444 / 12 / 1 |

- **Start source of picks** (all arms): about 66–69 % began at a Sobol start. The rest began at v2-pool starts, roughly
  evenly split between Sobol, extreme and local.
- **m(x) of chosen points** (`figures/mx_AT6b.png`, `mx_AT6c.png`). On the strongest Laya feature,
  max(throttle, [0,30]):
  - O3-cont picks sit at a median of about 40–48 (out of 100) from round 1 onward.
  - B1-cont and O3-shuffle-cont start at 100 (the corner) and come down only over later rounds.
  - Low max throttle is the violating side (gate sign +0.855). So with the hint in the GP input, the optimiser does
    move candidates toward the hinted region, which is the mechanism the brief hypothesised.
- **Robustness curves:** `figures/robustness_curves.png`.

## 6. Anomalies and notes
- **The fallback fired 0–23 times per arm (91 times in total).** The smoke test had shown 0, and Phase 0 expected
  0. Cause: the 20 starts are refined as one joint L-BFGS-B problem (the sum of LCBs, BoTorch style). The joint
  objective can improve while the best single point gets slightly worse. The pre-registered fallback handled each case
  and every one was counted.
- **L-BFGS-B warnings:** 30–45 % of picks ended with a nonzero warnflag, mostly the 200-iteration limit (a few line-search stops). Recorded, not changed.
- **Dedup skips:** 15 (P1-cont AT6b); 0 elsewhere.
- **Falsified during the shared initial design:** 2 seeds (AT6b) and 4 seeds (AT6c), identical in every arm.
- **Lanes:** two lanes were stopped at launch for PC memory (see `research/v3_acqopt_runlog.md`). Their partial seed-21
  files (`*.jsonl.killed`) were excluded, and the seeds were rerun from scratch.
- **Analysis plumbing fix after results:** `acqopt_analyze` crashed on campaigns with zero picks (falsified during the
  initial design) when averaging per-round time. Those campaigns are now excluded from the per-round *diagnostic*
  averages only. No statistic, pair or rule changed.
- **Exploratory status:** dev specs only, and the two specs are nearly the same problem. No new LLM calls were made.
