param([string]$Spec, [string]$Methods = "all", [string]$Seeds = "1", [int]$Budget = 100, [string]$Out = "results\v3_acqopt\raw", [string]$Tag = "acq", [string]$Commit = "exp-acqopt")
$ErrorActionPreference = 'Continue'
(Get-Process -Id $PID).PriorityClass = 'BelowNormal'
Set-Location C:\Users\omen\sil_bench\surrogate_falsif
$env:PYTHONWARNINGS = 'ignore'
$env:PYTHONUTF8 = '1'
$env:OMP_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:SF_SOURCE_COMMIT = $Commit
New-Item -ItemType Directory -Force $Out | Out-Null
$log = Join-Path $Out "lane_$Tag.log"
Add-Content $log ("{0} START {1} {2} seeds {3}" -f (Get-Date -Format s), $Spec, $Methods, $Seeds)
$args2 = @("-W", "ignore", "-m", "experiments.sf.runner_acqopt", "--spec", $Spec, "--methods", $Methods, "--seeds", $Seeds, "--budget", $Budget, "--out", $Out)
& ..\.venv-bench\Scripts\python.exe @args2 *>> $log
Add-Content $log ("{0} END {1} exit {2}" -f (Get-Date -Format s), $Spec, $LASTEXITCODE)
[IO.File]::WriteAllText((Join-Path $Out "lane_$Tag.done"), "ok")
