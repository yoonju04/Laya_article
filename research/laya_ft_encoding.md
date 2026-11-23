# Compressed Simulink encoding for Laya fine-tuning (stage 1) — `experiments/laya_ft/encode.py`

Branch `exp-laya-ft-enc` (base `exp-laya-ft`), local only. No Laya prediction was ever run (tokenizer + `state_room` accounting only),
no LLM call, nothing tuned on AT6b/AT6c accuracy. Day-0 note `/workspace/laya-ft-shared/day0.md` had not appeared when this was written; the
1024-token behaviour below comes from reading `laya/agent.py` / `laya/common.py` (0.4.17) and measuring.

## 1. The real budget (important, measured)
Laya builds one sequence **per question**: `[CLS] choice question: <instructions> [SEP] [MASK] opt0 [MASK] opt1 … [SEP] <state>`; the head is capped at
`head_max_len=256`, `max_len=1024`. State room = `1024 − len(head) − 1` (`laya.common.state_room`). For the v4 questions:
Q-signal head 89–92, Q-filter 129–132, **Q-window 259 → room 764** (min over the 6 questions; the state = spec header + encoding must be ≤ 764 tokens).

**Finding (not acted on):** the v4 Q-window head has 15 options whose text (`[a, b] s: time window [a, b] s`) exceeds the head cap, so
`build_head` cuts every option to 16 tokens *and cuts the instruction to ~8 tokens*: Laya literally sees
`choice question: Goal: find inputs that violate the requirement (G[0,` + 15 truncated option stubs — the actual question sentence
("During which time window…") is not in the sequence. This is consistent with the near-uniform window answers seen in v4 Phase 0. A short
option key (`0-6.25`) with the full instruction gives room 853 (+89 tokens). Changing the question format is a design change (v5/fine-tuning data), so only reported here.

