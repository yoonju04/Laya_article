# One MATLAB lane of the v8 runs (PowerShell 5). Never stops any process.
#   powershell -ExecutionPolicy Bypass -File pc_lane.ps1 -Steps "camp|AT6b|1:RELU,1:RELS1;..." -Out <dir>
param([string]$Steps, [string]$Out)
$py = "C:\Users\omen\sil_bench\.venv-bench\Scripts\python.exe"
$root = "C:\Users\omen\sil_bench\surrogate_falsif"
$s1 = Join-Path $root "results\laya_v6\direct_edit\tables\s1_arch_table.jsonl"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
New-Item -ItemType Directory -Force -Path $Out | Out-Null
$log = Join-Path $Out "lane.log"
foreach ($st in $Steps.Split(";")) {
  $p = $st.Split("|")
  [System.IO.File]::AppendAllText($log, (Get-Date -Format "s") + " START $st`r`n")
  if ($p[0] -eq "camp") {
    & $py -u -m experiments.laya_v8.run_campaigns --spec $p[1] --tasks $p[2] --s1-table $s1 --out $Out --i-am-launching *>> (Join-Path $Out "lane.out")
  }
  [System.IO.File]::AppendAllText($log, (Get-Date -Format "s") + " EXIT $LASTEXITCODE`r`n")
}
[System.IO.File]::AppendAllText($log, (Get-Date -Format "s") + " LANEDONE`r`n")
