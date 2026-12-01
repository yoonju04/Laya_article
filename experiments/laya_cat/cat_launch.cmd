@echo off
rem Step 2 of the category-based first-input experiment (exploratory, t605u). Start only after R2_DONE and A3_DONE.
cd /d C:\Users\omen\sil_bench\surrogate_falsif
set PYTHONUTF8=1
C:\Users\omen\sil_bench\.venv-bench\Scripts\python.exe -u -m experiments.laya_cat.pc_cat_launch --i-am-launching --lanes 4 >> results\laya_cat\launch.out 2>&1
