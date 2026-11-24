## Summary (observed results only; main runs complete at 08:36 PST)

* **Main runs are complete**: 4 specs × 9 surrogate-family arms × 30 seeds, budget 100 (1,080 campaigns). B3
  (LLM-Falsifier, gpt-5-mini) has 24 seeds on AT6b and AT6c, 6 on CC5 and 3 on CC4 (CC B3 lanes were still running
  at report time).
* **No surrogate or hint arm beats the plain candidate generator (B0g)** on any spec after Holm correction. Under the
  fixed rule this means the effect comes from the candidate generator. Final FR@100: AT6b B0g 0.80, B1 0.60, P1 0.83,
  O1 0.67, O3 0.90; AT6c B0g 0.90, B1 0.83, P1 0.93, O1 0.93, O3 0.90.
* **P1 (human hints) does not significantly beat B1 on any spec**, so per the rules **hint methods are not ranked**. The
  closest case is AT6b: ΔTTFF −15.6 with CI [−26.3, −5.6] but p_Holm 0.058.
* **Laya (O3) vs CAAFE-style features (O1, same GP):** no detectable difference on any spec.
  - O3 > O2 (ridge surrogate) on AT6b only. The literal rule is met there, but this is reported as mixed/ambiguous
    because O3 ≈ O1.
  - Decomposition ablations (AT6b, 10 seeds; AT6c, 5 seeds): no AB arm differs significantly from O3 after Holm. That
    includes fill-only, importance-only, the permuted-Laya control and the random-feature control.
* **The B3 LLM-Falsifier dominates on AT6b/AT6c**: FR 1.00 with median TTFF 4–5, against 52–80 for the surrogate arms.
  The paired difference against O3 and B1 is significant. It reads robustness feedback in its prompt, so it is a
  reference, not an ablation.
* **CC5 is easy** (random search already reaches FR 1.0, median TTFF 18), so it has no discriminative power.
  **CC4 is hard for every surrogate arm** (FR@100 ≤ 0.10). B3 falsified CC4 in 3/3 completed seeds (TTFF 62–83), but n
  is small.
* **Laya fill-in accuracy**, all 8 specs, against chance:
  - X: 0.84 vs 0.40 (p ≈ 1e-15);
  - window: 0.70 vs 0.42 (p ≈ 2e-7);
  - θ: 0.30 vs 0.17 (n = 10, p = 0.23, not significant).

  Laya importance ratings were nearly uniform, so the O3 prior is close to flat.
* **Cost:** gpt-5-mini total ≈ $10.2 of the $60 cap ($0.39 for hint generation, ≈ $9.8 for B3).
