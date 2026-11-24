# Benchmark verification (v2-final) — written before any v2 result

| spec | ARCH-COMP 2025 Table 2 | llm-falsifier archcomp | ours (`stl_arch.py`) | Instance-1 difficulty (ARCH 2025, ≤1500 sims) |
|---|---|---|---|---|
| AT6b | (□[0,30] ω<3000) → (□[0,8] v<50) | `((G[0,30](rpm<=3000)) -> (G[0,8](speed<=50)))` RTAMT dense | `_at6(v,w,8,50)` = IMP(G(3000−ω,0,30), G(50−v,0,8)) at t=0 | Ψ-TaLiRo 9/10 (mean 544.6), FReaK 10/10, ForeSee 10/10 |
| AT6c | (□[0,30] ω<3000) → (□[0,20] v<65) | same with 20 / 65 | `_at6(v,w,20,65)` | Ψ-TaLiRo 10/10 (249), most tools 10/10 |
| CC5 | □[0,72] ◇[0,8]((□[0,5] y2−y1≥9) → (□[5,20] y5−y4≥9)) | `G[0,72](F[0,8]((G[0,5](y21>=9)) -> (G[5,20](y54>=9))))` | `CC_REQS["CC5"]` | Ψ-TaLiRo 10/10 (42.3) |
| CC4 | □[0,65] ◇[0,30] □[0,5] y5−y4≥8 | `G[0,65] F[0,30] G[0,5] (y54>=8)` | `CC_REQS["CC4"]` | hard: Ψ-TaLiRo 0/10 Instance 1 (v1 pilot: only B4 1/3) |

Strict vs non-strict comparison changes no robustness value. Parameterisation (both): AT throttle 7 cps [0,100], brake 3
cps [0,325], 50 s; CC throttle 10 + brake 10 cps [0,1], 100 s; pchip. Our SUT ≡ LLM-Falsifier SUT verified bit-identical
on AT1 in v1; dense (RTAMT) vs discrete (0.01 s) robustness agreement is re-checked by replaying every B3 evaluation
(`import_llmfals.py --replay all`), reported in the final report.
Decision: AT6b/AT6c suitable (official, mid difficulty, feasible in Instance 1) → kept, no replacement.

Environment: see `research/environment.md` (filled at run time).
