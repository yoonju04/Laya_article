@echo off
set PYTHONUTF8=1
cd /d C:\Users\omen\sil_bench\surrogate_falsif
"C:\Users\omen\sil_bench\.venv-bench\Scripts\python.exe" -u -m experiments.laya_v16.a_select_sims --part cx --i-am-launching > results\laya_v16\A\select\sel_cx.log 2>&1
"C:\Users\omen\sil_bench\.venv-bench\Scripts\python.exe" -u -m experiments.laya_v16.a_select_sims --part sobol --shard 0 --nshards 3 --i-am-launching > results\laya_v16\A\select\sel_s0.log 2>&1
