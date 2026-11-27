param([Parameter(Mandatory)][string]$Path)
$ErrorActionPreference = 'Stop'
$file = Get-Item -LiteralPath $Path
if ($file.PSIsContainer -or $file.Length -gt 1MB) { throw 'Choose a CSV file of at most 1 MB.' }
$root = Split-Path -Parent $PSScriptRoot
$secret = if ($env:INTENT_ADMIN_TOKEN) { $env:INTENT_ADMIN_TOKEN } else { (Get-Content (Join-Path $root 'data/admin-token') -Raw).Trim() }
Invoke-RestMethod -Uri 'http://127.0.0.1:3210/v1/catalog/import' -Method Post -InFile $file.FullName -ContentType 'text/csv' -Headers @{ Authorization="Bearer $secret" }
