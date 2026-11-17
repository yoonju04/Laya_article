# run_quick.ps1 - quick real-CARLA check: by default round 0 only (cold start, ~1 h incl. laya judging).
#
#   powershell -ExecutionPolicy Bypass -File .\run_quick.ps1              # round 0 only
#   powershell -ExecutionPolicy Bypass -File .\run_quick.ps1 -Rounds 1    # + one GP round (exercises --rare-type-picks)
#   powershell -ExecutionPolicy Bypass -File .\run_quick.ps1 -LogFile outputs\run.log   # log to a file
#
# Starts CARLA (Epic, 640x360) if nothing listens on the port, sets the UTF-8 env the leaderboard result table needs
# on Windows, and prefers OPENAI_API_KEY from .env over a stale key left in the shell.
param(
    [int]$Rounds = 0,
    [int]$ColdStart = 8,
    [int]$BatchSize = 6,
    [int]$Seed = 0,
    [int]$Port = 3000,
    [string]$CarlaExe = "C:\Users\omen\CARLA_0.9.15\WindowsNoEditor\CarlaUE4.exe",
    [string]$CarlaQuality = "Medium",  # Epic was ~6x slower than real time; Low crashed on Town03 (shader compilation failure)
    [string]$LogFile = ""            # optional: write run.py stdout+stderr to this file instead of the console
)
$ErrorActionPreference = "Stop"
$repo = $PSScriptRoot
Set-Location $repo

function Test-CarlaPort { [bool](netstat -ano | Select-String "LISTENING" | Select-String ":$Port\s") }

if (-not (Test-CarlaPort)) {
    Write-Host "CARLA not listening on $Port -> starting it ($CarlaQuality, 640x360)"
    Start-Process $CarlaExe -ArgumentList "-carla-rpc-port=$Port", "-quality-level=$CarlaQuality", "-windowed", "-ResX=640", "-ResY=360", "-nosound"
    $t = 0
    while (-not (Test-CarlaPort)) {
        if ($t -ge 180) { throw "CARLA did not open port $Port within 180 s" }
        Start-Sleep 3; $t += 3
    }
    Start-Sleep 15   # let the default map finish loading
}

$envFile = Join-Path $repo ".env"
if ((Test-Path $envFile) -and (Select-String -Path $envFile -Pattern '^\s*OPENAI_API_KEY\s*=\s*\S' -Quiet)) {
    Remove-Item Env:OPENAI_API_KEY -ErrorAction SilentlyContinue   # run.py reads .env only for unset variables
}
$env:CARLA_HOST = "127.0.0.1"
$env:CARLA_PORT = "$Port"
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"

$runArgs = @("run.py", "--real", "--llm-provider", "gpt", "--judge-b", "laya", "--supervisor", "tight",
             "--gp-target", "safety_margin", "--rare-type-picks", "2", "--rare-type-mode", "quiet_seeds",
             "--cold-start", "$ColdStart", "--batch-size", "$BatchSize", "--rounds", "$Rounds", "--seed", "$Seed")
$py = Join-Path $repo ".venv-sil\Scripts\python.exe"
Write-Host "python $($runArgs -join ' ')"
# Windows PowerShell 5.1 turns native stderr (laya's download progress bar) into error records; with "Stop" that
# kills this script and the python child with it. Run python without that, and optionally log via cmd (UTF-8 file).
$ErrorActionPreference = "Continue"
if ($LogFile) {
    Write-Host "log: $LogFile"
    cmd.exe /c "`"$py`" $($runArgs -join ' ') > `"$LogFile`" 2>&1"
} else {
    & $py @runArgs
}
exit $LASTEXITCODE
