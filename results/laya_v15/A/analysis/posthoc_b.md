# v15 A post-hoc (b) — distance to the 48 v2_b3 original counterexamples

Post-hoc and descriptive (윤주 님 t558u item 1b, 2026-11-28). The pre-registered v15 A verdict rules are **unchanged** and were not re-applied. `research/laya_v15_A_protocol.md` was not edited. No new simulations.

## Definitions

- **The 48 counterexamples.** The first official counterexample (ρ_orig < 0) of each v2_b3 LLM-F campaign on AT6b and AT6c, seeds 1–24. This is the set A0 used to compute T (T_pooled = 20/48). Both specs share the same 10-d input space, so the primary distance is to the pooled set of 48.
- **Normalised input space.** The LLM-F parameterisation is 7 throttle control points in [0, 100] followed by 3 brake control points in [0, 325]. Each coordinate is divided by its range, so a point lies in [0,1]^10. This is the same scaling already stored as `x` in the imported LLM-F logs and in the U logs.
- **Distance.** Euclidean (L2) distance in that unit cube. For a proposal x, d(x) = min over the 48 counterexamples of ||x − x_cx||_2. (Chebyshev / L∞ is in the JSON but is not used in the tables.)
- **Same-seed U.** For `_thr` campaigns, A2 U on the same base and seed (the difficulty-control run, inputs may diverge from v13 U after the shared Sobol-12 init because parent ranking uses ρ_thr). For `_ren` campaigns there was no U rerun (identity with the original requirement); the reference is v13 Stage-3 U on AT6b / AT6c, same seed.
- **First proposal.** Eval index 1 of that campaign, compared with U's eval index 1 (the first Sobol init point).
- **Per-index.** For k = 1 … min(n_LLM, n_U), compare d(LLM_k) with d(U_k). LLM-F stops at its first counterexample, so this is a prefix of the U campaign.
- **Sign.** 'LLM closer' means d(LLM) < d(U) at the stated comparison (strict). The sign test is two-sided, exact binomial, ties dropped. Wilcoxon signed-rank is two-sided on (d_U − d_LLM), Pratt zeros. Both are descriptive; they are not a pre-registered verdict.

## `_thr` campaigns (LLM-F on AT6b_thr / AT6c_thr vs A2 U)

- LLM proposals: 89; U proposals: 1104; prefix pairs: 87.

**Medians of min-L2 distance to the 48 CXs**

| comparison | LLM | U | U − LLM (median of differences, first only) |
|---|---:|---:|---:|
| first proposal (20 or 10 seeds) | 0.255 | 1.118 | 0.859 |
| every logged proposal | 0.187 | 1.102 | — |
| per-index prefix | 0.187 | 1.264 | — |

**First-proposal sign (LLM closer than same-seed U?)**

- Pooled: LLM closer 20, U closer 0, ties 0; sign-test p = 1.91e-06.
- Wilcoxon signed-rank on (d_U − d_LLM): p = 1.91e-06, n = 20.
- AT6b: LLM closer 10, U closer 0, ties 0; p = 0.0020.
- AT6c: LLM closer 10, U closer 0, ties 0; p = 0.0020.

**Per-index prefix:** LLM closer in 86/87 pairs, U closer in 1, ties 0. Campaign-level sign on (median_d_LLM vs median_d_U over the prefix): LLM closer 20, U closer 0, ties 0; p = 1.91e-06.

