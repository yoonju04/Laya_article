@echo off
cd /d C:\Users\omen\sil_bench\surrogate_falsif
if not exist results\laya_v18\L mkdir results\laya_v18\L
set PYTHONUTF8=1
C:\Users\omen\sil_bench\.venv-bench\Scripts\python.exe -u -m experiments.laya_v18.l_orchestrator --i-am-launching >> results\laya_v18\L\launch.out 2>&1
