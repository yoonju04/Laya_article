# Final Evaluation Specification Selection (Pre-Registered Before v12)

Committed before running Laya v12 and before inspecting any held-out or final confirmation specification/model (`AT6a`, `AT6abc`, or reserved confirmation models).

## 1. Development Specs (Already Used)
- **`AT6b`**: `((G[0,30] (rpm < 3000)) -> (G[0,8] (speed < 50)))` on `AT` (10D: throttle 7 + brake 3, 50s, Instance 1). Mid-difficulty development spec used in v2–v12.
- **`AT6c`**: `((G[0,30] (rpm < 3000)) -> (G[0,20] (speed < 65)))` on `AT` (10D, 50s, Instance 1). Mid-difficulty development spec used in v2–v12.
- *(Earlier v2/v5 dev also used `CC4` and `CC5`; not used in v6–v12.)*

## 2. Final Confirmation / Held-Out Specs (Never Opened or Run During Dev)
Used **only** in a separate post-dev confirmation protocol (new unseen seeds `1–30`), never inspected or run during v6–v12:
- **`AT6a`**: Held-out `AT` implication spec (reserved for final confirmation).
- **`AT6abc`**: Held-out `AT` conjunction spec (reserved for final confirmation).
- **Final confirmation models**: Any reserved confirmation-only models/specs held out from v6–v12 development.

## 3. External Comparison Specs (ARCH-COMP / Baseline Reference)
Included strictly for external comparison on the verified `AT` Instance-1 harness (not for tuning):
- **`AT1`** (`G[0,20] (speed < 120)`): **Easy — solvable by a single endpoint value** (constant `throttle=100, brake=0` reaches 120 mph at `t=19.91s`, `rho = -0.2133`; LLM-Falsifier `10/10` in `1.0` sim).
- **`AT2`** (`G[0,10] (rpm < 4750)`): **Easy — solvable by a single endpoint value** (constant `throttle=100, brake=0` exceeds 4750 rpm within `[0,10]s`; max rpm `4857`, ARCH-COMP FReaK `10/10` median `2.0`).
- **`AT52`** (`G[0,30] ((not g2 and F[0.001,0.1] g2) -> F[0.001,0.1] G[0,2.5] g2)`): Non-endpoint transient gear-2 dwell spec (requires shifting into and back out of gear 2 within `< 2.5s`; ARCH-COMP `10/10`, FReaK median `2.0`).
- **`AT53`** (`G[0,30] ((not g3 and F[0.001,0.1] g3) -> F[0.001,0.1] G[0,2.5] g3)`): Non-endpoint transient gear-3 dwell spec (requires shifting into and back out of gear 3 within `< 2.5s`; ARCH-COMP `10/10`, FReaK median `2.0`).

## 4. Excluded Specs & Benchmarks (One-Line Reason Each)
- **`NN` (`NN1`, `NN2`, `NNx`)**: Neural-network controller Simulink model is not ported or verified on our `arch_sim_i1` harness.
- **`SC` (`SCa`)**: Steam Condenser model is not ported or verified on our `arch_sim_i1` harness (and most Instance-1 ARCH tools achieve `0/10`).
- **`AFC` (`AFC27`, `AFC29`, `AFC33`)**: Needs Simulink Control Design blocks unverified on this PC and is Instance-2-only in ARCH-COMP.
- **`F16` (`F16a`)**: Uses the Python `aerobench` simulator rather than the MATLAB/Simulink `arch_sim_i1` harness.
- **`PM`**: Pacemaker model (new in ARCH-COMP 2025) is not ported or verified on our `arch_sim_i1` harness.
- **`AT51`, `AT54`**: Discrete-gear dwell specs with flat `0.5` robustness across non-falsifying traces; redundant with `AT52`/`AT53` for external comparison.
- **`CC1`, `CC2`, `CC3`, `CC5`, `CC4`**: `CC1`/`CC5` saturate easily (`FR=1.0`), `CC4` is near-infeasible at budget 100 (`FR <= 0.10`), and `CC` has anonymous port names (`In1/In2`).
