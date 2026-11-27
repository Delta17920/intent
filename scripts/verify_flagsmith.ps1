param([ValidateSet('development','experiment')][string]$Environment = 'development', [switch]$Refresh)
. "$PSScriptRoot\flagsmith_common.ps1"
$scope = Get-IntentScope
$key = $scope.($Environment + 'Key')
$base = "api/v1/environments/$key"
$warehouse = @(Get-IntentItems "$base/warehouse-connections/")
if ($warehouse.Count -ne 1) { throw 'Expected a single INTENT warehouse.' }
"INTENT $Environment warehouse is $($warehouse[0].status)."
$path = "data/native-$Environment.json"
if (!(Test-Path -LiteralPath $path)) { return }
$snapshot = Get-Content -LiteralPath $path -Raw | ConvertFrom-Json
if ($snapshot.environment -cne $Environment -or $snapshot.project_id -ne $scope.projectId) { throw 'Incorrect environment scope.' }
$experimentPath = "$base/experiments/$($snapshot.experiment.id)/"
$snapshot.experiment = Invoke-IntentJson api $experimentPath
$snapshot.warehouse = $warehouse[0]
$snapshot.fetched_at = [datetime]::UtcNow.ToString('o')
$snapshot | ConvertTo-Json -Depth 18 | Set-Content -LiteralPath $path -Encoding UTF8
if ($snapshot.experiment.status -in @('created','draft')) { return }
if ($Refresh) { $null = Invoke-IntentPost "${experimentPath}results/refresh/" @{} }
$results = Invoke-IntentJson api "${experimentPath}results/"
@{fetched_at=[datetime]::UtcNow.ToString('o'); experiment_id=$snapshot.experiment.id; results=$results} |
    ConvertTo-Json -Depth 24 | Set-Content "data/results-$Environment.json" -Encoding UTF8
"Saved Flagsmith analysis for experiment $($snapshot.experiment.id)."
