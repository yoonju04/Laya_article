@echo off
rem Step-2 launcher wrapper (deviation [1], research/laya_category_init_deviations.md). Same as cat_launch.cmd except the
rem launcher process runs with PYTHONUTF8=0 so subprocess text decoding of Korean tasklist output uses the locale codepage.
rem Workers still get PYTHONUTF8=1 from pc_cat_launch.start(); no frozen file is changed.
cd /d C:\Users\omen\sil_bench\surrogate_falsif
set PYTHONUTF8=0
C:\Users\omen\sil_bench\.venv-bench\Scripts\python.exe -u -m experiments.laya_cat.pc_cat_launch --i-am-launching --lanes 4 >> results\laya_cat\launch.out 2>&1
