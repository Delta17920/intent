param([switch]$PrepareData)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
if ((node --version) -notmatch '^v24\.') { throw 'Use Node.js 24 for INTENT.' }
if (!(Test-Path .venv/Scripts/python.exe)) {
    & py -3.12 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Install Python 3.12 or create .venv with a compatible Python version.' }
}
& .\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt --disable-pip-version-check
if ($LASTEXITCODE -ne 0) { throw 'Python dependency installation failed.' }
& npm.cmd ci --cache .npm-cache
if ($LASTEXITCODE -ne 0) { throw 'Node dependency installation failed.' }
if ($PrepareData) {
    & .\scripts\download_dataset.ps1
    if (!(Test-Path data/catalog.duckdb)) { & .\scripts\prepare_dataset.ps1 }
    if (!(Test-Path data/frozen.json)) {
        & .\.venv\Scripts\python.exe -m backend.scripts.tune --sessions 400
        if ($LASTEXITCODE -ne 0) { throw 'Training-only ranking calibration failed.' }
    }
}
