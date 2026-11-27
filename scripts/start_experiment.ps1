param([Parameter(Mandatory)][ValidateSet('development','experiment')][string]$Environment, [switch]$Start)
. "$PSScriptRoot\flagsmith_common.ps1"
$scope = Get-IntentScope
$key = $scope.($Environment + 'Key')
$base = "api/v1/environments/$key"
$experimentName = if ($Environment -eq 'development') { 'INTENT Development Replay' } else { 'INTENT ESCI Held-out Search Ranking' }
$hypothesis = if ($Environment -eq 'development') {
    'Verify that both ranking variants can be assigned and their observed outcomes can be reconciled using ESCI training queries.'
} else {
    'On held-out historical Amazon ESCI US shopping queries with an exact candidate, Hybrid V2 increases exact-product presence in the top three compared with Lexical V1.'
}
$warehouse = @(Get-IntentItems "$base/warehouse-connections/")
if ($warehouse.Count -ne 1 -or $warehouse[0].status -ne 'connected' -or $warehouse[0].warehouse_type -ne 'flagsmith') {
    throw "INTENT $Environment warehouse is not connected."
}
$feature = Invoke-IntentJson feature get intent_search_ranking_engine --project $scope.projectId --environment $key
$variation = @($feature.variants | Where-Object { $_.key -ceq 'hybrid_v2' -and $_.value -ceq 'hybrid_v2' })
if (!$feature.id -or $variation.Count -ne 1) { throw 'Verify the INTENT ranking feature and keyed hybrid variant.' }

$metricList = @(Get-IntentItems "$base/experiment-metrics/")
$configured = @()
$definitions = @(
    @{event='intent_exact_match_top3'; name='Exact product in top three'; aggregation='occurrence'; direction='up'}
    @{event='intent_ndcg_at_10'; name='nDCG at ten'; aggregation='mean'; direction='up'}
    @{event='intent_irrelevant_top1'; name='Irrelevant first result'; aggregation='occurrence'; direction='down'}
    @{event='intent_exact_match_top1'; name='Exact first result'; aggregation='occurrence'; direction='up'}
    @{event='intent_search_latency_ms'; name='Ranking latency'; aggregation='mean'; direction='down'}
    @{event='intent_reciprocal_rank'; name='Exact reciprocal rank'; aggregation='mean'; direction='up'}
    @{event='intent_search_failure'; name='Search failure'; aggregation='occurrence'; direction='down'}
)
foreach ($definition in $definitions) {
    $found = @($metricList | Where-Object { $_.definition.event -ceq $definition.event })
    if ($found.Count -gt 1) { throw "Duplicate metric for $($definition.event)." }
    $metric = if ($found.Count) { $found[0] } else {
        Invoke-IntentPost "$base/experiment-metrics/" @{
            name=$definition.name; aggregation=$definition.aggregation; direction=$definition.direction
            definition=@{version=1;event=$definition.event}
        }
    }
    if (!$metric.id -or $metric.aggregation -ne $definition.aggregation -or $metric.direction -ne $definition.direction) {
        throw "Unexpected metric configuration for $($definition.event)."
    }
    $direction = if ($definition.direction -eq 'up') { 'increase' } else { 'decrease' }
    $configured += @{metric=$metric.id; expected_direction=$direction}
}

$existing = @(Get-IntentItems "$base/experiments/" | Where-Object name -CEQ $experimentName)
if ($existing.Count -gt 1) { throw 'Ambiguous INTENT native experiment.' }
$id = if ($existing.Count) { $existing[0].id } else {
    (Invoke-IntentPost "$base/experiments/" @{
        feature=$feature.id; name=$experimentName; hypothesis=$hypothesis; metrics=$configured
        experiment_rollout=@{
            enabled=$true; rollout_percentage=100; feature_state_value=@{type='string';value='lexical_v1'}
            multivariate_feature_state_values=@(@{multivariate_feature_option=$variation[0].id;percentage_allocation=50})
        }
    }).id
}
$experiment = Invoke-IntentJson api "$base/experiments/$id/"
if (!$experiment.id -or $experiment.feature.id -ne $feature.id) { throw 'Unexpected native experiment identity.' }
if ($Start -and $experiment.status -in @('created','draft')) {
    if ($Environment -eq 'experiment' -and !(Test-Path data/development-reconciled.json)) {
        throw 'Reconcile the native Development smoke before starting the held-out experiment.'
    }
    $null = Invoke-IntentPost "$base/experiments/$($experiment.id)/start/" @{}
    $experiment = Invoke-IntentJson api "$base/experiments/$($experiment.id)/"
}
$snapshot = @{ environment=$Environment; project_id=$scope.projectId; warehouse=$warehouse[0]; experiment=$experiment
    fetched_at=[datetime]::UtcNow.ToString('o'); url="https://app.flagsmith.com/project/$($scope.projectId)/environment/$key/experiments/$($experiment.id)" }
$snapshot | ConvertTo-Json -Depth 18 | Set-Content "data/native-$Environment.json" -Encoding UTF8
"INTENT $Environment experiment $($experiment.id) is $($experiment.status)."
