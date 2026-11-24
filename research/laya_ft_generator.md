# Laya FT stage 1: synthetic generator + same-graph simulator

Code: `experiments/laya_ft/{blocks,graph,generator,build_corpus,parity}.py`, `parity_sim.m`.

- Python Euler (ode1, h=0.01) simulator and `.mdl` emitted from the same `Graph`; inputs = PCHIP control points
  (throttle 7 pts, brake 3 pts, both [0,100], 50 s). Outputs: speed (mph), rpm, gear.
- Composition slots/constraints from `structures.yaml`; deterministic per seed (`generate(seed)`).
- Rejection (all logged in `scores.jsonl`): similarity (at_similarity, thresholds unchanged), unstable (non-finite or >1e7),
  degenerate (speed range < 5 mph over 6 random inputs).

## Gaps vs structures.yaml (known)
- **Stateflow:** StateflowChart families are primitive-block hysteresis/counters (Constant, RelationalOperator, Switch,
  UnitDelay). Synthetic exports therefore have no `STATEFLOW CHART` section; AT has one. wait_ticks not modelled.
- RateLimiter and DeadZone are composites (Sum/Saturate/UnitDelay), exact semantics, no Simulink native blocks.
- TransportDelay -> Simulink `Delay` block (`DelayLength`); `DelayLength` added to code_context PARAMS (this branch only).
- Backlash unused. Second-order shaft: wn capped at 0.9*zeta/h (Euler stability).
- Names: per-role pool (role name, synonyms, CamelCase, neutral blkNN).

## code_context.py whitelist change check
Added `"DelayLength"` to PARAMS. AT export (with and without the .mat) before/after: byte-identical
(sha256 with .mat 3b09d609...f10650, 8578 bytes; without .mat c595a4ce...a20), files in `/workspace/laya-sim-parity/at_export_*`.

## Parity
Not yet run (PC unreachable). `parity.py prepare-generated OUT CORPUS 50` writes the 50 stratified models, inputs, Python
trajectories, selection.json; `parity_sim.m` simulates; `parity.py compare OUT` reports max abs/rel error.
Unverified assumptions to be tested: .mdl loads in MATLAB, Lookup/Lookup2D "Interpolation-Use End Values",
2nd-order TransferFcn realization, Delay/UnitDelay timing, Fcn Expr syntax.
