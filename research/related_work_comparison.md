# Related work: what each method uses, budgets, and how it enters our comparison

All claims carry their source. "Re-run" = executed in our harness under our budget; "reference" = published
number only (different budget / harness / parameterisation, never used for a superiority claim).

| | A. LLM-Falsifier | B. GLLMPro (ISSTA 2026) | C. BO for falsification (TECS 2025) | Random / Sobol | GP-BO | TuRBO-1 | CMA-ES | **Ours (O1/O2)** |
|---|---|---|---|---|---|---|---|---|
| source | ArjomandBigdeli, Zhou, Bak, arXiv 2609.20752v1; code github.com/aliabigdeli/llm-falsifier @8a8ba19 | Kaya, Porres, PACMSE 3(ISSTA) art. 48, doi 10.1145/3832139; artifact zenodo 21294060 (2026-07-10); code stgem2/stgem | Ramezani, Šehić, Nardi et al., ACM TECS 24(3), doi 10.1145/3711922 (Chalmers copy) | — | Rasmussen & Williams; LCB as in C §4.1.2 | Eriksson et al. NeurIPS 2019, github.com/uber-research/TuRBO | Hansen; pycma 4.6.0 | this repo |
| what the optimiser sees | STL, signal names (parsed from .mdl), history of 10 samples + ρ, output values at control-point times, critical time (MP4) | requirement, SUT interface, evaluation history; admission gates (schema, constraint, in-batch and history novelty) | ρ only (black box); π-BO prior variant | nothing | ρ | ρ | ρ | ρ + pre-simulation Laya hint features (3 option probabilities per candidate from code digest + requirement + candidate) |
| reads model internals / code | no (paper §6 names gray-box info as future work) | no (interface only) | no | no | no | no | no | **yes, via a mechanical digest (Stateflow transitions/states, lookup tables)** |
| LLM in the loop | every iteration (gpt-5-mini, reasoning high; 81.8 s/iteration on AT, paper §6) | every batch (GPT-5 2025-08-07, batch ≤ 8) | none | none | none | none | none | none in the loop; Laya once per pool row, before any simulation |
| budget in paper | 100 sims, 10 runs | ARCH rules (FR out of 10; max reported mean 645 → ≥ 1500-type budget; exact cap not re-verified) | 1000 sims, 20 repetitions, 2n initial points | — | — | — | — | pilot 48, planned main per protocol |
| parameterisation | ARCH 2025 Instance 1 (Ψ-TaLiRo: pchip, evenly spaced control points) | ARCH-COMP 2024; AT inputs as 6 piecewise segments in the archived histories (`THROTTLE`/`BRAKE` length 6) | Breach; Instance 1/2 per ARCH19 (CC4 Instance 1 = 8 dims) | ours | ours | ours | ours | ours = A's |
| our specs reported | AT1 10/1.0, AT51 0, AT54 0, CC1 10/1.0, CC4 5/58.6 (Tables 1/3) | GPT-P: AT1 10/1.0/1.0, AT51 10/36.5/36.4, AT54 10/87.0/161.0, CC1 10/1.0/2.4 (FR/median/mean, `paper_results_expected/rq1_results.csv`); **CC4 not among its 19 requirements** | CC4 Inst.1: vanilla BO 0%, TuRBO-LCB 80% (348), TuRBO-TS 75% (431), LSF 40%, HCR 0% (Table 2); AT1/AT5x not in Tables 1–2 | — | — | — | — | pilot only (below / report) |
| role here | **B4, re-run** (paper main setting, our budget 48 in the pilot, seeds 1–3) via its own Ψ-TaLiRo code + verified .mat; every proposed input logged and replayable in our SUT | reference only (needs GPT-5 + stgem Simulink host install; different parameterisation) | reference; its best family (TuRBO, LCB) is re-run as B3a / B1 acquisition | B0 re-run (pool order) | B1 re-run (pool, LCB β=2) | B3a re-run (reference code, continuous domain) | B3b re-run | O1/O2 |

## Notes that limit comparability
- A and B report against ARCH-COMP tools with budget 1500; our pilot budget is 48. FR at 48 is not comparable to
  FR at 1500 or 100.
- B counts ρ ≤ 0 as falsified (archived AT51 seed 1 best ρ = 0.0, status "Falsified"); ARCH and we use ρ < 0.
- C uses Breach with Max semantics, Instance-1 CC4 with 8 dimensions; ours (and A's) has 20.
- Pool-based methods (B0, B1, B2, O1, O2, A*) can only pick rows of the fixed 1024-point Sobol pool; TuRBO and
  CMA-ES search the continuous cube. Whether the pool contains a falsifying row at all is measured post hoc by an
  oracle pass over the pool (never visible to any method) and reported.

## Addendum (v2-final, 2026-11-21): closest neighbours of the v2 design

Sources checked on 2026-11-21 (arXiv/NeurIPS pages). Only claims visible in those sources are stated.

| Work | What the LLM does | Where the knowledge enters BO | Relation to our arms |
|---|---|---|---|
| **LLAMBO** — Liu et al., *Large Language Models to Enhance Bayesian Optimization*, ICLR 2024 (arXiv 2402.03921) | LLM acts as zero-shot warm-starter, surrogate and candidate sampler, using natural-language problem descriptions and observed data | proposals and the surrogate itself | Uses observed outcomes in the prompt; our protocol forbids this for hint generation. Closest to B3 (LLM-Falsifier) in spirit, not to O1/O3. |
| **CAAFE** — Hollmann, Müller, Hutter, *Large Language Models for Automated Data Science: Introducing CAAFE for Context-Aware Automated Feature Engineering*, NeurIPS 2023 (arXiv 2305.03403) | LLM writes Python feature code from a dataset description; features are kept if validation improves | feature space of a downstream model | Our O1/O2 ("H-code") are CAAFE-style but **without** outcome-based keep/reject (no robustness reaches the generator); this is the "generative features" control for O3. |
| **QA-Emb** — Benara et al., *Crafting Interpretable Embeddings for Language Neuroscience by Asking LLMs Questions*, NeurIPS 2024 | LLM answers a fixed set of yes/no questions per input; each answer is a feature; questions chosen for a downstream ridge regression | feature space (binary answers) | Closest analogue of Laya's role: a judge answering multiple-choice questions. Difference: our questions are about the *model code* (once per spec), and the answers fill blanks of numeric feature templates and set prior variances, rather than being features per sample. |
| **LLINBO** — Chang et al., *LLINBO: Trustworthy LLM-in-the-Loop Bayesian Optimization*, arXiv 2505.14756 (v3, Oct 2026) | an LLM-based agent proposes designs; GP posterior decides whether to accept them (Transient / Justify / Constrained mechanisms) with no-harm regret guarantees | candidate proposals, gated by a GP | A possible future arm (LLM proposals gated by our GP); not run. Its "no-harm" framing matches our B0g/B1 controls: hints must not lose to the plain generator. |

Positioning: none of these uses a multiple-choice judge reading **simulation-model source code** to (i) fill template
blanks with code constants/signals and (ii) convert importance ratings into surrogate priors, evaluated with fixed
ground truth and chance baselines. Novelty is about the combination, not any single ingredient; the experimental
answer to whether it helps is in `research/final_report.md`.
