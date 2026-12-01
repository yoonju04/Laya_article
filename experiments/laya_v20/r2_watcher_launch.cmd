@echo off
cd /d C:\Users\omen\sil_bench\surrogate_falsif
set PYTHONUTF8=1
C:\Users\omen\sil_bench\.venv-bench\Scripts\python.exe -u -m experiments.laya_v20.pc_r2_watcher --i-am-launching >> results\laya_v20\R2\watcher.out 2>&1
