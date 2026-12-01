# Laya v21 — pre-freeze decision log

v21 is **not frozen** and no v21 development data (①/② scores, η replay) or v21 campaign exists yet. Entries here are
design decisions taken before any such data, so they are not deviations (deviations apply only after a protocol is
frozen or data have been seen; v19 deviations stay in `research/laya_v19_deviations.md`). Times PST.

## [D1] 2026-12-01 09:00 PST — η rule for P and floor confirmation (user t614u, sent 08:58 PST)
Data state at decision time: ① not run (no family scores), ② not trained, A3 not finished, E4 not run; R7a training.
1. **η for P.** First the B3 rule selects P's version (off / on / ②; unchanged). Then, with that version's scores,
   offline replay on the development states (E2 validation, + A3 when finished) over η ∈ {0.02, 0.05, 0.1, 0.2};
   choose by the highest expected improvement rate under sampling (Σ_i π(i)·1[ρ1_i < ρ_parent], pooled); if the four
   values are all within < 1 percentage point (max − min < 0.01), fix η = 0.1. Replay results are marked
   development-only. Implementation details fixed now (before data): trajectories per (spec, seed) [A3: per
   (source, spec, seed)] in evaluation order, w reset to 1 per trajectory, i ~ π via one uniform per step from
   `SeedSequence([21240, traj_idx, rep])` (common random numbers across η), 200 replicates, invalid child → no update,
   η = 0 reported as P-fixed reference (not selectable); off-policy (logged parents). Plan §B6;
   `experiments/laya_v21/dev_eval.py::eta_replay`; output `results/laya_v21/dev/eta_replay.json` (`dev_only: true`).
2. **Floor.** `A_f ← 0.9·A_f + 0.1/K` confirmed as proposed in B2 (2026-11-30). It is separate from the 5% random
   exploration floor on π (`π = 0.95·softmax + 0.05/K`); **both are kept**. Code unchanged (`families.FLOOR_REL = 0.1`,
   `families.EPS = 0.05`).
