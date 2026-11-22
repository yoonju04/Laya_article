# Laya fine-tuning, stage 1: powertrain structure list and AT-similarity exclusion rule

Status: committed **before any synthetic generation** (commit message `pre-generation: structure list + AT similarity rule`).
Machine-readable list: `experiments/laya_ft/structures.yaml`. Metric: `experiments/laya_ft/at_similarity.py`.
Constraints honoured: general textbook level only, no AT tables/thresholds/ratios, no LLM calls, no simulation, nothing on AT6a/AT6abc.

## 1. Structure families (26)

Principles: **P1** connection tracing, **P2** timing / lag / integration, **P3** spec logic and direction, **P4** automotive domain.
Sources are cited only generically (introductory vehicle-dynamics, powertrain, control and electric-drive textbooks; see `sources_generic`).

| family | what it is | P1 | P2 | P3 | P4 |
|---|---|:-:|:-:|:-:|:-:|
| driver_input_shaping | dead zone, rate limit, lag on pedal | x | x | | |
| engine_torque_map | 2-D torque map + inertia integrator loop | x | x | | x |
| engine_first_order | gain + lag + rpm derate | | x | | x |
| engine_with_delay | transport delay | | x | | |
| torque_converter | K-factor / torque-ratio lookups, algebraic loop | x | | | x |
| lockup_clutch | capacity-limited torque, engagement slew | x | | x | |
| fixed_ratio_gearbox | single reduction | x | | | x |
| multi_ratio_gearbox | gear index -> ratio lookup | x | | x | x |
| shift_logic_statemachine | Stateflow selector, hysteresis, after(wait) | | x | x | x |
| shift_logic_lookup_thresholds | thresholds from 2-D tables | x | | x | |
| shift_logic_simple_comparator | memoryless schedule | | | x | |
| vehicle_longitudinal | force balance integrated into speed | x | x | | x |
| road_load | drag + rolling (+ grade) | x | | | x |
| brake_system | pedal -> hydraulic lag -> saturated torque | | x | x | x |
| throttle_brake_interlock | brake overrides throttle (premise masks effect) | | | x | |
| wheel_slip_traction_limit | min(force, mu m g) | | | x | x |
| driveline_compliance | 2nd-order shaft | | x | | |
| first_order_lag_sensor | filter lag | | x | | |
| unit_delay_sampling | z^-1 | | x | | |
| cruise_pi_controller | PI + saturation | x | x | x | x |
| cruise_bangbang | relay with band | | x | x | |
| electric_motor_drive | current-loop lag + torque envelope + regen | x | x | x | x |
| battery_power_limit | SOC integrator + derate | | x | x | |
| cvt_ratio_control | continuous ratio map + slew | | x | | x |
| engine_start_stop_fsm | off/cranking/running chart | | x | x | |
| derived_signal_filters | running max/min over windows | | x | x | |

Coverage count over families: P1 11, P2 17, P3 14, P4 13. Each family lists block-level templates (`blocks`, `edges`), generic parameter ranges and a one-line behavioural expectation used by the label checker.
A system is composed from slots (input, source, coupling, gearbox, shift, vehicle, load, brake, modifiers, controller) in `compositions`.
P3-specific pieces: the interlock, saturating limiters, comparators/state machines, controllers, and "direction" (monotone/opposing effects, e.g. brake vs throttle) recorded under `behavior`.

## 2. AT similarity metric

Input is the text rendered by `experiments/sf/code_context.py`; numeric parameters are ignored.
Graph: node = block (label = block type), Stateflow chart/states/transitions as nodes (labels `SFChart`, `SFState[_entry|_during]`, `SFTransition[_after][_guard][_event]`), directed edges for signal lines, subsystem containment and transitions.

* `type_cos`: cosine of block-type multisets.
* `wl_cos`: cosine of pooled Weisfeiler-Lehman label histograms, h = 3, neighbour labels carry direction and edge kind.
* `struct = 0.5 type_cos + 0.5 wl_cos`.
* `name`: fraction of AT's distinctive name tokens present in the candidate. Distinctive = AT block/state name tokens (camel-case split plus joined form) minus a generic automotive/control vocabulary (`GENERIC_VOCAB`, includes textbook component words such as impeller, turbine, road-load). The reference lives in `at_reference.json` (structure and names only, no numbers).

**Exclude a candidate if `struct >= 0.80` or `name >= 0.30`.**

### Threshold rationale (fixed before generation)
Calibration set (`experiments/laya_ft/calib_models.py`; hand-written textbook-style systems, an AT-like composition with different vocabulary, and AT derivatives):

| case | struct | name |
|---|---:|---:|
| point-mass + brake | 0.39 | 0 |
| ARCH CC (cars.mdl) export | 0.46 | 0.11 |
| EV drive | 0.47 | 0 |
| PI cruise | 0.49 | 0 |
| CVT | 0.55 | 0 |
| hybrid power split | 0.71 | 0 |
| manual gearbox + clutch (highest ordinary negative) | 0.75 | 0 |
| AT-like composition, different names, same topology | 0.855 | 0 |
| AT minus state machine | 0.93 | 0.78 |
| AT renamed (contam.py) | 0.94 | 0 |
| AT minus torque converter | 0.97 | 0.78 |
| AT self / AT with changed parameters | 1.00 | 1.00 |

0.80 sits 0.05 above the most similar ordinary architecture (manual gearbox + clutch, which shares gearbox/integrator/lookup structure with AT) and 0.13 below the weakest AT derivative, and it excludes the same-topology composition (0.855). Raising it above 0.855 would let AT-like clones pass; lowering it below 0.75 would remove ordinary multi-ratio drivelines, i.e. most of the domain. The name threshold 0.30 is 3 of AT's 9 distinctive tokens and is aimed at name copies; renamed AT is caught structurally, not by names.
Caveats: the calibration set is small (14 systems); the margin on the negative side (0.05) is thin, so the generator must record every candidate's score (`at_similarity_log.jsonl`) and the realised distribution is reported; the threshold is not to be moved after generation starts. Exclusion also applies to external systems (SLNET, LMCPS) and to AT variants.

### Sanity check results
`python -m experiments.laya_ft.test_at_similarity` passes: AT vs AT = 1.000 (struct and name); AT renamed = 0.940 struct, name 0.00, excluded by structure alone; all ordinary negatives pass, the AT-like composition is excluded.

## 3. Use
`python -m experiments.laya_ft.at_similarity FILE_OR_DIR ...` scores code_context exports (or Simulink text .mdl) and appends one JSON line per file to `experiments/laya_ft/at_similarity_log.jsonl`, then prints min/median/p90/max and number excluded. Limitations: `.slx` inputs must be exported first; AT-derived calibration texts are regenerated by `calib_models.py` rather than committed.
