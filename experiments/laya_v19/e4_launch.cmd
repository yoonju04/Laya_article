@echo off
rem v19 E4 scoring launcher. DO NOT RUN until the user says so (Defender full + offline scans first).
rem Needs results\laya_v19\E4\E4_GO (create by hand after the user's go). One GPU job at a time.
cd /d C:\Users\omen\sil_bench\surrogate_falsif
set PYTHONUTF8=1
set HF_HUB_OFFLINE=1
.venv-laya-gpu\Scripts\python.exe -u -m experiments.laya_v19.pc_e4_score --i-am-launching >> results\laya_v19\E4\e4.out 2>&1
