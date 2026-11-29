# Laya v17 deviations log (shared by parts A–D; append only, timestamped)

[A] = procedure / infra. [B] = anything touching selection, data, analysis or a frozen constant.
Protocols `research/laya_v17_A_protocol.md`, `laya_v17_B_protocol.md`, `laya_v17_C_protocol.md`
(and D, if committed later) are never edited after their commits; departures go here.

This file is created together with the A/B/C protocol commit, with no departures yet.

[A] 2026-11-29 12:07 CST. The first B1 launch in `.venv-laya-gpu` failed before any scores were written: `experiments.laya_v10.prompts` imports `arch_questions` / SciPy, which that venv does not have. Pairwise aggregation was inlined in `b1_score.py` (same formula as v10). B1 was then rerun successfully. No protocol change; no scores from the failed launch were kept.

[A] 2026-11-29 12:07–12:10 CST. `a_supervise` `matlab_count` first used `tasklist` with `text=True` (UTF-8), which raises on Korean Windows OEM output, then counted `MATLAB.exe` and `matlab.exe` as two lists of the same three processes (reported 6, cap 5). Only the supervisor PIDs started by this run (33992, then 12492) were stopped; MATLAB engines and `a_run` workers were left running. A unique-PID count and file-based in-progress / already-done lane skip were added. The RAM floor already prevented a fourth engine (free RAM 3537–5203 MB). Three U lanes continued without a rerun.

[A] 2026-11-29 (disclosure, not a procedure change). AT6b/AT6c seeds 21–24 were used in v2_b3 LLM-F; the v17 seed list is used as written (already frozen in the part A protocol).

[A] 2026-11-29 12:12 CST. After AT6b U 31-40 finished, a supervisor revision still checked the RAM cap *before* skipping finished/in-progress lanes and then started the next *new* lanes (AT6c U 31-40, AT6b U-D 21-30, AT6c U-D 21-30) eight seconds apart. MATLAB reached 5 (the cap) and free RAM dipped to 3159 MB, below the 4 GB floor. No MATLAB or a_run process was killed. The supervisor was replaced with a revision that drains skip-done / skip-running first and will not start a sixth engine. Subsequent starts wait until both matlab < 5 and free-2.5 GB ≥ 4 GB.

[A] 2026-11-29 12:38 CST. A4 bit-identical check failed (5/6 frozen r2_inputs fixtures): `r3_score_server.score_request` with chunk=64 is not bit-identical to chunk=1. Max |Δscore| = 5.17e-4; all six fixtures had the same order_local and the same top-1. Per the protocol, R3 and R3-D use the existing server unbatched (`--chunk 1`). The batched scorer is not used.

[A] 2026-11-29 12:39 CST. The R3-D MATLAB lane was started while three B2 engines were already running and free RAM was 5419 MB (5419-2500 < 4096). The 4 GB floor was missed because the launch did not re-check can_start_new immediately before starting the engine (it used a RAM reading taken after the GPU server load). The R3-D / B2 processes were left running; no MATLAB was killed. Subsequent R3 or B2 starts will re-check free RAM immediately before launch.

[A] 2026-11-29 14:10–14:13 CST. After two agent-session interrupts, a live inspect found no half-written *completed* campaign (every .done had a contiguous eval_idx sequence and a matching campaigns.jsonl row). In-progress files at inspect (AT6b R3-D s25; B2 AT51 GP-LJ s43 / GP-RJ s43 / AT54 GP-rho s13, later advanced) also had no index gaps. Nothing was redone. The long jobs were still running, but their original parents (PIDs 42140, 65392) were already gone and every worker / MATLAB engine reported in_any_job=True, so they may be in a killable job even though they survived the earlier session cuts. A durable watchdog (`experiments.laya_v17.watchdog`, Task Scheduler `sil_bench_laya_v17_watchdog`, every 5 min, execution time limit disabled, IgnoreNew, 365-day repetition, battery-stop disabled) was registered and started. It does not kill MATLAB or duplicate a live worker. If a worker later dies mid-campaign, the leftover jsonl (no .done) is quarantined under results/laya_v17/watchdog/quarantine/ and that campaign is redone; that event will be logged as a further [A] incident. C1/D were not started; no FReaK dependency was installed.

[A] 2026-11-29 13:15–14:13 CST (resource note, not a new launch-rule miss). After legally passing the pre-start RAM check, four MATLAB engines (R3 chain + three B2 lanes) often left only ~1.3–2.3 GB free. The fixed supervisors correctly refused additional starts (max-engines=3 and/or free-2.5 GB < 4 GB). No MATLAB was killed.
