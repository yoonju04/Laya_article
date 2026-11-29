@echo off
set PYTHONUTF8=1
cd /d C:\Users\omen\sil_bench\surrogate_falsif
"C:\Users\omen\sil_bench\.venv-bench\Scripts\python.exe" -u -m experiments.laya_v16.a_orchestrator --lanes 3 --cap 15 --i-am-launching > results\laya_v16\A\orch_stdout.log 2> results\laya_v16\A\orch_stderr.log
