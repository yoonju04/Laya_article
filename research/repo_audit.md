# Phase 1 — Repository audit (`laya-lite-2` @ 76000ae → worktree `exp-surrogate-falsif`)

Date: 2026-11-20 (PST). Scope: what in `laya-lite-2` can be reused for an ARCH-COMP falsification experiment, what
cannot, and blockers. Nothing in `laya-lite-2` was modified; all new code lives under `experiments/` on the new
local branch `exp-surrogate-falsif`.

## What laya-lite-2 is
A CARLA / MPC→LQR handover testing pipeline (stages 00–10 under `pipeline/`, `run.py` 2317 lines). Its research
question (docs/RESEARCH.md) is unique handover failures per CARLA simulation budget. It has no STL, no robustness
semantics and no ARCH-COMP model. The CARLA SUT is not part of this experiment (brief: ARCH first; CARLA was busy
until 22:44 PST and is not used by any result below).

## Reused (as ideas or code)
| component | file | reuse here |
|---|---|---|
| GP surrogate (Matern-5/2 ARD + White, sklearn), LCB acquisition, batch selection | engine/surrogate.py (06), 07_orchestrator | same model family and acquisition re-implemented for unit-cube pool features in `experiments/sf/methods.py` (`select_gp`); laya-lite-2's version is tied to CARLA run records (judgment.gp_targets), so it is not imported |
| Laya typed-decision client (`LayaInProcess`, `SystemOneClient`) and option→probability features | engine/judges.py | same in-process Laya Router (`laya-rl-agent`) used by `experiments/sf/laya_hints.py`; question bank replaced by 3 generic ARCH templates (no system numbers) |
| deterministic code features (05a, DF-xx) | pipeline/05a_deterministic_features | idea reused as ablation A1 (`experiments/sf/code_features.py`): formulas whose constants are read from the model files |
| code digest for the judge state | engine/code_facts.py, judges.compact_code | same idea, new mechanical Simulink `.mdl` digest (`experiments/sf/code_digest.py`) |
| fixed candidate pool + no-replacement selection | 06/07 | `experiments/sf/pool.py` (scrambled Sobol, fixed seed) |
| ARCH harness pieces | sil-bench `tools/bench/arch_sl.py`, `matlab/arch_sim.m` (bench-feasibility, verified earlier) | STL robustness copied verbatim (`stl_arch.py`); Instance-2 sim used only as a cross-check |

## Not reusable / blockers found
1. **No Instance-1 parameterisation** anywhere (bench-feasibility is Instance 2, piecewise constant). → new
   `arch.py` + `arch_sim_i1.m` reproducing Ψ-TaLiRo / LLM-Falsifier Instance 1 (pchip, model Inports untouched).
2. **Laya cannot write code**: it is a multiple-choice classifier → hints are option probabilities, not feature
   functions. (Generative-LLM feature code would be a separate, labelled experiment; not run.)
3. **Laya context = 1024 tokens**: the first digest (2.4 kB AT) truncated the candidate text away → constant
   features. Fixed by deduplicating the digest and putting requirement + candidate first (state ≤ 708 tokens, 0
   truncated calls on the CC4 test).
4. R2026b ships an SI-unit `sldemo_autotrans_data.mat` that silently breaks Autotrans_shift → verified imperial copy
   (sha256 a6bc4b03…) is used by every harness, including LLM-Falsifier (copied into its `archcomp/`).
5. LLM-Falsifier pins Python 3.9 + matlabengine 9.12.21 (R2022a); PC has Python 3.11 + R2026b → separate venv
   `.venv-llmfals` (psy-taliro 1.0.0b9 installed with `--ignore-requires-python`, rtamt 0.3.5, antlr4 runtime 4.7,
   numpy 1.26.4, openai 2.2.0, matlabengine 26.2.5); patch `experiments/llmfals_sf.patch` (key from env, per-eval log).
