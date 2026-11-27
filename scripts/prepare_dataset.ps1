$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
& .\.venv\Scripts\python.exe -m backend.scripts.prepare_dataset
if ($LASTEXITCODE -ne 0) { throw 'ESCI preparation failed.' }
