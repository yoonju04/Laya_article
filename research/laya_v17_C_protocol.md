# Laya v17 part C — FReaK as a fair baseline

Committed before any attempt to obtain or run FReaK on our SUT. Never edited after this commit; every
departure goes to `research/laya_v17_deviations.md` with a CST time stamp and the reason.
Source: 윤주 님's v17 spec (message t561u), section C.

Exploratory. Results only under `results/laya_v17/C/`. Earlier versions' documents and results are not
modified. LLM-F is not rerun (C2).

## 0. Scope
- C0 (availability, licence, dependencies) is reported first. C1 runs only if usable code or an
  ARCH-COMP reproducibility package is obtained. C2 is the record if it is not.
- If C1 runs, specs are AT51, AT54, AT6b, AT6c, seeds **1–10**, budget 100. AT51 and AT54 are labelled
  "4절 사양". Seeds 1–10 on these four specs were used in earlier work (v15 B3, v13, v2_b3); they are
  the seeds the brief specifies for a fair published-baseline comparison and are used as written.
- Forbidden specs, official ρ < 0, TTFF censoring at 101, MATLAB / RAM / process / push rules: as in
  the part A protocol §0. Found counterexamples are replayed on our SUT (`arch.input_table` +
  `arch_sim_i1` / `robustness_from_trace`).

## C0. Availability
Record, before any C1 campaign:
- whether the FReaK source and/or an ARCH-COMP falsification reproducibility package that contains
  FReaK can be obtained (URL, commit or archive, date accessed);
- licence;
- dependencies, including MATLAB toolboxes or other commercial licences;
- whether the package can be run against our Autotrans / chasing-cars SUT.

## C1. If obtainable
- This protocol already covers the run; no second protocol is written. A short C1 start note (package
  identity, input-format decision) is appended to the deviations log only if the format cannot match
  ours.
- Budget 100, seeds 1–10, specs AT51, AT54, AT6b, AT6c.
- Input format: match ours if possible — AT throttle 7 control points in [0, 100], brake 3 in [0, 325],
  piecewise-cubic / pchip interpolation as in our Instance-1 harness. If FReaK cannot be configured
  that way, run its default parameterisation and state the difference (dimension, interpolation,
  horizon, sample step) in the results table.
- Replay every claimed counterexample on our SUT; a disagreement is reported and is not counted as a
  counterexample in our table.
- Report: per-spec successes, mean number of simulations (and mean TTFF on our accounting), the input
  format used, licence/dependency summary.

## C2. If not obtainable
Record that fact and the reason (not found, licence blocks use, missing toolbox, build failure, …).
Do not rerun LLM-F: the published LLM-F AT51 / AT54 figures (0/10 on the same SUT class and budget)
already stand as a literature reference, and the brief forbids a new LLM-F run.

## Execution
C0 may be researched as soon as this protocol is committed (no MATLAB). C1, if any, starts after
part A U / U-D and part B2, under the shared engine cap.
