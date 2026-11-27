param([Parameter(Mandatory)][ValidatePattern('^[a-z0-9]{20}$')][string]$ProjectRef, [switch]$AllowSharedProject)
. "$PSScriptRoot\supabase_common.ps1"
$response = Invoke-IntentSupabase projects list --output-format json | Out-String | ConvertFrom-Json
$projects = if ($response.projects) { $response.projects } else { $response }
$choice = @($projects | Where-Object { ($_.id -ceq $ProjectRef -or $_.ref -ceq $ProjectRef) -and ($_.name -ceq 'INTENT' -or $AllowSharedProject) })
if ($choice.Count -ne 1) { throw 'Project not found or not authorized for the isolated intent schema.' }
$migration = 'supabase/migrations/20261127000100_intent_schema.sql'
$null = Invoke-IntentSupabase db query "--remote=$ProjectRef" --file $migration --yes
$null = Invoke-IntentSupabase db query "--remote=$ProjectRef" --file supabase/seed.sql --yes
"Applied the isolated intent schema to the verified project."
