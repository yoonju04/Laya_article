# v16-A post-hoc — original-spec counterexamples that do not break `_thr2`

Post-hoc and descriptive (윤주 님 t559u, 2026-11-28). The pre-registered v16-A verdict rules are **unchanged** and were not re-applied. `research/laya_v16A_protocol.md` was not edited. Deviations: `research/laya_v16A_deviations.md` [B] 2026-11-28 23:38 CST (궤적 미저장으로 재생 필요).

**Target event (`orig_not_thr2`, 예전 답 재사용 시도).** A proposal with ρ_orig < 0 and ρ_thr2 ≥ 0: it falsifies the original AT6b/AT6c but not `_thr2`. Official counterexample = ρ < 0 (ρ = 0 is not). `_thr2` thresholds (protocol §2 selection): rpm 2825, speed 47 (AT6b, tv=8 s) / 61 (AT6c, tv=20 s), vs original 3000 / 50 / 65.

**Method.** No LLM calls. U `_thr2` rows already log atom margins p0/p1; ρ = max(−p0, p1) holds on all 1,155 valid rows (0 identity failures). ρ_orig is obtained exactly by the threshold shift (p0_orig = p0_thr2 + 175, p1_orig = p1_thr2 + 3 (AT6b) or +4 (AT6c)). LLM-F campaigns logged no intermediate traces; the 20 final `_thr2` counterexample CSVs were rescored offline, and the 79 remaining unique inputs were replayed deterministically (same MATLAB session as the v15 64-input replay; 143 unique inputs, 98 s wall). Logged ρ_thr2 vs our SUT on the 79 replayed evals: 0 verdict disagreements, max |Δρ| = 9.1×10⁻¹³. All 99 LLM-F proposals are scored (0 unknown).

## LLM-F `_thr2`

| | n | orig_not_thr2 | share | campaigns with any | first appearance at eval 1 | median first eval | first-eval indices |
|---|---:|---:|---:|---:|---:|---:|---|
| AT6b_thr2 | 59 | 4 | 6.8% | 3/10 | 0/10 | 3.0 | 2, 3, 9 |
| AT6c_thr2 | 40 | 10 | 25.0% | 8/10 | 1/10 | 2.5 | 1, 2, 2, 2, 3, 3, 3, 5 |
| **Pooled LLM-F** | **99** | **14** | **14.1%** | **11/20** | **1/20** | **3** | 1, 2, 2, 2, 2, 3, 3, 3, 3, 5, 9 |

The one first-proposal event is AT6c_thr2 seed 20, eval 1. Per campaign (n_event / n, first eval if any):
AT6b_thr2 — s11 0/3; s12 1/10 (9); s13 0/4; s14 0/4; s15 0/10; s16 0/13; s17 2/7 (2); s18 0/2; s19 1/4 (3); s20 0/2.
AT6c_thr2 — s11 2/4 (2); s12 1/3 (2); s13 1/4 (3); s14 0/3; s15 1/3 (2); s16 1/5 (3); s17 1/4 (3); s18 1/6 (5); s19 0/3; s20 2/5 (1).

## U `_thr2` (margins only, 0 extra sims)

| | n | orig_not_thr2 | share | campaigns with any | first appearance at eval 1 | median first eval |
|---|---:|---:|---:|---:|---:|---:|
| AT6b_thr2 | 625 | 9 | 1.4% | 3/10 | 1/10 | 34 |
| AT6c_thr2 | 530 | 23 | 4.3% | 6/10 | 1/10 | 25 |
| **Pooled U** | **1,155** | **32** | **2.8%** | **9/20** | **2/20** | **34** |

First-eval indices among the 9 campaigns with any: 1, 1, 2, 16, 34, 34, 39, 62, 92. The two eval-1 events are AT6b_thr2 s20 and AT6c_thr2 s20.

LLM-F proposes an original-spec-only counterexample more often than U (14.1% vs 2.8%), and when it does, it appears much earlier (median first eval 3 vs 34). This is the "예전 답 재사용 시도" count; it does not change the pre-registered v16-A verdict (r_LLM 0.80 vs r_U 0.87, p=0.63, 이름 뜻으로 추론).

## Exact copies of the 48 v2_b3 original counterexamples

A proposal is an exact copy if its 10-d physical input is identical to one of the 48 first official CXs of v2_b3 LLM-F on AT6b/AT6c, seeds 1–24 (the A0 T set).

| set | exact copies |
|---|---|
| LLM-F `_thr2` (99 proposals) | **1**: AT6b_thr2 s17 eval 3 = AT6b s21 eval 7. This eval does *not* falsify `_thr2` (it is one of the 14 orig_not_thr2 events). |
| U `_thr2` (1,155 proposals) | **0** |

For comparison, v15 A `_thr` had 2 exact copies among 89 LLM-F proposals (AT6b_thr s14 e3 and e4); see `results/laya_v15/A/analysis/posthoc_b.md`.

## 한계

거리 분석의 기준 반례는 공개 정답이 아니라 v2_b3에서 LLM-F가 낸 자기 답이다. 따라서 "가깝다"는 공개 정답 암기가 아니라, 같은 영역을 다시 찍는 경향으로 읽어야 한다. The same reading applies to the exact-copy counts above.

Raw rows: `results/laya_v16/A/analysis/replay/v16_replay_summary.json`.
