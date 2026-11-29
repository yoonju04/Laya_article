@echo off
set PYTHONUTF8=1
cd /d C:\Users\omen\sil_bench\surrogate_falsif
"C:\Users\omen\sil_bench\.venv-bench\Scripts\python.exe" -u -m experiments.laya_v16.a_select_sims --part sobol --shard 2 --nshards 3 --i-am-launching > results\laya_v16\A\select\sel_s2.log 2>&1
