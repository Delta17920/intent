param(
    [ValidateSet('Preview','Pilot','Finalize','Rollback')][string]$Action = 'Preview',
    [ValidateSet('development','experiment')][string]$Environment = 'development',
    [ValidateSet('lexical_v1','hybrid_v2')][string]$Variant = 'lexical_v1',
    [ValidateRange(1,100)][int]$Percentage = 10,
    [string]$Reason,
    [switch]$Approve
)
. "$PSScriptRoot\flagsmith_common.ps1"
if ($Action -ne 'Preview' -and (!$Approve -or [string]::IsNullOrWhiteSpace($Reason) -or $Reason.Trim().Length -lt 8)) {
    throw 'Explicit approval and a reason of at least eight characters are required.'
}
$scope = Get-IntentScope
$key = $scope.($Environment + 'Key')
$options = @('--project',$scope.projectId,'--environment',$key)
$isDev = $Environment -eq 'development'
$target = if ($isDev) { Get-Content data/targeting.json -Raw | ConvertFrom-Json }
$feature = if ($isDev) { 'intent_storefront_policy' } else { 'intent_search_ranking_engine' }
if ($isDev -and ($target.project_id -ne $scope.projectId -or $target.feature -cne $feature)) { throw 'Unverified release scope.' }
$previous = Invoke-IntentJson flag get $feature @options
$snapshot = Get-Content "data/native-$Environment.json" -Raw | ConvertFrom-Json
$experimentRoute = "api/v1/environments/$key/experiments/$($snapshot.experiment.id)/"
if ($snapshot.environment -cne $Environment -or $snapshot.project_id -ne $scope.projectId) { throw 'Unverified experiment scope.' }
$live = Invoke-IntentJson api $experimentRoute
$proposed = @{environment=$Environment;feature=$feature;variant=$Variant;beta_percentage=$Percentage}
if ($Action -eq 'Preview') {
    @{previous=$previous;proposed=$proposed;native_status=$live.status;recommendation=(Invoke-RestMethod 'http://127.0.0.1:3210/v1/release').recommendation} |
        ConvertTo-Json -Depth 8
    return
}
if ($Action -eq 'Pilot' -and !$isDev) { throw 'Targeted pilots run only on the independent Development storefront policy.' }
if ($Action -eq 'Finalize' -and $isDev) { throw 'Use Pilot for Development; Finalize is for the measured experiment.' }
if ($Action -eq 'Rollback' -and !$isDev -and $live.status -ne 'completed') { throw 'A running experiment must be concluded through the native operation.' }
$historyPath = 'data/rollout-history.json'
$history = if (Test-Path $historyPath) { @(Get-Content $historyPath -Raw | ConvertFrom-Json) } else { @() }
$last = @($history | Where-Object { $_.environment -eq $Environment -and $_.status -eq 'applied' -and $_.action -ne 'Rollback' } | Select-Object -First 1)
if ($Action -eq 'Rollback' -and !$last.Count) { throw 'No verified earlier policy is available for rollback.' }
if ($Action -eq 'Finalize') {
    $evidence = Invoke-RestMethod 'http://127.0.0.1:3210/v1/release'
    if ($live.status -ne 'running' -or !$evidence.reconciled -or $evidence.native.id -ne $live.id) { throw 'Verified reconciliation and a running native experiment are required.' }
    if ($Variant -eq 'hybrid_v2' -and $evidence.recommendation -ne 'Ship Hybrid V2') { throw 'The release evidence does not support a global Hybrid V2 rollout.' }
}
$entry = @{timestamp=[datetime]::UtcNow.ToString('o');action=$Action;reason=$Reason;environment=$Environment;previous=$previous
    proposed=$proposed;status='requested';applied=$null}
if ($isDev -and $previous.segment_overrides) {
    $entry.previous_segment = Invoke-IntentJson flag get $feature --segment $target.segment_id @options
}
function Save-IntentHistory {
    ConvertTo-Json -InputObject (@($entry) + @($history)) -Depth 14 | Set-Content -LiteralPath $historyPath -Encoding UTF8
}
Save-IntentHistory
try {
    switch ($Action) {
        'Pilot' {
            $null = Invoke-IntentJson flag update $feature --enable --value lexical_v1 --type string --weight hybrid_v2=0 @options --yes
            $null = Invoke-IntentJson flag update $feature --enable --value lexical_v1 --type string --weight "hybrid_v2=$Percentage" --segment $target.segment_id @options --yes
            $segment = Invoke-IntentJson flag get $feature --segment $target.segment_id @options
            if (!$segment.enabled -or ($segment.variants | Where-Object key -CEQ 'hybrid_v2').weight -ne $Percentage) { throw 'Applied beta allocation could not be verified.' }
        }
        'Finalize' {
            $payload = @{rollout_decision='control'}
            if ($Variant -eq 'hybrid_v2') {
                $payload.rollout_decision = 'variant'
                $payload.rollout_variant = ($live.feature.multivariate_options | Where-Object key -CEQ 'hybrid_v2').id
                if (!$payload.rollout_variant) { throw 'Missing keyed native variant.' }
            }
            $null = Invoke-IntentPost "${experimentRoute}complete/" $payload
            $verified = Invoke-IntentJson api $experimentRoute
            if ($verified.status -ne 'completed' -or $verified.rollout_decision -ne $payload.rollout_decision) { throw 'Native conclusion could not be verified.' }
        }
        'Rollback' {
            $saved = $last[0].previous
            if ($isDev -and $last[0].previous_segment) {
                $segment = $last[0].previous_segment
                $segmentSetting = if ($segment.enabled) { '--enable' } else { '--disable' }
                $weight = ($segment.variants | Where-Object key -CEQ 'hybrid_v2').weight
                $null = Invoke-IntentJson flag update $feature $segmentSetting --value $segment.value --type string --weight "hybrid_v2=$weight" --segment $target.segment_id @options --yes
            } elseif ($isDev -and $previous.segment_overrides) {
                $null = Invoke-IntentJson flag delete $feature --segment $target.segment_id @options --yes
            }
            $setting = if ($saved.enabled) { '--enable' } else { '--disable' }
            $weight = ($saved.variants | Where-Object key -CEQ 'hybrid_v2').weight
            $null = Invoke-IntentJson flag update $feature $setting --value $saved.value --type string --weight "hybrid_v2=$weight" @options --yes
        }
    }
    $applied = Invoke-IntentJson flag get $feature @options
    $expected = if ($Action -eq 'Rollback') { $last[0].previous.value } elseif ($Action -eq 'Pilot') { 'lexical_v1' } else { $Variant }
    if ($applied.value -cne $expected) { throw 'Flagsmith returned a different environment default.' }
    $entry.applied = $applied
    $entry.status = 'applied'
    if ($isDev) {
        $pilotAllocation = if($Action -eq 'Pilot') { $Percentage } elseif ($last[0].previous_segment) {
            ($last[0].previous_segment.variants | Where-Object key -CEQ 'hybrid_v2').weight
        }
        @{environment='INTENT Development';variant=$applied.value;enabled=$applied.enabled;segment='INTENT beta merchant';
          beta_percentage=$pilotAllocation} | ConvertTo-Json | Set-Content data/release-policy.json -Encoding UTF8
    } else { & "$PSScriptRoot\verify_flagsmith.ps1" -Environment experiment }
} catch {
    $entry.status = 'review_required'
    throw
} finally { Save-IntentHistory }
"$Action verified for INTENT $Environment."
