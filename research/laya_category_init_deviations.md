# Category-based first-input experiment — deviations log (protocol `research/laya_category_init_protocol.md`, frozen at 1c90f622)

Times PST. The protocol file is never edited; entries here are appended in time order.

[1] 2026-12-01 09:12 PST (before any step-2 simulation). Step-2 code and inputs copied unchanged from the box repo to the PC
(14 files, sha256 verified; `sim_plan.json` 7d85b234…). The first start of `cat_launch.cmd` via Task Scheduler
(`sil_bench_laya_cat_step2`, ~09:10 PST) crashed before starting any lane or MATLAB engine: `pc_cat_launch.n_matlab()` runs
`tasklist ... text=True` under `PYTHONUTF8=1`, and with no MATLAB running Windows prints a Korean (CP949) "no tasks" message,
so the UTF-8 decode failed (`AttributeError: 'NoneType' object has no attribute 'splitlines'`). No item, trace or log row was
written. Operational fix without changing any frozen file: new wrapper `experiments/laya_cat/cat_launch_locale.cmd`, identical
to `cat_launch.cmd` except `PYTHONUTF8=0` for the launcher process only (tasklist is then decoded with the locale codepage).
Workers still run with `PYTHONUTF8=1` (set explicitly in `pc_cat_launch.start`); `offline_score` reads and writes with explicit
UTF-8 and prints ASCII JSON. The scheduled task's action is pointed at the wrapper. Plan, seeds/streams, lanes (4), resource
rules (≤ 5 MATLAB, free RAM ≥ 4 GB + 2.4 GB per new engine), the harness check and blinding are unchanged.

[2] 2026-12-01 09:14 PST. Time correction to [1]: the crashed first start was ~09:07 PST and the wrapper start was 09:08:36 PST
(launch.log; this PC's laya_cat logs are in PST, not CST as the launcher docstring says). Lane 1 started 09:12:37 PST after
waiting for free RAM ≥ 6.4 GB (rule unchanged); further lanes wait under the same rule.
