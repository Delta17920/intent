. "$PSScriptRoot\flagsmith_common.ps1"
$scope = Get-IntentScope
$opts = @('--project',$scope.projectId,'--environment',$scope.developmentKey)
$feature = 'intent_storefront_policy'
if (!(Invoke-IntentJson feature list --project $scope.projectId | Where-Object name -CEQ $feature)) {
    $null = Invoke-IntentJson feature create $feature --value lexical_v1 @opts
}
if (!(Invoke-IntentJson feature variant list $feature @opts | Where-Object key -CEQ 'hybrid_v2')) {
    $null = Invoke-IntentJson feature variant add $feature --value hybrid_v2 --type string --key hybrid_v2 --weight 0 @opts
}
$segments = @(Invoke-IntentJson segment list --project $scope.projectId | Where-Object name -CEQ 'INTENT beta merchant')
if (!$segments.Count) {
    $rules = '{"type":"ALL","conditions":[{"operator":"EQUAL","property":"intent_merchant","value":"intent-beta"}]}'
    $path = Join-Path (Resolve-Path data).Path 'intent-beta-rules.json'
    [IO.File]::WriteAllText($path, $rules, [Text.UTF8Encoding]::new($false))
    $segments = @(Invoke-IntentJson segment create 'INTENT beta merchant' --project $scope.projectId --feature $feature --rules "@$path")
}
if ($segments.Count -ne 1 -or !$segments[0].id) { throw 'Could not verify one INTENT beta merchant segment.' }
$policy = Invoke-IntentJson flag get $feature @opts
@{segment_id=$segments[0].id; feature=$feature; project_id=$scope.projectId} |
    ConvertTo-Json | Set-Content data/targeting.json -Encoding UTF8
@{environment='INTENT Development';variant=$policy.value;enabled=$policy.enabled;segment='INTENT beta merchant'} |
    ConvertTo-Json | Set-Content data/release-policy.json -Encoding UTF8
"Verified separate INTENT storefront policy and beta-merchant segment. Policy enabled: $($policy.enabled)."
