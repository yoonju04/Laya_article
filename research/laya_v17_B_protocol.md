# Laya v17 part B — Laya reads the condition and picks a progress metric J

Committed before any v17 part B Laya scoring or GP campaign. Never edited after this commit; every departure
goes to `research/laya_v17_deviations.md` (append-only, shared with A–D) with a CST time stamp and the reason.
Source: 윤주 님's v17 spec (message t561u), section B. Part A is a separate protocol.

Exploratory. Results only under `results/laya_v17/`. Earlier versions' documents and results are not modified.

## 0. Scope and constraints
- B0 (this file, plus the machine-generated question menu and the J-assembly implementation committed with it)
  is committed before any Laya scoring.
- B1 is offline (GPU, minutes). B2 is online GP, budget 100. B3 is the pre-fixed verdict.
- Specs used in B1: AT1, AT51, AT54, AT6b, AT6c, CC1, CC4, CC5; dwell-only variants AT51 and AT54 × {2.0 s, 3.0 s}
  (offline only); and a `_ren` (neutralised signal names) of each of the above. B2/B3 run AT51 seeds 11–50
  (primary) and AT54 seeds 11–30 (auxiliary), and conditionally AT6b/AT6c seeds 21–30 (see §B2).
- AT51 and AT54 are §4 excluded specs of `research/eval_spec_selection.md`. Every result table labels them
  **"4절 사양"**.
- Forbidden (code refuses): AT6a, AT6abc, AT2, AT52, AT53, CC2, CC3, CCx, Track-C, the final confirmation model.
- Counterexample = official ρ < 0 (ρ = 0 is not). TTFF censored at 101. Budget 100.
- Seeds 11–50 (AT51) and 11–30 (AT54) were not used in v15 B3 (that used 1–10). AT6b/AT6c 21–30 follow part A
  (the v2_b3 LLM-F prior on seeds 1–24 is disclosed in the part A protocol).
- Independence: B1 and the B0 questions contain only the condition text, signal names, time windows and the L4
  model encoding. No robustness, margin, weight, gold or simulation result enters a Laya input or any LLM prompt.
- Resources, sleep-prevention, process and push rules: as in the part A protocol §0 (shared). GPU is one job
  at a time: B1 finishes before R3-D / R3 (part A).
- Human J for arm GP-J is the frozen v15 function at commit `01c80fe51acd`
  (`experiments/laya_v15b/j_frozen.json`: D_CAP = 20 s, M_SCALE = 18 mph, BRANCH = gray, V_REF = 51 mph).

## B0. Menu, questions, J assembly, reference answers (committed before scoring)

### B0.1 Mechanical parse
Each spec's STL (from `arch.SPECS` / `stl_arch.AT_REQS`, and the two dwell variants obtained by replacing the
2.5 s dwell in AT51/AT54 with 2.0 s or 3.0 s) is parsed mechanically for: (i) continuous-signal atoms
(inequalities on speed, rpm, or CC outputs); (ii) discrete-signal value atoms (gear predicates `g_i` on AT51/AT54).
Option text is filled with the actual signal names and values from that parse. Name mapping to model ports
follows `experiments.laya_v5.arch_questions` (AT: rpm → RPM; CC: y_i → Out_i, inputs In1/In2).

`_ren` variants keep the same atoms and numbers and replace every signal / port name with the v15-style neutral
labels `sig01`, `sig02`, … (throttle/In1, brake/In2, speed, RPM, gear, or Out_1… in a fixed per-model order
recorded in the menu file). No original name remains in a `_ren` state or question.

### B0.2 Questions (language and format)
Question / option wording is English and uses the same format as `experiments/laya_ft/questions.py`
(`type="choice"`, `instructions`, `criteria` dict). The Korean sentences in the v17 brief are the meaning, not
the prompt language (arch_questions.py is English). A short goal prefix in the same style as `questions.goal`
states that a violation needs the SPEC to fail; the full STL is only in the state header, not repeated in the
question.

