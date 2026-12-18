<#
.SYNOPSIS
    Starts the complete BlindGuard stack (FastAPI backend + React frontend),
    waits for health verification, avoids duplicate instances, and opens the browser.
#>
param(
    [string]$BindHost = "127.0.0.1",
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 5173,
    [switch]$NoBrowser,
    [switch]$UsePreview
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$FrontendDir = Join-Path $ProjectRoot "frontend"
$DataDir = Join-Path $ProjectRoot "data"
$PidFile = Join-Path $DataDir ".blindguard_pids.json"
$BackendUrl = "http://${BindHost}:${BackendPort}"
$FrontendUrl = "http://${BindHost}:${FrontendPort}"

function Test-PortListening([string]$TargetHost, [int]$Port) {
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $iar = $client.BeginConnect($TargetHost, $Port, $null, $null)
        $connected = $iar.AsyncWaitHandle.WaitOne(350, $false)
        if ($connected -and $client.Connected) {
            $client.EndConnect($iar)
            return $true
        }
        return $false
    } catch {
        return $false
    } finally {
        $client.Close()
    }
}

Write-Host "=== BlindGuard Local Launcher ===" -ForegroundColor Cyan
Write-Host "Research prototype only - not a certified road safety system." -ForegroundColor DarkGray

# 1. Verify virtual environment & key dependencies
if (-not (Test-Path $VenvPython)) {
    Write-Error "Virtual environment not found at '$VenvPython'. Create .venv with Python 3.11 and install backend/requirements.txt first."
    exit 1
}

& $VenvPython -c "import fastapi, uvicorn, sqlalchemy, torch, cv2, ultralytics" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Error "Required Python packages are missing in .venv. Run: .venv\Scripts\python.exe -m pip install -r backend\requirements.txt"
    exit 1
}

if (-not (Test-Path (Join-Path $FrontendDir "node_modules"))) {
    Write-Error "frontend/node_modules not found. Run 'npm install' inside frontend/ first."
    exit 1
}

if (-not (Test-Path $DataDir)) {
    New-Item -ItemType Directory -Path $DataDir -Force | Out-Null
}

# Load existing PID record if present
$state = @{
    backend_pid = $null
    frontend_pid = $null
    backend_port = $BackendPort
    frontend_port = $FrontendPort
    started_at = (Get-Date).ToUniversalTime().ToString("o")
}

# 2. Start Backend (skip duplicate if already healthy on target port)
$backendAlreadyRunning = Test-PortListening -TargetHost $BindHost -Port $BackendPort
if ($backendAlreadyRunning) {
    Write-Host "[OK] Backend port $BackendPort is already in use - checking health (no duplicate started)." -ForegroundColor Yellow
} else {
    $backendLog = Join-Path $DataDir "backend_server.log"
    Write-Host "-> Starting FastAPI backend on $BackendUrl ..." -ForegroundColor Cyan
    $backendProc = Start-Process `
        -FilePath $VenvPython `
        -ArgumentList @("-m", "uvicorn", "backend.app.main:app", "--host", $BindHost, "--port", "$BackendPort") `
        -WorkingDirectory $ProjectRoot `
        -RedirectStandardOutput $backendLog `
        -RedirectStandardError (Join-Path $DataDir "backend_server.err.log") `
        -PassThru `
        -WindowStyle Hidden
    $state.backend_pid = $backendProc.Id
}

# Wait for backend health endpoint
$healthOk = $false
for ($i = 0; $i -lt 45; $i++) {
    try {
        $resp = Invoke-RestMethod -Uri "${BackendUrl}/api/health" -TimeoutSec 2 -ErrorAction Stop
        if ($resp.status -eq "ok") {
            $healthOk = $true
            break
        }
    } catch {
        Start-Sleep -Milliseconds 500
    }
}

if (-not $healthOk) {
    Write-Error "BlindGuard backend failed health check at ${BackendUrl}/api/health. Inspect data/backend_server.log and data/backend_server.err.log."
    exit 1
}
Write-Host "[OK] Backend healthy at $BackendUrl (Swagger UI: ${BackendUrl}/docs)" -ForegroundColor Green

# 3. Start Frontend (skip duplicate if already listening)
$frontendAlreadyRunning = Test-PortListening -TargetHost $BindHost -Port $FrontendPort
if ($frontendAlreadyRunning) {
    Write-Host "[OK] Frontend port $FrontendPort is already in use (no duplicate started)." -ForegroundColor Yellow
} else {
    $frontendMode = if ($UsePreview) { "preview" } else { "dev" }
    Write-Host "-> Starting React frontend ($frontendMode) on $FrontendUrl ..." -ForegroundColor Cyan
    $frontendProc = Start-Process `
        -FilePath "cmd.exe" `
        -ArgumentList @("/c", "npm", "run", $frontendMode, "--", "--host", $BindHost, "--port", "$FrontendPort", "--strictPort") `
        -WorkingDirectory $FrontendDir `
        -RedirectStandardOutput (Join-Path $DataDir "frontend_server.log") `
        -RedirectStandardError (Join-Path $DataDir "frontend_server.err.log") `
        -PassThru `
        -WindowStyle Hidden
    $state.frontend_pid = $frontendProc.Id
}

$frontendOk = $false
for ($i = 0; $i -lt 40; $i++) {
    if (Test-PortListening -TargetHost $BindHost -Port $FrontendPort) {
        $frontendOk = $true
        break
    }
    Start-Sleep -Milliseconds 500
}

if (-not $frontendOk) {
    Write-Error "BlindGuard frontend failed to start on ${FrontendUrl}. Inspect data/frontend_server.log and data/frontend_server.err.log."
    exit 1
}

# Save PIDs ONLY for processes launched by this script
$state | ConvertTo-Json | Set-Content -Path $PidFile -Encoding UTF8

Write-Host ""
Write-Host "==============================================" -ForegroundColor Green
Write-Host "  BlindGuard is running!" -ForegroundColor Green
Write-Host "  Dashboard : $FrontendUrl" -ForegroundColor White
Write-Host "  Backend   : $BackendUrl" -ForegroundColor White
Write-Host "  API Docs  : ${BackendUrl}/docs" -ForegroundColor White
Write-Host "  Stop cmd  : .\scripts\stop-blindguard.ps1" -ForegroundColor DarkGray
Write-Host "==============================================" -ForegroundColor Green

if (-not $NoBrowser) {
    Start-Process $FrontendUrl | Out-Null
}
