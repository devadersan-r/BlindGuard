<#
.SYNOPSIS
    Starts the BlindGuard FastAPI backend using the project's isolated virtual environment.
#>
param(
    [string]$BindHost = "127.0.0.1",
    [int]$Port = 8000,
    [switch]$NoReload
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Error "Virtual environment not found at '$VenvPython'. Run environment setup first."
    exit 1
}

Push-Location $ProjectRoot
try {
    $uvicornArgs = @("-m", "uvicorn", "backend.app.main:app", "--host", $BindHost, "--port", "$Port")
    if (-not $NoReload) {
        $uvicornArgs += "--reload"
    }
    Write-Host "Starting BlindGuard backend at http://${BindHost}:${Port} ..." -ForegroundColor Cyan
    & $VenvPython @uvicornArgs
}
finally {
    Pop-Location
}
