$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root
if (!(Test-Path data/servers.json)) { 'No processes recorded by the INTENT start script.'; return }
$state = Get-Content data/servers.json -Raw | ConvertFrom-Json
if ($state.root -cne $root) { throw 'The recorded working directory does not match INTENT.' }
foreach ($entry in $state.processes) {
    $process = Get-Process -Id $entry.id -ErrorAction SilentlyContinue
    if (!$process -or $process.StartTime.ToUniversalTime().ToString('o') -cne $entry.started) { continue }
    if ($process.ProcessName -notin @('node','python')) { throw 'Invalid process identity.' }
    $children = @(Get-CimInstance Win32_Process -Filter "ParentProcessId=$($process.Id)" -ErrorAction Stop)
    foreach ($child in $children) {
        if ($child.CommandLine -match 'next.*start-server\.js|uvicorn backend\.main:app --host 127\.0\.0\.1 --port 3210') {
            Stop-Process -Id $child.ProcessId -ErrorAction SilentlyContinue
        }
    }
    Stop-Process -Id $process.Id -ErrorAction SilentlyContinue
}
Remove-Item -LiteralPath data/servers.json
'Stopped processes registered by the INTENT start script.'
