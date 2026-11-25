# One MATLAB lane of the v7 runs (PowerShell 5). Never stops any process.
#   powershell -ExecutionPolicy Bypass -File pc_lane.ps1 -Steps "camp|AT6b|1:MIXF1,2:MIXF1;exp2|AT6c|1-10" -Out <dir>
# Steps run sequentially; camp = experiments.laya_v7.run_campaigns, exp2 = experiments.laya_v7.exp2_candidates.
param([string]$Steps, [string]$Out)
$py = "C:\Users\omen\sil_bench\.venv-bench\Scripts\python.exe"
$root = "C:\Users\omen\sil_bench\surrogate_falsif"
$s1 = Join-Path $root "results\laya_v6\direct_edit\tables\s1_arch_table.jsonl"
$init = Join-Path $root "results\laya_v7\exp2_init_rows.json"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
New-Item -ItemType Directory -Force -Path $Out | Out-Null
$log = Join-Path $Out "lane.log"
foreach ($st in $Steps.Split(";")) {
  $p = $st.Split("|")
  [System.IO.File]::AppendAllText($log, (Get-Date -Format "s") + " START $st`r`n")
  if ($p[0] -eq "camp") {
    & $py -u -m experiments.laya_v7.run_campaigns --spec $p[1] --tasks $p[2] --s1-table $s1 --out $Out --i-am-launching *>> (Join-Path $Out "lane.out")
  } elseif ($p[0] -eq "exp2") {
    & $py -u -m experiments.laya_v7.exp2_candidates --spec $p[1] --seeds $p[2] --init-rows $init --s1-table $s1 --out $Out --i-am-launching *>> (Join-Path $Out "lane.out")
  }
  [System.IO.File]::AppendAllText($log, (Get-Date -Format "s") + " EXIT $LASTEXITCODE`r`n")
}
[System.IO.File]::AppendAllText($log, (Get-Date -Format "s") + " LANEDONE`r`n")
