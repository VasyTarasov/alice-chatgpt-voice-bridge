$ErrorActionPreference = 'Stop'
$project = Split-Path $PSScriptRoot -Parent
$python = Join-Path $project '.venv\Scripts\python.exe'
$pythonw = Join-Path $project '.venv\Scripts\pythonw.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Create .venv and install requirements first; see docs/SETUP.md' }
$runtime = Join-Path $project 'runtime'
foreach ($setting in @('config.json','voice-runtime.json','local_paths.json')) {
    if (-not (Test-Path -LiteralPath (Join-Path $runtime $setting))) { throw "Missing local setting: $setting" }
}
$services = @(@{Port=8767;File='server.py'}, @{Port=8771;File='voice_runtime.py'})
foreach ($service in $services) {
    if (-not (Get-NetTCPConnection -State Listen -LocalPort $service.Port -ErrorAction SilentlyContinue)) {
        Start-Process $pythonw -ArgumentList @('"' + (Join-Path $runtime $service.File) + '"') -WorkingDirectory $runtime -WindowStyle Hidden
    }
}
Start-Sleep -Seconds 2
& $python (Join-Path $runtime 'launch_voice_browser.py')
if ($LASTEXITCODE -ne 0) { throw 'Browser is not ready; see docs/BROWSER.md' }
& $python (Join-Path $runtime 'voice_station_control.py') ensure
if ($LASTEXITCODE -ne 0) { throw 'A station could not be prepared; inspect settings and SSH' }
Write-Output 'Bridge started. For first setup, select the ChatGPT tab with the extension button.'
