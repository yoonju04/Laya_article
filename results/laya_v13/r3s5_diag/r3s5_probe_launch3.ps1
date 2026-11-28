# R3-s5 diagnosis part b gated launcher v3 (ASCII). (2) training finished 2026-11-28 08:52 CST, so the MATLAB cap is 5 total and
# the training-slowdown monitor is dropped. Polls every 5 min for up to 24 h. Starts ONE resumable probe process only when
# #MATLAB < 5 and (free RAM MB - 2560) >= 8192. Never touches any other process.
$repo = 'C:\Users\omen\sil_bench\surrogate_falsif'
$dir = Join-Path $repo 'results\laya_v13\r3s5_diag'
$log = Join-Path $dir 'launcher.log'
$sims = Join-Path $dir 'part_b_sims.jsonl'
function Log($m) { [System.IO.File]::AppendAllText($log, ((Get-Date).ToString('yyyy-MM-dd HH:mm:ss') + ' ' + $m + "`r`n"), (New-Object System.Text.UTF8Encoding($false))) }
function NSims() { if (Test-Path $sims) { return @([System.IO.File]::ReadAllLines($sims)).Count } else { return 0 } }
Log 'launcher v3 started (cap 5, 24 h)'
$deadline = (Get-Date).AddHours(24)
$py = 'C:\Users\omen\sil_bench\.venv-bench\Scripts\python.exe'
$fails = 0
while ((Get-Date) -lt $deadline) {
    $m = @(Get-Process -Name MATLAB -ErrorAction SilentlyContinue).Count
    $free = [int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1024)
    if ($m -lt 5 -and ($free - 2560) -ge 8192) {
        Log "gate open matlab=$m free_mb=$free : starting probe (sims so far $(NSims))"
        $p = Start-Process -FilePath $py -ArgumentList '-m','experiments.laya_v13.r3s5_probe_sim','--inputs','results\laya_v13\r3s5_diag\part_b_inputs.json','--out','results\laya_v13\r3s5_diag\part_b_sims.jsonl','--i-am-launching' -WorkingDirectory $repo -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $dir 'probe.out') -RedirectStandardError (Join-Path $dir 'probe.err')
        Log ('probe pid ' + $p.Id)
        $p.WaitForExit()
        $n = NSims
        Log ('probe exited code ' + $p.ExitCode + "; sims $n / 1166")
        if ($n -ge 1166) { Log 'DONE'; exit 0 }
        if ($p.ExitCode -ne 0) { $fails++ }
        if ($fails -ge 3) { Log 'probe failed 3 times: stopping launcher (see probe.err)'; exit 1 }
        Start-Sleep -Seconds 300
        continue
    }
    Log "wait matlab=$m free_mb=$free (need free >= 10752, matlab < 5)"
    Start-Sleep -Seconds 300
}
Log 'gave up after 24 h'