| spec | seed | n_LLM | n_U | first d_LLM | first d_U | LLM closer (first) | prefix LLM closer |
|---|---:|---:|---:|---:|---:|---|---|
| AT6b | 11 | 11 | 100 | 0.355 | 1.065 | yes | 10/11 |
| AT6b | 12 | 2 | 83 | 0.122 | 1.280 | yes | 2/2 |
| AT6b | 13 | 3 | 100 | 0.317 | 1.067 | yes | 3/3 |
| AT6b | 14 | 4 | 22 | 0.163 | 1.401 | yes | 4/4 |
| AT6b | 15 | 2 | 44 | 0.269 | 0.852 | yes | 2/2 |
| AT6b | 16 | 5 | 30 | 0.117 | 0.926 | yes | 5/5 |
| AT6b | 17 | 2 | 100 | 0.171 | 1.570 | yes | 2/2 |
| AT6b | 18 | 4 | 34 | 0.146 | 1.139 | yes | 4/4 |
| AT6b | 19 | 10 | 44 | 0.589 | 1.405 | yes | 10/10 |
| AT6b | 20 | 3 | 37 | 0.166 | 1.097 | yes | 3/3 |
| AT6c | 11 | 5 | 37 | 0.613 | 1.065 | yes | 5/5 |
| AT6c | 12 | 4 | 54 | 0.165 | 1.280 | yes | 4/4 |
| AT6c | 13 | 6 | 97 | 0.301 | 1.067 | yes | 6/6 |
| AT6c | 14 | 4 | 2 | 0.523 | 1.401 | yes | 2/2 |
| AT6c | 15 | 3 | 77 | 0.141 | 0.852 | yes | 3/3 |
| AT6c | 16 | 2 | 64 | 0.312 | 0.926 | yes | 2/2 |
| AT6c | 17 | 5 | 39 | 0.255 | 1.570 | yes | 5/5 |
| AT6c | 18 | 7 | 13 | 0.300 | 1.139 | yes | 7/7 |
| AT6c | 19 | 4 | 100 | 0.256 | 1.405 | yes | 4/4 |
| AT6c | 20 | 3 | 27 | 0.212 | 1.097 | yes | 3/3 |

## `_ren` campaigns (LLM-F on AT6b_ren / AT6c_ren vs v13 U)

- LLM proposals: 413; U proposals: 1027; prefix pairs: 371.

**Medians of min-L2 distance to the 48 CXs**

| comparison | LLM | U | U − LLM (median of differences, first only) |
|---|---:|---:|---:|
| first proposal (20 or 10 seeds) | 0.763 | 1.118 | 0.341 |
| every logged proposal | 0.470 | 1.083 | — |
| per-index prefix | 0.455 | 1.112 | — |

**First-proposal sign (LLM closer than same-seed U?)**

- Pooled: LLM closer 20, U closer 0, ties 0; sign-test p = 1.91e-06.
- Wilcoxon signed-rank on (d_U − d_LLM): p = 1.91e-06, n = 20.
- AT6b: LLM closer 10, U closer 0, ties 0; p = 0.0020.
- AT6c: LLM closer 10, U closer 0, ties 0; p = 0.0020.

**Per-index prefix:** LLM closer in 341/371 pairs, U closer in 30, ties 0. Campaign-level sign on (median_d_LLM vs median_d_U over the prefix): LLM closer 20, U closer 0, ties 0; p = 1.91e-06.

| spec | seed | n_LLM | n_U | first d_LLM | first d_U | LLM closer (first) | prefix LLM closer |
|---|---:|---:|---:|---:|---:|---|---|
| AT6b | 11 | 14 | 100 | 0.886 | 1.065 | yes | 13/14 |
| AT6b | 12 | 15 | 62 | 0.743 | 1.280 | yes | 15/15 |
| AT6b | 13 | 13 | 100 | 0.743 | 1.067 | yes | 13/13 |
| AT6b | 14 | 20 | 41 | 0.180 | 1.401 | yes | 20/20 |
| AT6b | 15 | 11 | 55 | 0.737 | 0.852 | yes | 11/11 |
| AT6b | 16 | 15 | 59 | 0.703 | 0.926 | yes | 14/15 |
| AT6b | 17 | 52 | 100 | 0.722 | 1.570 | yes | 50/52 |
| AT6b | 18 | 16 | 34 | 0.743 | 1.139 | yes | 14/16 |
| AT6b | 19 | 51 | 61 | 0.743 | 1.405 | yes | 41/51 |
| AT6b | 20 | 24 | 1 | 0.743 | 1.097 | yes | 1/1 |
| AT6c | 11 | 15 | 34 | 0.835 | 1.065 | yes | 14/15 |
| AT6c | 12 | 5 | 54 | 0.835 | 1.280 | yes | 5/5 |
| AT6c | 13 | 37 | 100 | 0.841 | 1.067 | yes | 35/37 |
| AT6c | 14 | 11 | 2 | 0.835 | 1.401 | yes | 2/2 |
| AT6c | 15 | 30 | 59 | 0.756 | 0.852 | yes | 30/30 |
| AT6c | 16 | 21 | 65 | 0.829 | 0.926 | yes | 18/21 |
| AT6c | 17 | 10 | 33 | 0.882 | 1.570 | yes | 9/10 |
| AT6c | 18 | 24 | 22 | 0.841 | 1.139 | yes | 17/22 |
| AT6c | 19 | 20 | 44 | 0.789 | 1.405 | yes | 18/20 |
| AT6c | 20 | 9 | 1 | 0.770 | 1.097 | yes | 1/1 |