## 2. Format (all rules mechanical, model-agnostic; same code for synthetic / CC / NN / SC / LMCPS / AT)
1. Parse the `.mdl` brace tree (reuse of `experiments.sf.code_context._parse_tree`, read-only import).
2. **Flatten**: subsystem boundaries, non-root Inport/Outport and Trigger/Enable ports are contracted away (trigger → control edge `t`). Only leaf blocks remain; Stateflow chart = one `S-Function` node + chart section.
3. **Cone pruning** (v4 §4.2 idea): keep only ancestors (incl. constants/loops) of the spec's target outputs (`targets=[…]`, default all root outputs). Blocks outside (Scopes, unused outputs) are dropped and counted.
4. **Render** (ids are single tokens: 52 letters, then 475 verified two-letter words, `id_alphabet.json`; >527 nodes ⇒ chunk()):
```
MODEL id Type name (params) < sources by input port, t=trigger
a IN throttle            <- root input
c Lookup2D EngineTorque (rows=10:0..100 inc,cols=11:800..4800 inc,tab=10x11:-82..334 d1:inc d2:mix) < a d
f Gain engine_+_impeller_inertia (K=1/0.02199) < e      <- workspace/mask scalars substituted by value
h S-Function SFunction @ShiftLogic < D j i              <- inputs in port order ('_' = unconnected, 'x/y' = fan-in)
E OUT speed < D
CHART ShiftLogic                                         <- states with actions, transitions 'src>dst [guard] {action}', IO line, D decl
```
   Edges are *only* the `<` lists (token cost ≈ 1 per edge; the first draft with `n12>n16.1` edge lists was 312 tokens vs ≈ 45).
   Lookup tables/arrays: ≤6 elements printed in full (gear ratios, TF coefficients); longer ones as `n:min..max inc|dec|mix`, 2-D as `RxC:min..max d1:<mono> d2:<mono>`
   (monotonicity along axis 1/2). Mask / workspace variables are resolved (`vehicledata(1)`, `converter_data(:,2)`, simple arithmetic of them).
   Chart text: `%` comments (incl. Stateflow's default label template) removed, operator spacing normalised; identical chart bodies are printed once (`CHART Car_3 Car_4 …`).
5. **Neutral renaming** (`rename="neutral"`, same idea as `contam.py`: consistent, deterministic by order of first appearance in the encoding): root I/O via the caller's `io_map` (→ `sig01…`), every other block / variable / state / event identifier → a **single-token** neutral word taken from the *end* of the id alphabet (instead of `blkNN`, which costs 3 tokens). Block types, parameter keywords and Stateflow keywords are kept. Units are not stripped; numbers are kept.
6. Optional `compact_header()` (same facts as `hint_lib.spec_text`, ≈ 100 vs 164 tokens). **Needed for AT** (see below); must then be used in training and test identically.

## 3. Fixed ordered fallback drops (`encode(..., count_tokens, budget)` picks the lowest level that fits)
| level | additional drop |
|---|---|
| L0 | nothing (cone pruning is always applied) |
| L1 | unresolved mask-parameter lines |
| L2 | lookup table value min..max (keep dims, monotonicity); axis ranges kept |
| L3 | Stateflow parameter/local declarations with init values (this also lets identical chart bodies merge, e.g. CC) |
| L4 | non-essential block params (keep Gain/Value/Expr/Inputs/Operator/IC/limits/num/den/relop/threshold/delay/bias/slope); lookup axis breakpoints |
| L5 | internal block names (root IN/OUT names are always kept) |
| fallback | **chunking** (below) |

**Chunking rule (fallback only):** if the L5 text plus header still exceeds the budget, or the graph has >527 nodes, split the L5 text on line boundaries into sections
(`chunk()`; first/legend line repeated in each section, header counted) so that each header+section ≤ budget; ask every section and average probabilities
(v2-style). The same rule must be used at training time. Never needed for the models measured here with the compact header.

## 4. Token measurements (Laya multilingual tokenizer; budget = 764 = min `state_room` over the 6 v4 questions)
`state` = header + encoding. “L0 / L5” = tokens at those levels; “chosen” = lowest level that fits. Dropped list is for the chosen level.

| model | spec | naming | header (tokens) | L0 | L5 | chosen | used/budget | fits | information dropped at chosen level |
|---|---|---|---|---|---|---|---|---|---|
| Autotrans_shift.mdl | AT6b | keep | std (164) | 1008 | 802 | L5 | 802/764 | NO | nodes_outside_cone=4, table_value_ranges=6, chart_data_decls=1, block_names=28, table_axes=6 |
| Autotrans_shift.mdl | AT6b | keep | compact (100) | 944 | 738 | L5 | 738/764 | yes | nodes_outside_cone=4, table_value_ranges=6, chart_data_decls=1, block_names=28, table_axes=6 |
| Autotrans_shift.mdl | AT6b_ren | neutral | std (179) | 962 | 797 | L5 | 797/764 | NO | nodes_outside_cone=4, table_value_ranges=6, chart_data_decls=1, block_names=28, table_axes=6 |
| Autotrans_shift.mdl | AT6b_ren | neutral | compact (112) | 895 | 730 | L4 | 758/764 | yes | nodes_outside_cone=4, table_value_ranges=6, chart_data_decls=1, table_axes=6 |
| Autotrans_shift.mdl | AT6c | keep | std (165) | 1009 | 803 | L5 | 803/764 | NO | nodes_outside_cone=4, table_value_ranges=6, chart_data_decls=1, block_names=28, table_axes=6 |
| Autotrans_shift.mdl | AT6c | keep | compact (101) | 945 | 739 | L5 | 739/764 | yes | nodes_outside_cone=4, table_value_ranges=6, chart_data_decls=1, block_names=28, table_axes=6 |
| Autotrans_shift.mdl | AT1 | keep | std (147) | 985 | 779 | L5 | 779/764 | NO | nodes_outside_cone=5, table_value_ranges=6, chart_data_decls=1, block_names=28, table_axes=6 |
| Autotrans_shift.mdl | AT1 | keep | compact (83) | 921 | 715 | L5 | 715/764 | yes | nodes_outside_cone=5, table_value_ranges=6, chart_data_decls=1, block_names=28, table_axes=6 |
| cars.mdl | CC1 | keep | std (155) | 886 | 435 | L3 | 445/764 | yes | nodes_outside_cone=13, chart_data_decls=10 |
| cars.mdl | CC1 | keep | compact (89) | 820 | 369 | L3 | 379/764 | yes | nodes_outside_cone=13, chart_data_decls=10 |
| cars.mdl | CC1 | neutral | std (155) | 725 | 378 | L0 | 725/764 | yes | nodes_outside_cone=13 |
| cars.mdl | CC1 | neutral | compact (89) | 659 | 312 | L0 | 659/764 | yes | nodes_outside_cone=13 |
| cars.mdl | CC4 | keep | std (165) | 896 | 445 | L3 | 455/764 | yes | nodes_outside_cone=13, chart_data_decls=10 |
| cars.mdl | CC4 | keep | compact (99) | 830 | 379 | L3 | 389/764 | yes | nodes_outside_cone=13, chart_data_decls=10 |
| cars.mdl | CC5 | keep | std (184) | 929 | 478 | L3 | 488/764 | yes | nodes_outside_cone=11, chart_data_decls=10 |
| cars.mdl | CC5 | keep | compact (118) | 863 | 412 | L3 | 422/764 | yes | nodes_outside_cone=11, chart_data_decls=10 |
| toy_integrator.mdl | AT6b | keep | std (164) | 249 | 244 | L0 | 249/764 | yes | nodes_outside_cone=2 |
| toy_integrator.mdl | AT6b | keep | compact (100) | 185 | 180 | L0 | 185/764 | yes | nodes_outside_cone=2 |
| toy_lag_lookup.mdl | AT6b | keep | std (164) | 274 | 255 | L0 | 274/764 | yes | - |
| toy_lag_lookup.mdl | AT6b | keep | compact (100) | 210 | 191 | L0 | 210/764 | yes | - |
| toy_subsystem.mdl | AT6b | neutral | std (164) | 205 | 204 | L0 | 205/764 | yes | - |
| toy_subsystem.mdl | AT6b | neutral | compact (100) | 141 | 140 | L0 | 141/764 | yes | - |

Reading: **AT does not fit with the v2/v4 header (L5 is still 779–803 > 764)**. With the compact header AT fits: normal at L5 (738, slack 26), renamed at L4 (758, slack 6 — thin). For comparison the v2 export was 8,578 chars in 7 sections (~2,500+ tokens).
CC fits (L3 keep; L0 neutral). Toys use <300 tokens.
What AT loses at L5 (normal naming): 4 blocks outside the cone (3 Scopes + the unused `gear` output), lookup table value ranges (6 tables; dims/monotonicity/small arrays kept),
lookup axis breakpoints of 6 tables, internal block names (28), one chart data declaration. Kept: all connectivity incl. feedback and trigger, all gains/limits/initial conditions with resolved numeric values,
the full Stateflow transition table with guards/actions, gear-ratio table, I/O names. Renamed AT keeps the (single-token) names but loses table ranges/axes/non-essential params.
Since L5 drops names only in the normal setting, “normal” vs “renamed” AT differ in *which* information is dropped; if a strict like-for-like ablation is wanted, force `level=5` for both.

## 5. Open points for the parent
* AT with the **standard** header never fits → either adopt `compact_header` for the fine-tuning format, or shorten the question heads (see §1: +89 room), or accept chunking for AT.
* Q-window truncation (§1) affects what the fine-tuned model can learn from the window question; fix the question format before generating training labels.
* Not covered: NN/SC/LMCPS models (not available in this worktree; the code is generic, expect S-Function/MATLAB-Function/Stateflow blocks to be listed by type only).
* Reproduce: `/workspace/.venv-laya/bin/python -m experiments.laya_ft.measure_tokens out.json`; tests: `python3 -m experiments.laya_ft.test_encode`.
