# One MATLAB lane of the v6 direct-edit campaigns (PowerShell 5). Never stops any process.
#   powershell -ExecutionPolicy Bypass -File pc_lane.ps1 -Spec AT6b -Tasks "1:U,1:L0,1:L1" -Out <dir> [-Spec2 AT6c -Tasks2 ...]
# (Spec2/Tasks2 run after the first block in the same lane, same output dir.)
param([string]$Spec, [string]$Tasks, [string]$Out, [string]$Spec2 = "", [string]$Tasks2 = "")
$py = "C:\Users\omen\sil_bench\.venv-bench\Scripts\python.exe"
$root = "C:\Users\omen\sil_bench\surrogate_falsif"
$tdir = Join-Path $root "results\laya_v6\direct_edit\tables"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
New-Item -ItemType Directory -Force -Path $Out | Out-Null
$sha = [System.IO.File]::ReadAllText((Join-Path $tdir "expect_sha.txt")).Trim()
$tabs = "U=" + (Join-Path $tdir "uniform_table.jsonl") + ",L0=" + (Join-Path $tdir "l0_base_table.jsonl") + ",L1=" + (Join-Path $tdir "s1_arch_table.jsonl")
$log = Join-Path $Out "lane.log"
[System.IO.File]::AppendAllText($log, (Get-Date -Format "s") + " START $Spec $Tasks`r`n")
& $py -u -m experiments.laya_v6.direct_edit --spec $Spec --tasks $Tasks --tables $tabs --expect-sha $sha --out $Out --i-am-launching *>> (Join-Path $Out "lane.out")
[System.IO.File]::AppendAllText($log, (Get-Date -Format "s") + " EXIT $LASTEXITCODE`r`n")
if ($Spec2 -ne "") {
  [System.IO.File]::AppendAllText($log, (Get-Date -Format "s") + " START $Spec2 $Tasks2`r`n")
  & $py -u -m experiments.laya_v6.direct_edit --spec $Spec2 --tasks $Tasks2 --tables $tabs --expect-sha $sha --out $Out --i-am-launching *>> (Join-Path $Out "lane.out")
  [System.IO.File]::AppendAllText($log, (Get-Date -Format "s") + " EXIT $LASTEXITCODE`r`n")
}
[System.IO.File]::AppendAllText($log, (Get-Date -Format "s") + " LANEDONE`r`n")
