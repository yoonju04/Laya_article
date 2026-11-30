# Laya v17 — static comparison rule for Q2 (Stateflow conditions that change X)

New preregistration, **offline only**. Committed before this rule is applied to any spec. Never edited after this commit; every departure goes to `research/laya_v17_deviations.md` with a time stamp and the reason. This is a comparison rule only. It is not a search metric, it does not change the committed v17 B / B' protocols or verdicts, and it does not replace the §B0.5 rule-based selector already used in the B1 tables.

Source: 윤주 님 t581u. Informal statement: “X(이산 신호)를 바꾸는 Stateflow 전이의 조건식에 가장 많이 등장하는 연속 신호.”

No simulation, no MATLAB engine, no GPU, no Laya call. Results only under `results/laya_v17/B/b1_static_rule/`.

## 0. Scope
The twelve B1 gear items, all labelled **4절 사양**: AT51, AT54, AT51_d2p0, AT51_d3p0, AT54_d2p0, AT54_d3p0, and the `_ren` of each. The SUT is the committed Autotrans model `experiments/models/Autotrans_shift.mdl` (text `.mdl`, parsed as a brace tree; no `.slx` unzip and no MATLAB). Dwell variants share that same model; only the STL dwell differs, which does not change the chart.

## 1. How X is identified
X is the discrete signal of the first discrete-signal value atom in the spec’s mechanical B0.1 parse (the same parse as `experiments/laya_v17/b0_menu.py`). For every one of the twelve items that atom is the gear predicate: X = `gear` on a named item and X = `sig05` on the corresponding `_ren` item. The chart is always read under the model’s native names (`gear`, `speed`, …). A `_ren` answer is obtained after the pick, by the B0.1 port map (throttle→sig01, brake→sig02, speed→sig03, RPM→sig04, gear→sig05).

## 2. Which Stateflow transitions count
All transitions of every Stateflow chart in the model are considered. A transition **changes X** if and only if at least one of the following holds:

1. Its **action** (`{…}` in the transition label) contains an assignment to X (the identifier X, or its native name `gear` when the item is `_ren`).
2. Its **destination state** has an entry, during, or exit action that assigns to X, and its **source state** does not assign the same constant to X (a change, not a self-loop that re-writes the same value). A transition with no source state (a default / initial transition into the chart) is **not** counted: it initialises X, it does not change it.
3. Its **action** broadcasts or sends an event (or message) that is the trigger of a transition already qualified by (1) or (2) in the same chart (one hop only). This includes labels such as `{gear_state.UP}` when a gear-state transition triggered by the event `UP` qualifies under (2).

Transitions that only enter a waiting or selection state, and do not themselves satisfy (1)–(3), do not count, even if a later transition from that state may change X.

## 3. How condition expressions are parsed
A transition `labelString` is interpreted with the usual Stateflow form  
`trigger[condition]{action}`  
(each part optional). An `after(…)` (or similar temporal) prefix is a **trigger**, not a condition. Only the text inside the first `[…]` is the **condition expression** (조건식). If that part is absent, the transition contributes no identifiers.

Identifiers in the condition are tokens matching `[A-Za-z_][A-Za-z0-9_]*`. Event names, `tick`, and chart **parameters** (Stateflow `PARAMETER_DATA`, e.g. `TWAIT`) are not continuous signals and are discarded. String literals and comments are not present in these labels; a `%` starts a comment and is stripped.

## 4. Mapping to model I/O names
An identifier that remains is a continuous-signal candidate only if it can be mapped to a **top-level model inport or outport**, excluding X:

- If it is the name of a top-level inport or outport, that is the mapping.
- If it is a Stateflow chart input or output, follow Simulink lines (including branches, Goto/From, and identically named subsystem ports) from that chart-subsystem port until a top-level inport or outport is reached.
- Do **not** treat a lookup-table or other computed output as an alias of that block’s inputs. An intermediate such as `up_th` / `down_th` therefore does not map to `throttle` or to X, and is left unmapped.

Unmapped identifiers are recorded but do not vote. The eligible names for this model are `throttle`, `brake`, `speed`, `RPM` (native) and, after the B0.1 map, `sig01`–`sig04` on `_ren` items. `gear` / `sig05` (= X) never votes.

## 5. Counting unit, tie-break, and “no answer”
**Counting unit:** each qualifying transition contributes **1** to each distinct mapped eligible name that occurs at least once in that transition’s condition (presence per transition, not token repeats inside one condition).

**Pick:** the unique name with the strictly greatest count. If two or more eligible names share the maximum count and that count is at least 1, the pick is the earliest of those names in the fixed port order `throttle`, `brake`, `speed`, `RPM` (or `sig01`, `sig02`, `sig03`, `sig04` on `_ren`).

**No answer (정의 없음):** there is no qualifying transition, or the maximum count is 0 (no mapped eligible name appears in any qualifying condition).

## 6. Report
For each of the twelve items: the pick or 정의 없음, the per-name counts (mapped and unmapped), and the list of qualifying transitions (source, destination, condition, why it qualified). Also a comparison table against human Q2 and Laya B' Q2 (`results/laya_v17/Bprime/bprime_scores.json`). No simulation and no sign test.
