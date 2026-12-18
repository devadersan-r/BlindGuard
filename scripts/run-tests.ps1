<#
.SYNOPSIS
    Runs BlindGuard backend tests (Pytest) and frontend checks (TypeScript, ESLint, Vitest, build).
#>
param(
    [switch]$SkipBuild
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$FrontendDir = Join-Path $ProjectRoot "frontend"
$exitCode = 0

Write-Host "=== Running Python Tests (Pytest: backend + vision) ===" -ForegroundColor Cyan
Push-Location $ProjectRoot
try {
    & $VenvPython -m pytest backend/tests vision/tests -v
    if ($LASTEXITCODE -ne 0) { $exitCode = $LASTEXITCODE }
}
finally {
    Pop-Location
}

Write-Host ""
Write-Host "=== Running Frontend Checks ===" -ForegroundColor Cyan
Push-Location $FrontendDir
try {
    Write-Host "-> TypeScript type check" -ForegroundColor Yellow
    npx tsc --noEmit
    if ($LASTEXITCODE -ne 0) { $exitCode = $LASTEXITCODE }

    Write-Host "-> Oxlint" -ForegroundColor Yellow
    npm run lint
    if ($LASTEXITCODE -ne 0) { $exitCode = $LASTEXITCODE }

    Write-Host "-> Vitest" -ForegroundColor Yellow
    npm run test -- --run
    if ($LASTEXITCODE -ne 0) { $exitCode = $LASTEXITCODE }

    if (-not $SkipBuild) {
        Write-Host "-> Production build" -ForegroundColor Yellow
        npm run build
        if ($LASTEXITCODE -ne 0) { $exitCode = $LASTEXITCODE }
    }
}
finally {
    Pop-Location
}

exit $exitCode
