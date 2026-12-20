<#
.SYNOPSIS
    Starts BlindGuard (FastAPI backend + React frontend), reads optional .env values,
    checks for port conflicts, verifies health + CPU/GPU device, and opens the browser.
    Pure ASCII script (safe for Windows PowerShell 5.1 without BOM).
#>
param(
    [string]$BindHost = "",
    [int]$BackendPort = 0,
    [int]$FrontendPort = 0,
    [string]$OpenPath = "/",
    [switch]$NoBrowser,
    [switch]$UsePreview,
    [switch]$DemoMode
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$FrontendDir = Join-Path $ProjectRoot "frontend"
$DataDir = Join-Path $ProjectRoot "data"
$EnvFile = Join-Path $ProjectRoot ".env"
$PidFile = Join-Path $DataDir ".blindguard_pids.json"

# Parse optional .env values without overriding explicit CLI flags
$envMap = @{}
if (Test-Path -LiteralPath $EnvFile) {
    foreach ($rawLine in Get-Content -LiteralPath $EnvFile) {
        $line = $rawLine.Trim()
        if ($line -eq "" -or $line.StartsWith("#")) { continue }
        $idx = $line.IndexOf("=")
        if ($idx -gt 0) {
            $k = $line.Substring(0, $idx).Trim()
            $v = $line.Substring($idx + 1).Trim()
            $envMap[$k] = $v
        }
    }
}

if ($BindHost -eq "") {
    $BindHost = if ($envMap.ContainsKey("BACKEND_HOST")) { $envMap["BACKEND_HOST"] } else { "127.0.0.1" }
}
if ($BackendPort -le 0) {
    $BackendPort = if ($envMap.ContainsKey("BACKEND_PORT")) { [int]$envMap["BACKEND_PORT"] } else { 8000 }
}
$FrontendHost = if ($envMap.ContainsKey("FRONTEND_HOST")) { $envMap["FRONTEND_HOST"] } else { $BindHost }
if ($FrontendPort -le 0) {
    $FrontendPort = if ($envMap.ContainsKey("FRONTEND_PORT")) { [int]$envMap["FRONTEND_PORT"] } else { 5173 }
}

$BackendUrl = "http://${BindHost}:${BackendPort}"
$FrontendUrl = "http://${FrontendHost}:${FrontendPort}"
$TargetOpenUrl = "${FrontendUrl}${OpenPath}"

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

Write-Host "==============================================" -ForegroundColor Cyan
if ($DemoMode) {
    Write-Host "  BlindGuard - Simulation Demo Launcher" -ForegroundColor Yellow
    Write-Host "  SIMULATED SCENARIO - NOT REAL-WORLD VALIDATION" -ForegroundColor DarkYellow
} else {
    Write-Host "  BlindGuard - Local Application Launcher" -ForegroundColor White
    Write-Host "  Research prototype only (not safety-certified)" -ForegroundColor DarkGray
}
Write-Host "==============================================" -ForegroundColor Cyan

# 1. Verify initial setup is complete
if (-not (Test-Path -LiteralPath $VenvPython)) {
    Write-Host "[ERROR] Initial setup is incomplete (.venv missing)." -ForegroundColor Red
    Write-Host "        Double-click Setup-BlindGuard.bat first, then try again." -ForegroundColor Yellow
    exit 1
}

$pkgCheck = & $VenvPython -c "import importlib.util as u; print(int(all(bool(u.find_spec(m)) for m in ('fastapi','uvicorn','sqlalchemy','cv2','numpy','scipy'))))" 2>$null
if ($LASTEXITCODE -ne 0 -or $pkgCheck -ne "1") {
    Write-Host "[ERROR] Required Python packages are missing inside .venv." -ForegroundColor Red
    Write-Host "        Double-click Setup-BlindGuard.bat to complete setup." -ForegroundColor Yellow
    exit 1
}

if (-not (Test-Path -LiteralPath (Join-Path $FrontendDir "node_modules"))) {
    Write-Host "[ERROR] Frontend dependencies are missing (frontend/node_modules)." -ForegroundColor Red
    Write-Host "        Double-click Setup-BlindGuard.bat to complete setup." -ForegroundColor Yellow
    exit 1
}

if (-not $DemoMode -and -not (Test-Path -LiteralPath (Join-Path $ProjectRoot "models\yolo11s.pt")) -and -not (Test-Path -LiteralPath (Join-Path $ProjectRoot "models\yolo11n.pt"))) {
    Write-Host "[WARN] No YOLO11 weights found in models/. Video analysis requires weights." -ForegroundColor Yellow
    Write-Host "       Simulation Lab works without weights. Run scripts/download_models.py to fetch weights." -ForegroundColor DarkGray
}

New-Item -ItemType Directory -Path $DataDir -Force | Out-Null

$state = @{
    backend_pid = $null
    frontend_pid = $null
    backend_host = $BindHost
    backend_port = $BackendPort
    frontend_host = $FrontendHost
    frontend_port = $FrontendPort
    started_at = (Get-Date).ToUniversalTime().ToString("o")
}

# 2. Start Backend or detect existing BlindGuard vs port conflict
$backendListening = Test-PortListening -TargetHost $BindHost -Port $BackendPort
if ($backendListening) {
    try {
        $existing = Invoke-RestMethod -Uri "${BackendUrl}/api/health" -TimeoutSec 2 -ErrorAction Stop
        if ($existing.service -eq "BlindGuard") {
            Write-Host "[OK] BlindGuard backend is already running on $BackendUrl (no duplicate started)." -ForegroundColor Yellow
        } else {
            Write-Host "[ERROR] Port $BackendPort is already used by another application." -ForegroundColor Red
            Write-Host "        Stop that application or set BACKEND_PORT in .env (see docs/TROUBLESHOOTING.md)." -ForegroundColor Yellow
            exit 1
        }
    } catch {
        Write-Host "[ERROR] Port $BackendPort is already occupied by an unresponsive or unrelated process." -ForegroundColor Red
        Write-Host "        Stop the conflicting process or change BACKEND_PORT in .env." -ForegroundColor Yellow
        exit 1
    }
} else {
    Write-Host "-> Starting FastAPI backend on $BackendUrl ..." -ForegroundColor Cyan
    $backendProc = Start-Process `
        -FilePath $VenvPython `
        -ArgumentList @("-m", "uvicorn", "backend.app.main:app", "--host", $BindHost, "--port", "$BackendPort") `
        -WorkingDirectory $ProjectRoot `
        -RedirectStandardOutput (Join-Path $DataDir "backend_server.log") `
        -RedirectStandardError (Join-Path $DataDir "backend_server.err.log") `
        -PassThru `
        -WindowStyle Hidden
    $state.backend_pid = $backendProc.Id
}

# Wait for backend health endpoint
$healthOk = $false
for ($i = 0; $i -lt 50; $i++) {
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
    Write-Host "[ERROR] Backend failed health check at ${BackendUrl}/api/health." -ForegroundColor Red
    Write-Host "        Inspect data/backend_server.log and data/backend_server.err.log." -ForegroundColor Yellow
    exit 1
}

# Query actual runtime device (CPU vs CUDA GPU)
$deviceLabel = "unknown"
try {
    $sysInfo = Invoke-RestMethod -Uri "${BackendUrl}/api/system/info" -TimeoutSec 5 -ErrorAction Stop
    if ($sysInfo.cuda_available -and $sysInfo.gpu_name) {
        $deviceLabel = "$($sysInfo.selected_device) ($($sysInfo.gpu_name))"
    } else {
        $deviceLabel = "$($sysInfo.selected_device) (CPU fallback)"
    }
} catch {
    $deviceLabel = "unavailable"
}
Write-Host "[OK] Backend healthy at $BackendUrl | Device: $deviceLabel" -ForegroundColor Green

# 3. Start Frontend or reuse existing BlindGuard frontend
$frontendListening = Test-PortListening -TargetHost $FrontendHost -Port $FrontendPort
if ($frontendListening) {
    try {
        $html = (Invoke-WebRequest -Uri $FrontendUrl -TimeoutSec 5 -UseBasicParsing -ErrorAction Stop).Content
        if ($html -match "BlindGuard") {
            Write-Host "[OK] BlindGuard frontend is already running on $FrontendUrl (no duplicate started)." -ForegroundColor Yellow
        } else {
            Write-Host "[ERROR] Port $FrontendPort is already used by another web server." -ForegroundColor Red
            Write-Host "        Stop that server or set FRONTEND_PORT in .env." -ForegroundColor Yellow
            exit 1
        }
    } catch {
        Write-Host "[ERROR] Port $FrontendPort is already occupied by an unresponsive or unrelated process." -ForegroundColor Red
        exit 1
    }
} else {
    $frontendMode = if ($UsePreview) { "preview" } else { "dev" }
    Write-Host "-> Starting React frontend ($frontendMode) on $FrontendUrl ..." -ForegroundColor Cyan
    $frontendProc = Start-Process `
        -FilePath "cmd.exe" `
        -ArgumentList @("/c", "npm", "run", $frontendMode, "--", "--host", $FrontendHost, "--port", "$FrontendPort", "--strictPort") `
        -WorkingDirectory $FrontendDir `
        -RedirectStandardOutput (Join-Path $DataDir "frontend_server.log") `
        -RedirectStandardError (Join-Path $DataDir "frontend_server.err.log") `
        -PassThru `
        -WindowStyle Hidden
    $state.frontend_pid = $frontendProc.Id
}

$frontendOk = $false
for ($i = 0; $i -lt 45; $i++) {
    # Check HTTP readiness, not just open TCP socket
    $httpReady = $false
    try {
        $resp = Invoke-WebRequest -Uri $FrontendUrl -TimeoutSec 5 -UseBasicParsing -ErrorAction Stop
        $httpReady = ($resp.StatusCode -ge 200 -and $resp.StatusCode -lt 400)
    } catch { }
    if ($httpReady) {
        $frontendOk = $true
        break
    }
    Start-Sleep -Milliseconds 500
}
if (-not $frontendOk) {
    Write-Host "[ERROR] Frontend failed to listen on $FrontendUrl." -ForegroundColor Red
    Write-Host "        Inspect data/frontend_server.log and data/frontend_server.err.log." -ForegroundColor Yellow
    exit 1
}

# Save PIDs ONLY for processes launched by this script
$state | ConvertTo-Json | Set-Content -Path $PidFile -Encoding UTF8

Write-Host ""
Write-Host "==============================================" -ForegroundColor Green
Write-Host "  BlindGuard is running!" -ForegroundColor Green
Write-Host "  Dashboard : $TargetOpenUrl" -ForegroundColor White
Write-Host "  Backend   : $BackendUrl" -ForegroundColor White
Write-Host "  API Docs  : ${BackendUrl}/docs" -ForegroundColor White
Write-Host "  Device    : $deviceLabel" -ForegroundColor White
Write-Host "  Stop app  : Double-click Stop-BlindGuard.bat" -ForegroundColor DarkGray
Write-Host "==============================================" -ForegroundColor Green

if (-not $NoBrowser) {
    Start-Process $TargetOpenUrl | Out-Null
}
