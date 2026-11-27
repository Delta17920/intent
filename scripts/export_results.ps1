param([Parameter(Mandatory)][guid]$Run)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
New-Item -ItemType Directory -Path data/exports -Force | Out-Null
foreach ($format in @('json','csv')) {
    $file = "data/exports/intent-$Run.$format"
    Invoke-WebRequest -Uri "http://127.0.0.1:3210/v1/replays/$Run/export?format=$format" -UseBasicParsing -OutFile $file
    "Saved $file"
}
