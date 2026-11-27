param([switch]$Production)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root
if (!(Test-Path data/catalog.duckdb) -or !(Test-Path data/frozen.json)) { throw 'Run .\scripts\setup.ps1 -PrepareData first.' }
foreach ($port in @(3200,3210)) {
    if (Test-NetConnection 127.0.0.1 -Port $port -InformationLevel Quiet -WarningAction SilentlyContinue) {
        throw "Loopback port $port is already in use. Use the running INTENT instance or stop the process you started."
    }
}
$data = (Resolve-Path data).Path
$backend = Start-Process -FilePath "$root\.venv\Scripts\python.exe" -ArgumentList '-m uvicorn backend.main:app --host 127.0.0.1 --port 3210 --no-access-log' -WorkingDirectory $root -WindowStyle Hidden -RedirectStandardOutput "$data\api.stdout.log" -RedirectStandardError "$data\api.stderr.log" -PassThru
$mode = if ($Production) { 'start' } else { 'dev' }
try {
    $frontend = Start-Process -FilePath (Get-Command node).Source -ArgumentList "node_modules/next/dist/bin/next $mode --hostname 127.0.0.1 --port 3200" -WorkingDirectory $root -WindowStyle Hidden -RedirectStandardOutput "$data\web.stdout.log" -RedirectStandardError "$data\web.stderr.log" -PassThru
    @{root=$root; processes=@($backend,$frontend | ForEach-Object { @{id=$_.Id; started=$_.StartTime.ToUniversalTime().ToString('o')} })} |
        ConvertTo-Json -Depth 5 | Set-Content data/servers.json -Encoding UTF8
    'INTENT is starting at http://127.0.0.1:3200'
} catch {
    Stop-Process -Id $backend.Id -ErrorAction SilentlyContinue
    throw
}
