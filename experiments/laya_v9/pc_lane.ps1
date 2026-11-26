# One MATLAB lane of the v9 OR-BEST runs (PowerShell 5). Never stops any process.
#   powershell -ExecutionPolicy Bypass -File pc_lane.ps1 -Steps "AT6b|1,2,3;AT6c|4,5" -Out <dir>
param([string]$Steps, [string]$Out)
$py = "C:\Users\omen\sil_bench\.venv-bench\Scripts\python.exe"
$root = "C:\Users\omen\sil_bench\surrogate_falsif"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
New-Item -ItemType Directory -Force -Path $Out | Out-Null
$log = Join-Path $Out "lane.log"
foreach ($st in $Steps.Split(";")) {
  $p = $st.Split("|")
  [System.IO.File]::AppendAllText($log, (Get-Date -Format "s") + " START $st`r`n")
  & $py -u -m experiments.laya_v9.oracle_v9 --spec $p[0] --seeds $p[1] --out $Out --i-am-launching *>> (Join-Path $Out "lane.out")
  [System.IO.File]::AppendAllText($log, (Get-Date -Format "s") + " EXIT $LASTEXITCODE`r`n")
}
[System.IO.File]::AppendAllText($log, (Get-Date -Format "s") + " LANEDONE`r`n")
