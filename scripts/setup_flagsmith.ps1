param([Parameter(Mandatory)][int]$OrganizationId, [int]$SharedProjectId)
. "$PSScriptRoot\flagsmith_common.ps1"

$projects = @(Invoke-IntentJson project list --organisation $OrganizationId | Where-Object name -CEQ 'INTENT')
if ($projects.Count -gt 1) { throw 'Multiple INTENT projects matched.' }
$project = if ($projects.Count -eq 1) { $projects[0] } elseif ($SharedProjectId) {
    @(Invoke-IntentJson project list --organisation $OrganizationId | Where-Object id -EQ $SharedProjectId)[0]
} else { Invoke-IntentJson project create INTENT --organisation $OrganizationId }
$shared = $SharedProjectId -gt 0 -and $project.id -eq $SharedProjectId -and $project.name -cne 'INTENT'
if (!$project -or $project.organisation -ne $OrganizationId -or (!$shared -and $project.name -cne 'INTENT')) { throw 'Unverified project scope.' }
$existing = @(Invoke-IntentJson environment list --project $project.id)
foreach ($name in @('INTENT Development', 'INTENT Experiment')) {
    $matches = @($existing | Where-Object name -CEQ $name)
    if ($matches.Count -gt 1) { throw "Multiple environments named $name." }
    if (!$matches.Count) { $null = Invoke-IntentJson environment create $name --project $project.id }
}
$existing = @(Invoke-IntentJson environment list --project $project.id)
$dev = @($existing | Where-Object name -CEQ 'INTENT Development')[0]
$final = @($existing | Where-Object name -CEQ 'INTENT Experiment')[0]
if (!$dev.api_key -or !$final.api_key -or $dev.api_key -ceq $final.api_key) { throw 'Failed to verify separate environments.' }
Save-IntentScope $project $dev $final $shared

$feature = 'intent_search_ranking_engine'
$features = @(Invoke-IntentJson feature list --project $project.id)
if (!($features | Where-Object name -CEQ $feature)) {
    $null = Invoke-IntentJson feature create $feature --value lexical_v1 --project $project.id --environment $dev.api_key
}
$variants = @(Invoke-IntentJson feature variant list $feature --project $project.id --environment $dev.api_key)
if (!($variants | Where-Object key -CEQ 'hybrid_v2')) {
    $null = Invoke-IntentJson feature variant add $feature --value hybrid_v2 --type string --key hybrid_v2 --weight 0 --project $project.id --environment $dev.api_key
}
foreach ($item in @($dev,$final)) {
    $flag = Invoke-IntentJson flag get $feature --project $project.id --environment $item.api_key
    if (!$flag.enabled) {
        $null = Invoke-IntentJson flag update $feature --enable --value lexical_v1 --type string --project $project.id --environment $item.api_key --yes
    }
    $root = "api/v1/environments/$($item.api_key)/warehouse-connections/"
    $warehouse = @(Invoke-IntentJson api $root)
    if (!$warehouse.Count) {
        $null = Invoke-IntentJson api $root --method POST --raw-field warehouse_type=flagsmith
        $warehouse = @(Invoke-IntentJson api $root)
    }
    if ($warehouse.Count -ne 1 -or $warehouse[0].warehouse_type -ne 'flagsmith') { throw 'Unexpected warehouse configuration.' }
    if ($warehouse[0].status -eq 'created') {
        $null = Invoke-IntentPost "$root$($warehouse[0].id)/test-warehouse-connection/" @{}
        $warehouse = @(Get-IntentItems $root)
    }
    "$($item.name) warehouse $($warehouse[0].status)"
}
"Verified INTENT project $($project.id). SDK configuration written to ignored data/flagsmith-scope.json."
