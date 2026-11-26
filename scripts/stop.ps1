$ErrorActionPreference = 'Stop'
$project = Split-Path $PSScriptRoot -Parent
$runtime = Join-Path $project 'runtime'
$python = Join-Path $project '.venv\Scripts\python.exe'
& $python (Join-Path $runtime 'voice_station_control.py') stop all
if ($LASTEXITCODE -ne 0) { throw 'Some stations were unreachable; retry after they reconnect. Local services were retained.' }
# Stop only this repository's runtime. Retain the panel, tunnels and Chrome login.
$expected = [IO.Path]::GetFullPath((Join-Path $runtime 'voice_runtime.py'))
foreach ($listener in (Get-NetTCPConnection -LocalPort 8771 -State Listen -ErrorAction SilentlyContinue)) {
    $voiceProcess = Get-CimInstance Win32_Process -Filter ('ProcessId=' + $listener.OwningProcess)
    if ($voiceProcess.Name -in @('python.exe','pythonw.exe') -and $voiceProcess.CommandLine.Contains($expected)) {
        Stop-Process -Id $voiceProcess.ProcessId
    }
}
Write-Output 'Voice disabled on configured stations; Chrome and account data retained.'
