@echo off
cd /d C:\Users\omen\sil_bench\surrogate_falsif
if not exist results\laya_v17\watchdog mkdir results\laya_v17\watchdog
C:\Users\omen\sil_bench\.venv-bench\Scripts\python.exe -u -m experiments.laya_v17.watchdog --i-am-launching >> results\laya_v17\watchdog\launch.out 2>&1
