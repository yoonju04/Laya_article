# Benchmark inventory (ARCH-COMP FALS) and executability on the PC (MATLAB R2026b)

Sources: ARCH-COMP 2025 FALS report (Khandait et al., EPiC, easychair.org/publications/paper/xX5W; box copy
`/workspace/benchsrc/reports/arch25.pdf`, Table 2 formulas, Table 5 Instance-1 results); LLM-Falsifier code
(github.com/aliabigdeli/llm-falsifier @ 8a8ba19, `archcomp/*_all_specs.py`); our runs on DESKTOP-S045UOP.

## Selected specs (Instance 1, Ψ-TaLiRo / LLM-Falsifier parameterisation)
| spec | formula (ARCH Table 2) | inputs (control points, pchip, end points incl.) | dim | horizon | executable here | sim time (1 lane, this PC) |
|---|---|---|---|---|---|---|
| AT1 | G[0,20] speed < 120 | throttle 7 on [0,100], brake 3 on [0,325], over 0–50 s | 10 | 50 s | yes | ≈0.75–0.95 s |
| AT51 | G[0,30] ((¬g1 ∧ F[.001,.1] g1) → F[.001,.1] G[0,2.5] g1) | same | 10 | 50 s | yes | ≈0.75 s |
| AT54 | same with g4 | same | 10 | 50 s | yes | ≈0.75 s |
| CC1 | G[0,100] y5−y4 ≤ 40 | throttle 10, brake 10 on [0,1], over 0–100 s | 20 | 100 s | yes | ≈1.0 s |
| CC4 | G[0,65] F[0,30] G[0,5] y5−y4 ≥ 8 | same | 20 | 100 s | yes | ≈1.0 s |

Not used: AFC (needs Simulink Control Design blocks; not checked on this PC), F16 (Python aerobench; not on the same
harness), NN/SC/PM (not in the pilot scope). They are listed as not verified, not as not executable.

## Correctness checks (experiments/tests/check_arch_sut.py, run 2026-11-20 on the PC)
- C1 determinism: same input twice → identical robustness on all 5 specs.
- C2 Instance-1 (pchip, our `arch_sim_i1`) vs the verified Instance-2 harness (`arch_sim`, ZOH) on constant inputs
  (pchip of a constant = the constant): 15 cases, **max |Δρ| = 0.0**. (First attempt fed Instance 2 a single-row
  table, which Simulink ignored — a test bug, fixed with a two-row table; recorded.)
- C3 physics: throttle 0 → max speed 5.28 mph; throttle 100 → gears {1,2,3,4}, speed reaches 120 mph at t = 19.91 s,
  max 154.7 mph, max rpm 4857.
- Cross-harness: LLM-Falsifier (Ψ-TaLiRo + RTAMTDense, its own sim code) evaluated throttle 100 / brake 0 on AT1 at
  ρ = −0.21327149261522038; our SUT gives −0.21327149261522038 for the same input (bit-identical).

## Published reference numbers (FR out of 10 / mean sims; not re-run, different budgets)
| spec | ARCH-COMP 2025 best (Table 5, budget 1500) | LLM-Falsifier gpt-5-mini high (budget 100) |
|---|---|---|
| AT1 | FReaK 10 / 4.8 | 10 / 1.0 |
| AT51 | FReaK 10 / 8.7 | 0 |
| AT54 | FReaK 10 / 2.4 | 0 |
| CC1 | FReaK 10 / 3.6 | 10 / 1.0 |
| CC4 | FReaK 10 / 176.7 (others ≤ 7/10) | 5 / 58.6 |

AT51/AT54 are not hard for the best ARCH tools; CC4 is the hard one. AT5x robustness is flat at 0.5 for most
inputs (discrete gear; also stated by the LLM-Falsifier paper and seen in our pilot: best ρ = 0.5 in every
non-falsified AT5x campaign).
