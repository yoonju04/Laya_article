@echo off
cd /d C:\Users\omen\sil_bench\surrogate_falsif
set PYTHONUTF8=1
C:\Users\omen\sil_bench\.venv-bench\Scripts\python.exe -u -m experiments.laya_v19.pc_a3_watcher --i-am-launching >> results\laya_v19\A3\watcher.out 2>&1
