# v20 R1 (offline replay, CPU only)
- `r1_states.json` — prepared states (experiments/laya_v20/r1_prep.py): per-spec template supports, A prior, 299 oracle states.
- `r1_models.json` — η CV, E gate (and time-masked gate), F standardisation, G ridge statistics, SP*, logistic.
- `r1_results.json` — all replay metrics per seed / spec / macro, selection of P (experiments/laya_v20/r1_offline.py).
- `r1_table.md` — the report table. `r1_latency_pc.json` (decisive, PC .venv-bench), `r1_latency_box.json` (reference).
Reproduce: `python -m experiments.laya_v20.r1_prep && python -m experiments.laya_v20.r1_offline` (box, ~20 s).
