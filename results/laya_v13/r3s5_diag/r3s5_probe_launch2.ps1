# R3-s5 diagnosis part b gated launcher v2 (ASCII). Polls every 5 min for up to 6 h. Starts ONE resumable probe process only when
# #MATLAB < 2 and (free RAM MB - 2560) >= 8192. While running, watches s2b_train_restart.out: if the training slows past
# 0.36 s/step on 2 consecutive 2-min samples, stops ONLY the probe python (its own MATLAB child) and returns to gating.
# Never touches any other process.
$repo = 'C:\Users\omen\sil_bench\surrogate_falsif'
$dir = Join-Path $repo 'results\laya_v13\r3s5_diag'
$log = Join-Path $dir 'launcher.log'
$tr = Join-Path $repo 'results\gpu_chain_nov27\s2b_train_restart.out'
function Log($m) { [System.IO.File]::AppendAllText($log, ((Get-Date).ToString('yyyy-MM-dd HH:mm:ss') + ' ' + $m + "`r`n"), (New-Object System.Text.UTF8Encoding($false))) }
function TrainSample() {
    if (-not (Test-Path $tr)) { return $null }
    $l = Get-Content $tr -Tail 1
    if ($l -match 'step (\d+)') { return @{ step = [int]$Matches[1]; t = (Get-Item $tr).LastWriteTime } }
    return $null
}
Log 'launcher v2 started'
$deadline = (Get-Date).AddHours(6)
$py = 'C:\Users\omen\sil_bench\.venv-bench\Scripts\python.exe'
while ((Get-Date) -lt $deadline) {
    $m = @(Get-Process -Name MATLAB -ErrorAction SilentlyContinue).Count
    $free = [int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1024)
    if ($m -lt 2 -and ($free - 2560) -ge 8192) {
        Log "gate open matlab=$m free_mb=$free : starting probe"
        Set-Location $repo
        $p = Start-Process -FilePath $py -ArgumentList '-m','experiments.laya_v13.r3s5_probe_sim','--inputs','results\laya_v13\r3s5_diag\part_b_inputs.json','--out','results\laya_v13\r3s5_diag\part_b_sims.jsonl','--i-am-launching' -WorkingDirectory $repo -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $dir 'probe.out') -RedirectStandardError (Join-Path $dir 'probe.err')
        Log ('probe pid ' + $p.Id)
        $prev = TrainSample; $slow = 0
        while (-not $p.HasExited) {
            Start-Sleep -Seconds 120
            if ($p.HasExited) { break }
            $cur = TrainSample
            if ($prev -and $cur -and $cur.step -gt $prev.step) {
                $rate = ($cur.t - $prev.t).TotalSeconds / ($cur.step - $prev.step)
                Log ("train rate {0:N3} s/step (step {1})" -f $rate, $cur.step)
                if ($rate -gt 0.36) { $slow++ } else { $slow = 0 }
                if ($slow -ge 2) {
                    Log 'training slowed >0.36 s/step twice: stopping probe python (own process only)'
                    Get-CimInstance Win32_Process -Filter "ParentProcessId=$($p.Id) AND Name='MATLAB.exe'" | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
                    Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
                    break
                }
            }
            if ($cur) { $prev = $cur }
        }
        $p.WaitForExit(20000) | Out-Null
        Log ('probe stopped/exited code ' + $p.ExitCode)
        $n = 0
        if (Test-Path (Join-Path $dir 'part_b_sims.jsonl')) { $n = @(Get-Content (Join-Path $dir 'part_b_sims.jsonl')).Count }
        Log "sims so far $n / 1166"
        if ($n -ge 1166) { Log 'DONE'; exit 0 }
        Start-Sleep -Seconds 600
        continue
    }
    Log "wait matlab=$m free_mb=$free (need free >= 10752)"
    Start-Sleep -Seconds 300
}
Log 'gave up after 6 h'