$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
$python = if (Test-Path '.\.venv\Scripts\python.exe') { '.\.venv\Scripts\python.exe' } else { 'python' }
& $python -m backend.scripts.download_dataset
if ($LASTEXITCODE -ne 0) { throw 'ESCI acquisition failed. Run again to resume the partial download.' }
