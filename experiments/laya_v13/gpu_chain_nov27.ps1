# Chain (2026-11-27, v13 Appendix A): (1) exploratory Stage 3 R3-s5 arm (MATLAB .venv-bench + R3 server .venv-laya-gpu)
# -> (2) AT6b-only seeds 1-5 R3 training (mb2x16) -> (3) AT6c seeds 6-10 scoring -> (4) analysis.
# Resumable: steps with a .DONE marker are skipped; stage 3 campaigns with .done are skipped by the runner; scorer resumes from .ckpt.json.
$root = "C:\Users\omen\sil_bench\surrogate_falsif"
$pyB = "C:\Users\omen\sil_bench\.venv-bench\Scripts\python.exe"
$pyG = "$root\.venv-laya-gpu\Scripts\python.exe"
$env:HF_HUB_OFFLINE = "1"
$env:PYTHONIOENCODING = "utf-8"
Set-Location $root
$logd = "$root\results\gpu_chain_nov27"
New-Item -ItemType Directory -Force -Path $logd | Out-Null
$enc = New-Object System.Text.UTF8Encoding($false)
function Log($m) { [System.IO.File]::AppendAllText("$logd\chain.log", "$(Get-Date -Format o) $m`r`n", $enc) }
function Mark($name, $m) { [System.IO.File]::WriteAllText("$logd\$name", "$m $(Get-Date -Format o)`r`n", $enc) }
function RunP($exe, $argList, $name) {
  $p = Start-Process -FilePath $exe -ArgumentList $argList -WorkingDirectory $root -RedirectStandardOutput "$logd\$name.out" -RedirectStandardError "$logd\$name.err" -WindowStyle Hidden -PassThru
  $null = $p.Handle
  Log "  started $name pid=$($p.Id)"
  $p.WaitForExit()
  return $p.ExitCode
}
function CountLines($f) { if (Test-Path $f) { return ([System.IO.File]::ReadAllLines($f) | Where-Object { $_.Trim() -ne "" }).Count } else { return 0 } }
Log "CHAIN_START pid=$PID"

# ---- step 1: exploratory Stage 3 R3-s5 arm ----
$s = "s1_stage3_r3s5"
if (Test-Path "$logd\$s.DONE") { Log "SKIP $s" } else {
  Log "START $s"
  $ready = "$logd\r3_server.ready"
  if (Test-Path $ready) { Remove-Item $ready }
  $srv = Start-Process -FilePath $pyG -ArgumentList @("-u", "-m", "experiments.laya_v13.r3_score_server", "--ckpt", "results\laya_v13\r3_ckpt_s1_5", "--port", "50613", "--ready", $ready, "--tag", "r3s5") -WorkingDirectory $root -RedirectStandardOutput "$logd\r3_server.out" -RedirectStandardError "$logd\r3_server.err" -WindowStyle Hidden -PassThru
  Log "  r3 server pid=$($srv.Id)"
  $t0 = Get-Date
  while (-not (Test-Path $ready) -and -not $srv.HasExited -and ((Get-Date) - $t0).TotalMinutes -lt 15) { Start-Sleep 5 }
  if (-not (Test-Path $ready)) {
    Mark "$s.FAILED" "server_not_ready"; Log "FAILED $s server not ready"
  } else {
    $rcs = @()
    foreach ($sp in @("AT6b", "AT6c")) {
      $out = "results\laya_v13\stage3_r3s5\$($sp.ToLower())"
      $rc = RunP $pyB @("-u", "-m", "experiments.laya_v13.pc_stage3_r3s5", "--spec", $sp, "--seeds", "11-20", "--port", "50613", "--out", $out, "--i-am-launching") "s1_$sp"
      Log "  s1_$sp rc=$rc campaigns=$(CountLines "$root\$out\campaigns.jsonl")"
      $rcs += $rc
    }
    $nb = (Get-ChildItem "results\laya_v13\stage3_r3s5\at6b\*.done" -ErrorAction SilentlyContinue).Count
    $nc = (Get-ChildItem "results\laya_v13\stage3_r3s5\at6c\*.done" -ErrorAction SilentlyContinue).Count
    if (($rcs | Where-Object { $_ -ne 0 }).Count -eq 0 -and $nb -eq 10 -and $nc -eq 10) { Mark "$s.DONE" "OK"; Log "DONE $s" }
    else { Mark "$s.FAILED" "rc=$($rcs -join ',') done_b=$nb done_c=$nc"; Log "FAILED $s rc=$($rcs -join ',') done_b=$nb done_c=$nc" }
  }
  if (-not $srv.HasExited) { Stop-Process -Id $srv.Id; Log "  r3 server stopped" }
}

# ---- step 2: AT6b-only seeds 1-5 R3 training ----
$s = "s2_train_r3_at6b_s1_5"
$ck = "results\laya_v13\r3_ckpt_at6b_s1_5"
if (Test-Path "$logd\$s.DONE") { Log "SKIP $s" } else {
  Log "START $s"
  $rc1 = RunP $pyG @("-u", "experiments\laya_v13\make_r3_subset.py", "results\laya_v13\r3_train_s1_5.jsonl", "results\laya_v13\r3_train_at6b_s1_5.jsonl", "AT6b") "s2a_subset"
  if ($rc1 -ne 0) { Mark "$s.FAILED" "subset rc=$rc1"; Log "FAILED $s subset rc=$rc1" } else {
    $rc = RunP $pyG @("-u", "experiments\laya_v13\pc_stage2_train.py", "results\laya_v13\r3_train_at6b_s1_5.jsonl", $ck, "--micro-batch", "2") "s2b_train"
    if ($rc -eq 0 -and (Test-Path "$ck\model.safetensors") -and (Test-Path "$ck\r3_train_run.json")) { Mark "$s.DONE" "OK"; Log "DONE $s" }
    else { Mark "$s.FAILED" "rc=$rc"; Log "FAILED $s rc=$rc" }
  }
}

# ---- step 3: AT6c seeds 6-10 scoring with the AT6b checkpoint ----
$s = "s3_score_r3xb2c_at6c_s6_10"
$o = "results\laya_v13\r3xb2c_scores_at6c_s6_10.json"
if (Test-Path "$logd\$s.DONE") { Log "SKIP $s" }
elseif (-not (Test-Path "$logd\s2_train_r3_at6b_s1_5.DONE")) { Mark "$s.FAILED" "no_checkpoint"; Log "FAILED $s (step 2 not done)" }
else {
  Log "START $s"
  $rc = RunP $pyG @("-u", "experiments\laya_v13\pc_stage1_score.py", "results\laya_v13\r2_inputs.json", $o, "--ckpt", $ck, "--seed-min", "6", "--seed-max", "10", "--spec", "AT6c", "--tag", "r3xb2c") $s
  if ($rc -eq 0 -and (Test-Path $o)) { Mark "$s.DONE" "OK"; Log "DONE $s" } else { Mark "$s.FAILED" "rc=$rc"; Log "FAILED $s rc=$rc" }
}

# ---- step 4: analysis (always re-run; uses whatever exists) ----
$rc = RunP $pyB @("-u", "-m", "experiments.laya_v13.analyze_r3s5_appendix") "s4_analysis"
if ($rc -eq 0) { Mark "s4_analysis.DONE" "OK"; Log "DONE s4_analysis" } else { Mark "s4_analysis.FAILED" "rc=$rc"; Log "FAILED s4_analysis rc=$rc" }
Mark "CHAIN_DONE" "ALL_DONE"
Log "CHAIN_DONE"
