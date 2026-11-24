# S1: train + evaluate the 6 family models ONE AT A TIME (PowerShell 5). Run from the s1 folder:
#   powershell -ExecutionPolicy Bypass -File run_s1.ps1 [-MicroBatch 4]
# Refuses to start if the GPU is busy. Never stops any process. Skips a family whose checkpoint + predictions exist
# (safe to re-run after an interruption; a family interrupted mid-training is retrained from the base checkpoint).
param([int]$MicroBatch = 4)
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
  $ck = Join-Path $here ("ckpt_" + $f)
  $pred = Join-Path $here ("pred_" + $f + ".jsonl")
  if ((Test-Path (Join-Path $ck "model.safetensors")) -and (Test-Path $pred)) { "skip $f (done)"; continue }
  "start $f " + (Get-Date -Format "HH:mm:ss")
  & $py -u pc_s1_train.py $f $ck $MicroBatch *> ("train_" + $f + ".log")
  if (-not (Test-Path (Join-Path $ck "model.safetensors"))) { "training failed for $f - stopping"; exit 3 }
  & $py ft_eval.py (Join-Path $f "val.jsonl") $ck $pred *> ("eval_" + $f + ".log")
  "done $f " + (Get-Date -Format "HH:mm:ss")
}
"ALLDONE " + (Get-Date -Format "HH:mm:ss")
