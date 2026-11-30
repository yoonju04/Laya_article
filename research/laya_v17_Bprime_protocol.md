# Laya v17 part B' — Q2 re-score with the discrete signal X removed from the candidate list

New preregistration, **offline only**. Committed before any B' Laya scoring. Never edited after this commit; every departure goes to `research/laya_v17_deviations.md` (append-only, shared with A–D) with a CST time stamp and the reason.

This is a correction of a design error in v17 B0: the Q2 candidate list included the discrete signal X itself (for AT51/AT54, `gear` / `_ren` `sig05`). That is recorded in the deviations log. **The committed v17 B protocol is not edited, and the v17 B verdicts (B1, B2, B3) stand unchanged.**

Results only under `results/laya_v17/Bprime/`. Earlier versions' documents and results are not modified.

## 0. Scope
- Offline Q2 scoring only, on the same 24 B1 items: AT1, AT51, AT54, AT6b, AT6c, CC1, CC4, CC5; dwell-only variants AT51 and AT54 × {2.0 s, 3.0 s}; and a `_ren` of each. AT51 and AT54 (and their variants) are labelled **"4절 사양"**.
- Q1 is **not** rescored. Each item keeps its committed v17 B1 Laya Q1 (`results/laya_v17/B/b1/b1_scores.json`).
- Q2 is asked if and only if that frozen B1 Q1 is o3, o4 or o6 (the same gate as B1). If B1 Q1 is o1, o2 or o5, Q2 is not asked and is reported as not applicable.
- The Q2 question wording is unchanged from B0. The only change is the candidate list: every model input and output port **except the discrete signal X** that appears in the Q2 prompt. For AT51/AT54, X is `gear` (and `sig05` on `_ren`). The frozen B' menu is `results/laya_v17/Bprime/menu.json`, derived from the committed B0 menu by deleting that one criterion. Human and rule answers are unchanged (still speed / `sig03` on `_ren`).
- Model, pairwise method, both orders, symmetrised mean win-rate, tie-break, 1024-token check, state format (condition + L4 encoding, `rename="keep"` except `_ren`): the same as v17 B1 / B protocol §B1. States are the committed B0 states (`results/laya_v17/B/b0/states.json`); they are not regenerated.
- No online GP, no new MATLAB campaigns, and no change to part A, in this protocol.

## 1. Report
For every item where Q2 is asked: human Q2, rule Q2, Laya Q2, and the top-1–top-2 score gap. Also the agreement rate with the human Q2 (among items where Q2 is asked). Items where Q2 is not asked are listed as such. No B3-style sign test.

## 2. Decision rule for any later online step (not run in B')
This rule is committed now so it cannot be chosen after seeing B' scores.

- If Laya's B' Q2 on **AT51 and on AT54** (the two base specs, not dwell variants, not `_ren`) is **speed**, then LJ' is the same as the human J of v17 B (`01c80fe51acd`, o3+speed). **No online GP-LJ' (or GP-RJ) run is performed.**
- If Laya's B' Q2 on AT51 or on AT54 is any other remaining candidate, **do not start an online run**. The next step is to ask 윤주 님 whether to run GP-LJ' vs GP-RJ on AT51 seeds 51–90 (budget 100, otherwise the v17 B2 GP settings). That run is not authorised by this protocol.

## 3. GPU priority
Part A R3 / R3-D on the existing score server (port 50613) has priority. B' scoring may run only if it can be slotted without loading a second model in a way that would contend for GPU/VRAM with that server, and without slowing or restarting R3. If that is not safely possible, B' remains committed and unscored until part A has finished.

