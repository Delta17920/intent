param([ValidateSet('development','experiment')][string]$Environment = 'experiment', [guid]$Run = [guid]::Empty)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
& .\scripts\verify_flagsmith.ps1 -Environment $Environment -Refresh
if ($Run -ne [guid]::Empty) {
    & .\.venv\Scripts\python.exe -m backend.benchmark.reconcile --environment $Environment --run $Run
    if ($LASTEXITCODE -ne 0) { throw 'Native counts did not reconcile with the ledger.' }
}
