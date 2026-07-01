[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$FunctionAppName,

    [string]$ProjectPath = $PSScriptRoot,

    [switch]$NoBuild
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Assert-Command {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Name
    )

    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
        throw "Missing required command: '$Name'. Install it and try again."
    }
}

Assert-Command -Name "func"

$projectFullPath = (Resolve-Path -Path $ProjectPath).Path
$funcIgnorePath = Join-Path -Path $projectFullPath -ChildPath ".funcignore"

if (-not (Test-Path -Path $funcIgnorePath -PathType Leaf)) {
    throw "Missing .funcignore at '$funcIgnorePath'. Create it first to define excluded publish content."
}

Write-Host "Project path: $projectFullPath"
Write-Host "Function App: $FunctionAppName"
Write-Host "Using exclude rules from .funcignore:"

Get-Content -Path $funcIgnorePath |
    ForEach-Object { $_.Trim() } |
    Where-Object { $_ -and -not $_.StartsWith("#") } |
    ForEach-Object { Write-Host "  - $_" }

$publishArgs = @("azure", "functionapp", "publish", $FunctionAppName, "--python")
if ($NoBuild.IsPresent) {
    $publishArgs += "--no-build"
}

Push-Location -Path $projectFullPath
try {
    & func @publishArgs
    if ($LASTEXITCODE -ne 0) {
        throw "Publish failed with exit code $LASTEXITCODE."
    }
}
finally {
    Pop-Location
}

Write-Host "Publish completed."