**Q1** instructions: "Which measurement best shows how close we are to violating this condition?"
Criteria (option ids are fixed; unavailable options are omitted, not left blank):
- **o1:** "whole-condition robustness rho"
- **o2:** "the minimum of the per-atom margins"
- **o3:** "the shortest time discrete signal {X} stayed at value {s}" — only if the condition has a
  discrete-signal value atom. For AT51, (X, s) = (gear, 1); for AT54, (gear, 4).
- **o4:** "the shortest interval between changes of {X}" — same presence condition as o3.
- **o5:** "the maximum or minimum of a continuous signal that appears in the condition"
  (the instruction names those signals).
- **o6:** "the first time {X} entered value {s}" — same presence condition as o3.

**Q2** is asked only if Q1's chosen option is o3, o4 or o6: "Which signal most directly affects {X} changing
to value {s}?" Candidates: every model input and output port (AT: throttle, brake, speed, RPM, gear; CC: In1,
In2, Out1–Out5), using the same names as the state. `_ren` uses the neutral labels of §B0.1.

### B0.3 J assembly (one spec-independent rule)
Lower J is closer to a counterexample. Constants default to the v15 freeze: D_CAP = 20 s, M_SCALE = 18 mph,
and, when the gray-box shift table is used, BRANCH = gray and V_REF = 51 mph (`01c80fe51acd`).

- **o3 or o4** (staged, same structure as v15 J: no entry worse than a dwell after entry):
  - *Entry* for o3: discrete signal X has taken value s at least once in the scoring window. For o4: X has
    changed at least twice (so at least one interval between changes exists).
  - *After entry, o3:* `J = (min(d_min, D_CAP) - T_req) / D_CAP`, where `d_min` is the shortest time X stayed
    at s and `T_req` is the dwell required by the STL if one is present (2.5 s on AT51/AT54; 2.0 s or 3.0 s
    on the offline dwell variants), otherwise `T_req = 0` and the formula still holds. Official AT51/AT54
    falsification remains ρ < 0, which agrees with J ≤ 0 when T_req is the STL dwell and d_min is the same
    dwell that ρ uses.
  - *After entry, o4:* `J = min(g_min, D_CAP) / D_CAP`, where `g_min` is the shortest interval between
    changes of X (no STL threshold; smaller is closer).
  - *No entry:* `J = 1 + delta`, with `delta ∈ [0, 1]` an entry-distance of the **Q2** signal. If that signal
    has a model shift table (AT gear-shift thresholds as a function of throttle; used when Q2 is speed),
    delta is the v15 gray-box entry branch (the same formulae as `experiments/laya_v15b/b_sut.py` with the
    frozen M_SCALE, BRANCH, V_REF). Otherwise delta is the shortfall of the Q2 signal to the threshold that
    would produce entry, divided by that signal's range, clipped to [0, 1]; if no such threshold exists,
    delta = 1.
- **o1:** J is official whole-condition ρ (already a signed margin; no further range scaling).
- **o2:** J is the minimum per-atom margin (same units as ρ).
- **o5:** J is the signed slack of the relevant max or min (direction taken from the STL inequality) divided
  by that signal's range. Example: AT1 `G[0,20] (speed < 120)` uses (120 − max_[0,20] speed) / (speed range).
- **o6:** J = t_first / T if X has entered s, else J = 1, where T is the model horizon (AT 50 s, CC 100 s).

Signal ranges: AT throttle [0, 100], brake [0, 325], speed [0, 150] (the conventional AT range used with
V_REF), RPM [0, 5000], gear [1, 4]; CC In1/In2 [0, 1], Out_i [0, 50] unless a tighter bound is already in
`stl_arch` / `arch.MODELS_I1`, in which case that bound wins and is recorded.

### B0.4 Human reference answers (agreement coding)
- AT51, AT54 (and their dwell variants): **o3 + speed** (Q2 = speed). Label: 4절 사양.
- AT1, AT6b, AT6c, CC1, CC4, CC5: **o1 or o2** (either Q1 choice counts as agreement; Q2 is not required).
- `_ren` uses the same option ids (o1–o6) and, for Q2, the same underlying signal (speed), compared after
  mapping neutral names back.

