## What did not run (and why)

* **Phase 6 / v1 protocol**: superseded by v2-final; not run.
* **F16 (Step A)**: smoke only — the official Ψ-TaLiRo example (psy-taliro 3.2.0 master, AeroBench) ran without
  MATLAB (10 Dual-Annealing iterations, ~2 s), but every evaluation returned the same robustness 9.059 (no
  falsification, no input sensitivity visible in 10 samples). Not investigated further (45-min timebox); F16 is not in
  the ranking. Rerun: `cd /workspace/f16smoke && . .venv/bin/activate && PYTHONPATH=aerobench-src/code python f16_smoke.py`.
* **AT1/AT51/AT54/CC1 under v2**: not re-run (time); v1 pilot numbers and B4 references remain in
  `research/final_experiment_report.md` and `results/summary.csv`.
* **H-numeric ablation**: not defined precisely enough to freeze → not run (protocol §8).
* **H-piBO, Dual Annealing, CMA-ES, TuRBO in v2**: optional, not run.
* **CARLA case study**: not tonight's scope.
* **Contamination variants** (renamed / threshold-changed, protocol §8): not started; awaiting the user's decision.
* **B3 on CC5/CC4**: below the planned 10 seeds (6 and 3 done) because of about 35–100 s of LLM latency per evaluation.
  Lanes were still running at report time; rerun or continue with
  `llmfals_lane.ps1 -Jobs "CC5:…;CC4:…" -Budget 100 -Out results\raw\v2_b3`.
* **Ablations**: AT6b has 10 seeds and AT6c 5. None ran on CC4/CC5, where there is no signal to decompose.
* **B3 replay check** (`import_llmfals --replay all`) for the v2 campaigns: not run in this session.
