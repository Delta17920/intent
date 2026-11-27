$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)

function Invoke-IntentFlagsmith {
    $binary = Get-Command flagsmith -ErrorAction SilentlyContinue
    if ($binary) { & $binary.Source @args } else {
        $cached = Get-ChildItem -Path '.npm-cache\_npx\*\node_modules\@flagsmith\cli_windows_amd64\flagsmith.exe' -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($cached) { & $cached.FullName @args } else { & npm.cmd exec --yes --cache .npm-cache --package=@flagsmith/cli@2.0.0 -- flagsmith @args }
    }
    if ($LASTEXITCODE -ne 0) { throw 'Flagsmith command failed.' }
}

function Invoke-IntentJson {
    $parsed = Invoke-IntentFlagsmith @args --json --no-input | Out-String | ConvertFrom-Json
    $parsed
}

function Invoke-IntentPost([string]$Path, $Payload) {
    $file = Join-Path (Resolve-Path data).Path ("flagsmith-request-" + [guid]::NewGuid() + ".json")
    try {
        [IO.File]::WriteAllText($file, ($Payload | ConvertTo-Json -Depth 16 -Compress), [Text.UTF8Encoding]::new($false))
        Invoke-IntentJson api $Path --method POST --input $file
    } finally { Remove-Item -LiteralPath $file -ErrorAction SilentlyContinue }
}

function Get-IntentItems([string]$Path) {
    $listed = @(Invoke-IntentJson api $Path)
    if ($listed.Count -eq 1 -and $listed[0].PSObject.Properties['results']) {
        if ($listed[0].next) { throw 'Unexpected paginated response. Narrow the scope before making changes.' }
        $listed[0].results
    } else { $listed }
}

function Save-IntentScope($project, $development, $experiment, [bool]$shared) {
    New-Item -ItemType Directory -Path data -Force | Out-Null
    [ordered]@{ projectId = $project.id; organizationId = $project.organisation; shared = $shared; developmentKey = $development.api_key; experimentKey = $experiment.api_key } |
        ConvertTo-Json | Set-Content data/flagsmith-scope.json -Encoding UTF8
}

function Get-IntentScope {
    $scope = Get-Content data/flagsmith-scope.json -Raw | ConvertFrom-Json
    $project = @(Invoke-IntentJson project list --organisation $scope.organizationId | Where-Object { $_.id -eq $scope.projectId })
    if ($project.Count -ne 1 -or (!$scope.shared -and $project[0].name -cne 'INTENT')) {
        throw 'The saved project scope could not be verified.'
    }
    $environments = @(Invoke-IntentJson environment list --project $scope.projectId)
    if (@($environments | Where-Object { $_.name -ceq 'INTENT Development' -and $_.api_key -ceq $scope.developmentKey }).Count -ne 1 -or
        @($environments | Where-Object { $_.name -ceq 'INTENT Experiment' -and $_.api_key -ceq $scope.experimentKey }).Count -ne 1) {
        throw 'The INTENT environments do not match the saved scope.'
    }
    $scope
}