### B0.5 Rule-based selector (comparison only, committed)
"If G contains a discrete-signal value atom then o3, else o1." Q2, when o3 is selected, is the first
continuous input or output that appears in a shift table for X, else the first input port (AT: speed for
gear, because of the shift table; CC: In1). This selector is not used as a search metric in B2.

## B1. Offline scoring (GPU, untrained base Laya)
- Model: untrained base Laya (`convaiinnovations/laya/multilingual`, L0), the same checkpoint used as the
  starting point of S1 / R3 training. No v17 fine-tune.
- Method: existing pairwise scoring, **both orders**, then the symmetrised mean win-rate of
  `experiments.laya_v10.prompts.aggregate_pairwise_scores`. Top-1 is the highest score; ties broken by a
  SHA-256 key of `(spec, question_id, option_id)` (recorded). The top-1–top-2 gap is
  `score[top1] − score[top2]`.
- State: existing format — `encode.compact_header(...)` plus **L4** model encoding
  (`encode.encode(..., level=4)` / the L4 budget path), `rename="keep"` except `_ren` which uses the
  neutral names of §B0.1. Every state+question is checked against the 1024-token limit; any overflow is
  reported and is a deviation if a row is dropped or truncated.
- Q1 is scored first over the available options of that spec. If top-1 is o3, o4 or o6, Q2 is scored
  over the I/O candidates. Otherwise Q2 is not asked.
- Report (per spec, including variants and `_ren`): human answer, rule answer, Laya answer (Q1, and Q2
  if asked), top-1–top-2 gap, whether `_ren` changes the Q1 (or Q2) choice. Also: agreement rates with
  the human answers and with the rule selector (over the eight base specs; dwell variants and `_ren`
  reported separately).
- Outputs: `results/laya_v17/B/b1/`.

## B2. Online GP (budget 100)
Arms:
- **GP-rho:** official ρ as the GP target (the existing v15/v2 GP loop).
- **GP-J:** human J of `01c80fe51acd` (AT51 / AT54 only).
- **GP-LJ:** J assembled by §B0.3 from Laya's B1 choice on that spec (base spec, not `_ren`, not a dwell
  variant). If that choice equals the human J of §B0.4 (for AT51/AT54: Q1 = o3 and Q2 = speed), then
  GP-LJ **is the same run as GP-J** and is labelled as such; it is not launched twice.
- **GP-RJ:** for each (spec, seed) a J is drawn uniformly from the **available Q1 options of that spec's
  menu** (and, if the draw is o3/o4/o6, a Q2 signal is drawn uniformly from the I/O list). The full drawn
  list is committed under `results/laya_v17/B/b2/rj_draws.json` **before** any GP-RJ campaign. Stream:
  `SeedSequence([18100, spec_index, seed])` (AT51=0, AT54=1, AT6b=2, AT6c=3).

Specs and seeds:
- AT51 seeds 11–50 (primary, 4절 사양). AT54 seeds 11–30 (auxiliary, 4절 사양).
- AT6b / AT6c: if Laya's B1 Q1 on that spec is o1, then GP-LJ = GP-rho and **neither extra arm is run**
  on AT6b/AT6c. If Q1 is not o1, run GP-rho and GP-LJ on AT6b and AT6c seeds 21–30 only, as a "no harm"
  check (descriptive).

MATLAB launch order is after part A U / U-D, under the shared engine and RAM rules. Logs under
`results/laya_v17/B/b2/`.

## B3. Verdict (AT51, Holm over 2)
- **Primary 1:** GP-J vs GP-rho on AT51 seeds 11–50 (40 pairs). This confirms the effect of human J.
- **Primary 2:** GP-LJ vs GP-RJ on AT51 seeds 11–50 (40 pairs). This tests Laya's choice against a random
  menu J. If GP-LJ is the same run as GP-J, those 40 GP-J TTFFs are the GP-LJ side of the test.
- The test, tie rule (including both-101) and Holm adjustment are those of part A §A3.
- **Auxiliary:** per-arm successes, mean TTFF (101 if censored), per-campaign shortest dwell `d_min`,
  and the same summaries on AT54 seeds 11–30 (no verdict).
