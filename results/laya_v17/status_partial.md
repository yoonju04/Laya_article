# Laya v17 — partial status (2026-11-29 14:13 CST, America/Chicago)

**Not the official Part A verdict.** Primaries (R3-D vs U-D, R3-D vs U, Holm m=2) wait until R3-D 21–40 and auxiliary R3 21–30 finish. Mid-run in-progress jsonl were not committed. This snapshot is finished campaigns only.

## What’s done (counts)

### A — U and U-D complete (seeds 21–40). Official A analysis is still pending R3.

| arm | spec | n | successes | mean TTFF | fresh-start sims | exhausted-parent events | entropy (pooled, bits) | same-as-prev edit |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| U | AT6b | 20 | 15 | 57.55 | 0 | 0 | 3.987 | 0.055 |
| U | AT6c | 20 | 13 | 58.75 | 0 | 0 | 3.976 | 0.074 |
| U | ALL | 40 | 28 | 58.15 | 0 | 0 | 3.990 | 0.064 |
| U-D | AT6b | 20 | 12 | 77.35 | 98 | 98 | 3.993 | 0.056 |
| U-D | AT6c | 20 | 15 | 66.30 | 103 | 103 | 3.984 | 0.075 |
| U-D | ALL | 40 | 27 | 71.83 | 201 | 201 | 3.993 | 0.064 |

Auxiliary sign test U-D vs U (W = U-D faster; both-101 / exact ties excluded; descriptive only, not a primary): W=9, L=24, T=7, n_tested=33, p=0.0135. U-D is slower than U on these seeds.

### A — R3-D / R3 (incomplete)

| arm | spec | done | successes | mean TTFF | notes |
|---|---|---:|---:|---:|---|
| R3-D | AT6b | 4/20 (seeds 21–24) | 1/4 | 85.50 | s22 falsified TTFF=39, ρ=−2.89; s21/23/24 budget (best ρ 5.64, 19.45, 0.87); s24 had 1 exhausted parent and 1 fresh start |
| R3-D | AT6c | 0/20 | — | — | queued after AT6b R3-D 21–40 |
| R3 | AT6b | 0/10 | — | — | queued after both R3-D blocks |
| R3 | AT6c | 0/10 | — | — | last in the chain |

A4 already committed: batched scores are **not** bit-identical; campaigns use `--chunk 1`. First R3-D campaign record has `a4_bit_identical=false`.

### B2 — AT51 / AT54 are **4절 사양**. AT6 GP-LJ was not run (Laya chose o1). Incomplete except two AT51 arms.

| arm | spec | done | successes | mean TTFF | falsified seeds (ttff, shortest dwell) |
|---|---|---:|---:|---:|---|
| GP-rho | AT51 | **40/40** | 0/40 | 101.00 | none |
| GP-J | AT51 | **40/40** | 8/40 | 95.80 | 11 (80, 2.40s), 27 (75, 2.49s), 28 (68, 2.48s), 30 (87, 2.28s), 35 (71, 2.28s), 40 (75, 2.44s), 45 (78, 2.28s), 48 (66, 2.40s) |
| GP-LJ | AT51 | 35/40 at pack | 1/35 | 100.34 | 27 (78, 2.04s) |
| GP-RJ | AT51 | 34/40 at pack | 1/34 | 100.24 | 27 (75, 2.49s) |
| GP-rho | AT54 | 4/20 at pack | 0/4 | 101.00 | none |
| GP-J / GP-LJ / GP-RJ | AT54 | 0/20 | — | — | queued |

B3 Holm tests are **not** run until GP-LJ and GP-RJ finish AT51 11–50.

## What’s running (left alive; not waited on)

At 14:13 CST: MATLAB=4, free RAM≈1451 MB (below the 4 GB floor — no new engines). AC STANDBYIDLE=0.

- GPU R3 score server, port 50613, `--chunk 1`, tag r3s5, pids 34940/68788
- `a_r3_chain` pids 47012/60388 + MATLAB 50224; current campaign AT6b R3-D s25 (eval 58 at 14:13:35, no .done, no index gap)
- `b2_supervise` pids 27608/7116, max-engines=3
  - AT51 GP-LJ 41–50 (s46 in progress)
  - AT51 GP-RJ 41–50 (s45 in progress)
  - AT54 GP-rho 11–20 (s15 in progress)
- Durable watchdog pid 67420 (Task Scheduler `sil_bench_laya_v17_watchdog`, every 5 min, mutex so only one runs). Heartbeat: `results/laya_v17/watchdog/heartbeat.json`. It saw the live workers and started nothing extra. 0 incidents.

## ETA (rough)

- **R3-D then R3**: 56 campaigns remain after the 4 finished AT6b R3-D seeds. Unbatched scoring is ~15–17 s/step; a budget campaign is ~20–27 min, an early CX ~8–9 min. If many go to budget, **~18–20 hours**, around 08:00–10:00 CST on 2026-11-30.
- **B2**: 88 campaigns remained at 14:13. Three engines, typically ~2 min per 100-sim campaign ⇒ **~1–1.5 hours**, around 15:30–16:00 CST today, if the RAM floor keeps 3 B2 lanes + the R3 engine.
- **C1 / D**: not started.
- Official Part A verdict: after R3-D/R3 finish, on resume.

## C0 (presence check only; nothing installed)

Missing on the PC: Gurobi, CORA, Breach, YALMIP, AutoKoopman, Symbolic Math Toolbox, Optimization Toolbox, and any local FReaK clone. Present: MATLAB R2026b with Simulink/Stateflow/etc. C1 waits on 윤주 님; C2 was not applied.

## Commit hashes before this snapshot commit

- `2ede94d6` protocols
- `d9067d79` B0 menus / runners
- `fff0d0ad` B1 no-scipy; tasklist bytes
- `64da0e99` B1 results
- `cd603cc8` skip-first supervisor; 5-engine RAM-floor dip
- `401fcaed` A4 fixture, R3/B2 runners, GP-RJ draws, C0
- `278db683` A4 not bit-identical; unbatched `--chunk 1`
- `c7de3e08` a_r3_chain; 12:39 RAM-floor miss at R3-D launch