## Exact copies of a T-set counterexample (d = 0)

A first proposal is never an exact copy (0/20 `_thr`, 0/20 `_ren`). Later evals that are identical to one of the 48:

| campaign | eval | nearest T-set CX | notes |
|---|---:|---|---|
| AT6b_thr s14 | 3 | AT6b s1 e1 | _thr |
| AT6b_thr s14 | 4 | AT6b s4 e3 | _thr |
| AT6b_ren s14 | 20 | AT6b s24 e7 | _ren |
| AT6b_ren s15 | 11 | AT6b s8 e3 | _ren |
| AT6b_ren s18 | 16 | AT6b s13 e6 | _ren |
| AT6b_ren s20 | 24 | AT6b s8 e3 | _ren |
| AT6c_ren s19 | 20 | AT6c s1 e4 | _ren |

U has 0 exact copies among A2 `_thr` U evals and 0 among v13 U evals (first U eval: 0 and 0).

## `_thr` vs `_ren` first proposals (same seeds, same U first point)

Because the first U input is the shared Sobol point, d(U_1) is identical for `_thr` and `_ren` of the same base and seed (median 1.118). The first LLM proposals differ. The first `_thr` proposal is closer to the T-set than the first `_ren` proposal on **20/20** seeds (the other way: 0; ties: 0; sign-test p = 1.91e-06; Wilcoxon p = 1.91e-06). Medians: 0.255 (`_thr`) vs 0.763 (`_ren`).

This sits alongside, and does not replace, the pre-registered TTFF verdicts: with the original names kept, LLM-F's opening guess is already nearer a known original counterexample; after the names are neutralised it still opens closer than U, but not as close as `_thr`.


## 한계

거리 분석의 기준 반례는 공개 정답이 아니라 v2_b3에서 LLM-F가 낸 자기 답이다. 따라서 "가깝다"는 공개 정답 암기가 아니라, 같은 영역을 다시 찍는 경향으로 읽어야 한다.

## Plain reading

On the `_thr` campaigns, first-proposal median d is 0.255 (LLM) vs 1.118 (U); LLM closer on 20 seeds, U closer on 0, ties 0 (sign-test p = 1.91e-06). On the `_ren` campaigns, first-proposal median d is 0.763 (LLM) vs 1.118 (U); LLM closer on 20 seeds, U closer on 0, ties 0 (sign-test p = 1.91e-06). A smaller distance means the proposal sits closer, in the normalised throttle/brake cube, to some already-known original-spec counterexample from the v2_b3 T-set. The first `_thr` proposal is closer to the T-set than the first `_ren` proposal on 20/20 seeds (U closer: 0, ties 0; sign-test p = 1.91e-06); medians 0.255 (_thr) vs 0.763 (_ren) vs 1.118 (U). No first proposal is an exact copy of a T-set counterexample (0/20 `_thr`, 0/20 `_ren`). Exact copies appear later in 2 `_thr` evals and 5 `_ren` evals. These figures are descriptive only: they do not change the v15 A verdicts (_thr: no signal; _ren: memorisation signal).

