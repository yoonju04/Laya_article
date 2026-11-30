# v19 E2 label verification (2026-11-30 15:40 PST)

Source: PC `results\laya_v19\E2\states\*.json` (499 files, zipped as `raw_states.zip`), plan `plan.json`
(sha256 be282483…, unchanged). E2_DONE 15:21:30 PST; orchestrator `ORCH DONE states=499 sims=32439`; lanes 1–5 rc=0.

- States: 499/499 present, ids and plan order match: 179 oracle train, 200 direct (127 R3-s5, 73 R3-D), 120 oracle val.
- Direct parents: 200/200 re-simulated, logged ρ reproduced (rel. ≤ 1e-6), atom 1/2 minimum margins equal the logged
  p0/p1. Oracle reuse check: 30/30 re-simulated children equal the v9 records.
- Candidates: 7,454, all valid (0 invalid children); grandchildren 29,816/29,816 valid; 0 unavailable.
- Simulations: 32,439 reported vs 32,560 planned. The 121 difference = 119 grandchildren + 2 children whose input was
  identical to an input already simulated earlier in the same lane, so the cached result was reused (protocol E2.2:
  "Identical inputs within a lane are simulated once"). Intended; no state or candidate is missing.
- `traj/*.npy`: 200 files = the 200 direct-state parents only (oracle parents use `results/laya_v14/parent_traj.npz`).
  By design; not committed (32 MB); their atom summaries are inside the state results.
- Dead ends: 75/75 log-defined dead-end states included. True dead ends (no child with ρ1 < ρ(parent)): train 69,
  val 6.
- Pairs (|Δ| < 1e-3 dropped): train R7a 38,722 / R7b 38,688 of 38,770 (dropped 48 / 82); val R7a 13,902 / R7b 13,898.
  ρ1 vs V2 preference differs on 23.1 % of train pairs (8,908 / 38,648 kept by both) and 24.5 % of val pairs.
- Inputs: E1 texts rebuilt with the real closest-times; re-audit at level 5C: 0 truncated of 120,272 sequences,
  max 928 / mean 833.6 tokens, 0 option collapse, 0 cap-48 (`E1/e1_token_audit_final.json`).
- Leakage: prompts contain only the parent line, the SEARCH STATE block (documented v19 exception) and option texts;
  no child/grandchild value is written. Observed: 50 R3-s5 children have ρ1 exactly equal to the parent's ρ (which is
  the best-so-far shown in the prompt) — edits that do not move the critical point leave ρ unchanged; this is a
  property of the SUT, not a value copied into the input. Such pairs with |Δ| < 1e-3 are dropped by the rule.
