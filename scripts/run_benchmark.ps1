param([ValidateSet('development','experiment')][string]$Environment = 'experiment', [int]$Sessions = 8000,
    [int]$Seed = 42, [guid]$Resume = [guid]::Empty)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
$params = @('--environment',$Environment,'--sessions',[string]$Sessions,'--seed',[string]$Seed)
if ($Resume -ne [guid]::Empty) { $params += @('--resume',[string]$Resume) }
& .\.venv\Scripts\python.exe -m backend.benchmark.run @params
if ($LASTEXITCODE -ne 0) { throw 'INTENT replay was not accepted.' }
