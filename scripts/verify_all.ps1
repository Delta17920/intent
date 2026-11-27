$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
& .\.venv\Scripts\python.exe -m pytest
if ($LASTEXITCODE -ne 0) { throw 'Python tests failed.' }
foreach ($task in @('lint','typecheck','test','build','test:e2e')) {
    & npm.cmd run $task
    if ($LASTEXITCODE -ne 0) { throw "npm run $task failed." }
}
& .\scripts\smoke_test.ps1
