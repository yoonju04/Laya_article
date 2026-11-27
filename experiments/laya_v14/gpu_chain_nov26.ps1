# GPU chain (2026-11-26): v13 R3 s6-10 -> v13 R1/R2 s1-5 -> v14 R2-short/R6 (s6-10 first, then s1-5, merged to *_scores_all.json).
# Resumable: a step is skipped if its DONE marker exists; pc_stage1_score.py also resumes from its own .ckpt.json.
# Same scorer + args as experiments\laya_v14\pc_run_gpu.ps1 (box 805f8b4), split by seed range.
$root = "C:\Users\omen\sil_bench\surrogate_falsif"
$py = "$root\.venv-laya-gpu\Scripts\python.exe"
$env:HF_HUB_OFFLINE = "1"
$env:PYTHONIOENCODING = "utf-8"
Set-Location $root
$logd = "$root\results\gpu_chain_nov26"
New-Item -ItemType Directory -Force -Path $logd | Out-Null
function Log($m) { [System.IO.File]::AppendAllText("$logd\chain.log", "$(Get-Date -Format o) $m`r`n", (New-Object System.Text.UTF8Encoding($false))) }
function Mark($name, $m) { [System.IO.File]::WriteAllText("$logd\$name", "$m $(Get-Date -Format o)`r`n", (New-Object System.Text.UTF8Encoding($false))) }

$steps = @(
  @{n="a_v13_r3_s6_10";      inp="results\laya_v13\r2_inputs.json";        out="results\laya_v13\r3_scores_s6_10.json";       lo=6; hi=10; tag="r3"; ck="results\laya_v13\r3_ckpt_s1_5"},
  @{n="b_v13_r1_s1_5";       inp="results\laya_v13\r1_inputs.json";        out="results\laya_v13\r1_scores_s1_5.json";        lo=1; hi=5;  tag="r1"; ck=$null},
  @{n="c_v13_r2_s1_5";       inp="results\laya_v13\r2_inputs.json";        out="results\laya_v13\r2_scores_s1_5.json";        lo=1; hi=5;  tag="r2"; ck=$null},
  @{n="d1_v14_r2short_s6_10"; inp="results\laya_v14\r2short_inputs_L5.json"; out="results\laya_v14\r2short_scores_s6_10.json"; lo=6; hi=10; tag="r2short"; ck=$null},
  @{n="d2_v14_r6_s6_10";      inp="results\laya_v14\r6_inputs_L5.json";      out="results\laya_v14\r6_scores_s6_10.json";      lo=6; hi=10; tag="r6"; ck=$null},
  @{n="d3_v14_r2short_s1_5";  inp="results\laya_v14\r2short_inputs_L5.json"; out="results\laya_v14\r2short_scores_s1_5.json";  lo=1; hi=5;  tag="r2short"; ck=$null},
  @{n="d4_v14_r6_s1_5";       inp="results\laya_v14\r6_inputs_L5.json";      out="results\laya_v14\r6_scores_s1_5.json";       lo=1; hi=5;  tag="r6"; ck=$null}
)
Log "CHAIN_START pid=$PID"
foreach ($s in $steps) {
  $done = "$logd\$($s.n).DONE"
  if (Test-Path $done) { Log "SKIP $($s.n) (DONE marker)"; continue }
  if (Test-Path $s.out) { Mark "$($s.n).DONE" "OUTPUT_ALREADY_EXISTS"; Log "SKIP $($s.n) (output exists)"; continue }
  $args2 = @("-u", "experiments\laya_v13\pc_stage1_score.py", $s.inp, $s.out, "--seed-min", "$($s.lo)", "--seed-max", "$($s.hi)", "--tag", $s.tag)
  if ($s.ck) { $args2 += @("--ckpt", $s.ck) }
  Log "START $($s.n)"
  & $py @args2 1> "$logd\$($s.n).out" 2> "$logd\$($s.n).err"
  $rc = $LASTEXITCODE
  if ($rc -eq 0 -and (Test-Path $s.out)) { Mark "$($s.n).DONE" "OK"; Log "DONE $($s.n)" }
  else { Mark "$($s.n).FAILED" "rc=$rc"; Log "FAILED $($s.n) rc=$rc" }
}
foreach ($t in @("r2short", "r6")) {
  $all = "results\laya_v14\$($t)_scores_all.json"
  $p1 = "results\laya_v14\$($t)_scores_s6_10.json"; $p2 = "results\laya_v14\$($t)_scores_s1_5.json"
  if ((-not (Test-Path $all)) -and (Test-Path $p1) -and (Test-Path $p2)) {
    & $py experiments\laya_v14\merge_scores.py $all $p1 $p2 1>> "$logd\merge.out" 2>> "$logd\merge.err"
    Log "MERGE $t rc=$LASTEXITCODE"
  }
}
Mark "CHAIN_DONE" "ALL_DONE"
Log "CHAIN_DONE"
