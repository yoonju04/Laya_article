@echo off
cd /d C:\Users\omen\sil_bench\surrogate_falsif
if not exist results\laya_v19\E2 mkdir results\laya_v19\E2
set PYTHONUTF8=1
C:\Users\omen\sil_bench\.venv-bench\Scripts\python.exe -u -m experiments.laya_v19.pc_e2_orchestrator --i-am-launching >> results\laya_v19\E2\launch.out 2>&1
