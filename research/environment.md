# Environment record (v2-final run, 2026-11-21)

**Simulation PC** (DESKTOP-S045UOP): Windows 11 Pro; AMD Ryzen 9 8940HX (16 cores / 32 threads), 31.1 GB RAM;
GPUs NVIDIA GeForce RTX 5070 Laptop + Radeon 610M (not used by the simulations); MATLAB/Simulink R2026b; MATLAB Engine for
Python 26.2.5. Python 3.11.9 in `.venv-bench` (numpy 2.4.6, scipy 1.17.1, scikit-learn 1.9.1, torch, gpytorch, cma)
for the surrogate family, gate and replay; `.venv-llmfals` Python 3.11 (psy-taliro 1.0.0b9 installed with
--ignore-requires-python --no-deps, rtamt 0.3.5, antlr4 runtime 4.7, numpy 1.26.4, openai 2.2.0) for LLM-Falsifier
(llm-falsifier@8a8ba19 + `experiments/llmfals_sf.patch`). Models: ARCH-COMP `Autotrans_shift.mdl` + imperial
`sldemo_autotrans_data.mat` (sha a6bc4b03…), `cars.mdl` (copies under `experiments/models`).
Lanes run at BelowNormal priority; the laptop was on AC (caveat: thermal throttling not monitored).

**Box** (Linux, 8 vCPU, 15 GB RAM, no MATLAB): Laya 0.4.17 (Router "multilingual", model id laya-rl-agent, checkpoint
max_len 1024, CPU) in `/workspace/.venv-laya` (Python 3.13); gpt-5-mini hint generation via the OpenAI Responses API
(model `gpt-5-mini-2025-08-07`, reasoning effort high; key from the process environment only) in
`/workspace/venv-bench` (Python 3.13); analysis (summaries, statistics, figures).

**F16 smoke (Step A)**: Python 3.10.22 venv `/workspace/f16smoke/.venv`, psy-taliro 3.2.0 from
github.com/cpslab-asu/psy-taliro @887f2dc (the official `examples/f16.py`), AeroBenchVVPython @94d4464 on PYTHONPATH,
pybanquo 0.1.1. No MATLAB needed.

**LLM API access**: OpenAI API (gpt-5-mini) available on both machines (key loaded only into process environments;
never printed or written).
