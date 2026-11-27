$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
function Invoke-IntentSupabase {
    & npm.cmd exec --offline --cache .npm-cache --package=supabase -- supabase @args
    if ($LASTEXITCODE -ne 0) { throw 'Supabase CLI command failed. Run Supabase CLI login in your PowerShell session if needed.' }
}
