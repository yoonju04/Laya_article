# L0 table inference (PowerShell 5): base Laya 0.4.17 multilingual checkpoint (no fine-tune) on the SAME 938 ARCH
# question rows used for the v5 S1 table. Run from results\laya_v6\l0_infer (copies of s1_arch\F*.jsonl + ft_eval.py).
# Refuses to start if the GPU is busy or any python process runs. Never stops any process.
$ErrorActionPreference = "Continue"
$py = "C:\Users\omen\sil_bench\surrogate_falsif\.venv-laya-gpu\Scripts\python.exe"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $here
$env:PYTHONIOENCODING = "utf-8"; $env:HF_HUB_OFFLINE = "1"
$q = & nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader,nounits
$parts = $q.Split(","); $mem = [int]$parts[0].Trim(); $util = [int]$parts[1].Trim()
$busy = @(Get-Process python -ErrorAction SilentlyContinue).Count
"GPU memory used $mem MiB, util $util %, python processes $busy"
if ($mem -gt 3500 -or $util -gt 20 -or $busy -gt 0) { "GPU or python busy - not starting"; exit 2 }
$fams = @("F1_Q1", "F2_Q2", "F3_Q345", "F4_Q6", "F5_Q7", "F6_state")
foreach ($f in $fams) {
  $pred = Join-Path $here ("pred_base_" + $f + ".jsonl")
  if (Test-Path $pred) { "skip $f (done)"; continue }
  "start $f " + (Get-Date -Format "HH:mm:ss")
  & $py ft_eval.py (Join-Path $here ($f + ".jsonl")) base $pred *> ("eval_base_" + $f + ".log")
  "done $f " + (Get-Date -Format "HH:mm:ss")
}
"ALLDONE " + (Get-Date -Format "HH:mm:ss")
