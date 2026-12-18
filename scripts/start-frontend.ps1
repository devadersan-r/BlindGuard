<#
.SYNOPSIS
    Starts the BlindGuard React + Vite development frontend.
#>
param(
    [string]$BindHost = "127.0.0.1",
    [int]$Port = 5173
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$FrontendDir = Join-Path $ProjectRoot "frontend"

if (-not (Test-Path (Join-Path $FrontendDir "package.json"))) {
    Write-Error "Frontend package.json not found at '$FrontendDir'."
    exit 1
}

if (-not (Test-Path (Join-Path $FrontendDir "node_modules"))) {
    Write-Error "frontend/node_modules not found. Run 'npm install' inside frontend/ first."
    exit 1
}

Push-Location $FrontendDir
try {
    Write-Host "Starting BlindGuard frontend at http://${BindHost}:${Port} ..." -ForegroundColor Cyan
    npm run dev -- --host $BindHost --port $Port
}
finally {
    Pop-Location
}
