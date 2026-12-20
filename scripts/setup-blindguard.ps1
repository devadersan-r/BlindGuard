<#
.SYNOPSIS
    Automated, idempotent first-time setup for BlindGuard on Windows.
    Pure ASCII script (safe for Windows PowerShell 5.1 without BOM).
    Never modifies system Python or system-wide execution policies.
#>
param(
    [ValidateSet("auto", "cpu", "gpu")]
    [string]$Mode = "auto",
    [switch]$SkipModels,
    [switch]$DownloadSamples,
    [switch]$NonInteractive,
    [switch]$ForceFrontendInstall
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$VenvDir = Join-Path $ProjectRoot ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
$FrontendDir = Join-Path $ProjectRoot "frontend"
$ReqFile = Join-Path $ProjectRoot "backend\requirements.txt"
$ModelsDir = Join-Path $ProjectRoot "models"
$DataDir = Join-Path $ProjectRoot "data"

function Write-Step([string]$Msg) {
    Write-Host ""
    Write-Host "==> $Msg" -ForegroundColor Cyan
}

function Test-CommandExists([string]$Name) {
    return $null -ne (Get-Command $Name -ErrorAction SilentlyContinue)
}

function Get-Python311Launcher {
    # Prefer Python 3.11 without touching system Python
    if (Test-CommandExists "py") {
        $ver = & py -3.11 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>$null
        if ($LASTEXITCODE -eq 0 -and $ver -eq "3.11") {
            return @{ Exe = "py"; Args = @("-3.11") }
        }
    }
    foreach ($candidate in @("python3.11", "python")) {
        if (Test-CommandExists $candidate) {
            $ver = & $candidate -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>$null
            if ($LASTEXITCODE -eq 0 -and $ver -eq "3.11") {
                return @{ Exe = $candidate; Args = @() }
            }
        }
    }
    return $null
}

Write-Host "==============================================" -ForegroundColor Cyan
Write-Host "  BlindGuard - Automated First-Time Setup" -ForegroundColor White
Write-Host "  Research prototype only (not safety-certified)" -ForegroundColor DarkGray
Write-Host "==============================================" -ForegroundColor Cyan
Write-Host "Project directory: $ProjectRoot" -ForegroundColor DarkGray

# 1. Check disk space
Write-Step "Checking available disk space"
try {
    $rootDrive = (Get-Item -LiteralPath $ProjectRoot).PSDrive.Name
    $di = [System.IO.DriveInfo]::new("${rootDrive}:\")
    $freeGb = [math]::Round($di.AvailableFreeSpace / 1GB, 2)
    if ($freeGb -gt 0) {
        Write-Host "[OK] Drive ${rootDrive}: has ${freeGb} GiB free." -ForegroundColor Green
        if ($freeGb -lt 3.0) {
            Write-Host "[WARN] Less than 3 GiB free. CPU setup needs ~3 GiB; CUDA GPU setup needs ~7-8 GiB." -ForegroundColor Yellow
        }
    } else {
        Write-Host "[INFO] Free disk space check unavailable in this environment. Continuing." -ForegroundColor DarkGray
    }
} catch {
    Write-Host "[INFO] Could not verify free disk space automatically. Continuing." -ForegroundColor DarkGray
}

# 2. Detect existing .venv or compatible Python 3.11
Write-Step "Checking Python 3.11"
if (Test-Path -LiteralPath $VenvPython) {
    $venvVer = & $VenvPython -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}')" 2>$null
    Write-Host "[OK] Existing virtual environment detected: Python $venvVer" -ForegroundColor Green
} else {
    $pyLauncher = Get-Python311Launcher
    if ($null -eq $pyLauncher) {
        Write-Host "[ERROR] Python 3.11 was not found on this machine." -ForegroundColor Red
        Write-Host "        BlindGuard uses Python 3.11 for best PyTorch/OpenCV compatibility." -ForegroundColor Yellow
        Write-Host "        Download Python 3.11: https://www.python.org/downloads/release/python-3119/" -ForegroundColor White
        Write-Host "        During install, check 'Add python.exe to PATH' and restart this script." -ForegroundColor Yellow
        exit 1
    }
    Write-Host "-> Creating isolated virtual environment (.venv) ..." -ForegroundColor Cyan
    $createArgs = @() + $pyLauncher.Args + @("-m", "venv", $VenvDir)
    & $pyLauncher.Exe @createArgs
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $VenvPython)) {
        Write-Host "[ERROR] Failed to create Python virtual environment at '$VenvDir'." -ForegroundColor Red
        exit 1
    }
    Write-Host "[OK] Created .venv" -ForegroundColor Green
}

# 3. Check Node.js & npm
Write-Step "Checking Node.js and npm"
if (-not (Test-CommandExists "node") -or -not (Test-CommandExists "npm")) {
    Write-Host "[ERROR] Node.js / npm not found." -ForegroundColor Red
    Write-Host "        Vite 8 requires Node.js >=20.19.0 or >=22.12.0 (Node.js 24.x recommended)." -ForegroundColor Yellow
    Write-Host "        Download Node.js: https://nodejs.org/" -ForegroundColor White
    exit 1
}
$nodeVer = (& node --version).Trim()
$nodeOk = (& node -e "const p=process.versions.node.split('.').map(Number); console.log((p[0]===20&&p[1]>=19)||(p[0]===22&&p[1]>=12)||p[0]>=23?'ok':'old')").Trim()
if ($nodeOk -ne "ok") {
    Write-Host "[ERROR] Detected Node.js $nodeVer, which is too old for Vite 8." -ForegroundColor Red
    Write-Host "        Install Node.js 24.x (or 22.12+ / 20.19+) from https://nodejs.org/" -ForegroundColor White
    exit 1
}
Write-Host "[OK] Node.js $nodeVer detected." -ForegroundColor Green

# 4. Determine CPU vs NVIDIA GPU mode (never forces CUDA)
Write-Step "Detecting compute device mode ($Mode)"
$hasNvidia = Test-CommandExists "nvidia-smi"
$gpuName = ""
if ($hasNvidia) {
    $gpuName = (& nvidia-smi --query-gpu=name --format=csv,noheader 2>$null | Select-Object -First 1)
    if ($LASTEXITCODE -ne 0) { $hasNvidia = $false }
}

$selectedMode = $Mode
if ($selectedMode -eq "auto") {
    if ($hasNvidia) {
        Write-Host "[INFO] NVIDIA GPU detected: $gpuName" -ForegroundColor Green
        if (-not $NonInteractive) {
            Write-Host "Choose PyTorch build:" -ForegroundColor White
            Write-Host "  [1] NVIDIA GPU (CUDA 13.0 - larger download, faster inference)"
            Write-Host "  [2] CPU-only (smaller download, works everywhere)"
            $choice = Read-Host "Enter 1 or 2 [default: 1]"
            $selectedMode = if ($choice -eq "2") { "cpu" } else { "gpu" }
        } else {
            $selectedMode = "gpu"
        }
    } else {
        Write-Host "[INFO] No NVIDIA GPU detected. Selecting CPU-only mode." -ForegroundColor Yellow
        $selectedMode = "cpu"
    }
}
Write-Host "[OK] Selected install mode: $selectedMode" -ForegroundColor Green

# 5. Single-pass package probe via importlib.util.find_spec (instant, no slow imports)
$probeOut = & $VenvPython -c "import importlib.util as u; t=bool(u.find_spec('torch') and u.find_spec('torchvision')); r=all(bool(u.find_spec(m)) for m in ('fastapi','uvicorn','sqlalchemy','cv2','ultralytics','imageio_ffmpeg','scipy','numpy','pytest','httpx')); print(f'{int(t)},{int(r)}')" 2>$null
$torchInstalled = ($probeOut -match "^1,")
$reqsInstalled = ($probeOut -match ",1$")

if (-not $torchInstalled -or -not $reqsInstalled -or (-not $SkipModels -and -not (Test-Path -LiteralPath (Join-Path $ModelsDir "yolo11s.pt"))) -or -not (Test-Path -LiteralPath (Join-Path $FrontendDir "node_modules"))) {
    Write-Step "Checking internet connectivity (needed for missing downloads)"
    try {
        $null = Invoke-WebRequest -Uri "https://pypi.org/simple/" -Method Head -TimeoutSec 5 -UseBasicParsing -ErrorAction Stop
        Write-Host "[OK] Internet connectivity verified." -ForegroundColor Green
    } catch {
        Write-Host "[WARN] Could not reach PyPI directly (offline or proxy). Existing cached packages may still work." -ForegroundColor Yellow
    }
}

# 6. Install PyTorch ONLY if missing (never reinstall working RTX 3050 environment!)
Write-Step "Checking Python backend and AI dependencies"
if ($torchInstalled) {
    Write-Host "[SKIP] PyTorch and torchvision already installed." -ForegroundColor Green
} else {
    & $VenvPython -m pip install --upgrade pip
    if ($selectedMode -eq "gpu") {
        Write-Host "-> Installing PyTorch with CUDA 13.0 support ..." -ForegroundColor Cyan
        & $VenvPython -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu130
    } else {
        Write-Host "-> Installing lightweight CPU-only PyTorch ..." -ForegroundColor Cyan
        & $VenvPython -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
    }
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERROR] PyTorch installation failed. Check internet connection or retry with CPU mode: Setup-BlindGuard.bat -Mode cpu" -ForegroundColor Red
        exit 1
    }
}

if ($reqsInstalled) {
    Write-Host "[SKIP] Backend and computer vision packages already installed." -ForegroundColor Green
} else {
    Write-Host "-> Installing packages from backend/requirements.txt ..." -ForegroundColor Cyan
    & $VenvPython -m pip install -r $ReqFile
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERROR] Failed installing backend/requirements.txt." -ForegroundColor Red
        exit 1
    }
}

# 7. Install frontend dependencies with npm ci
Write-Step "Checking frontend dependencies"
if ((Test-Path -LiteralPath (Join-Path $FrontendDir "node_modules")) -and -not $ForceFrontendInstall) {
    Write-Host "[SKIP] frontend/node_modules already exists." -ForegroundColor Green
} else {
    Push-Location -LiteralPath $FrontendDir
    try {
        Write-Host "-> Running npm ci (reproducible lockfile install) ..." -ForegroundColor Cyan
        & npm ci
        if ($LASTEXITCODE -ne 0) {
            Write-Host "[ERROR] npm ci failed. Check Node.js version (24.x recommended) and network connection." -ForegroundColor Red
            exit 1
        }
    } finally {
        Pop-Location
    }
}

# 8. Create required directories
Write-Step "Ensuring required project directories exist"
foreach ($sub in @("samples", "uploads", "processed", "events", "calibrations")) {
    New-Item -ItemType Directory -Path (Join-Path $DataDir $sub) -Force | Out-Null
}
New-Item -ItemType Directory -Path $ModelsDir -Force | Out-Null
Write-Host "[OK] Local data/ and models/ directories ready." -ForegroundColor Green

# 9. Download YOLO11 model weights (idempotent)
if (-not $SkipModels) {
    Write-Step "Checking pretrained YOLO11 model weights"
    & $VenvPython (Join-Path $ProjectRoot "scripts\download_models.py") --models yolo11n yolo11s
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[WARN] Model download failed. You can still run Demo-BlindGuard.bat (simulation mode) or retry scripts/download_models.py later." -ForegroundColor Yellow
    }
} else {
    Write-Host "[SKIP] Model download skipped (--SkipModels)." -ForegroundColor DarkGray
}

# 10. Optional sample videos
$wantSamples = $DownloadSamples.IsPresent
if (-not $wantSamples -and -not $NonInteractive) {
    $ans = Read-Host "Download optional public sample traffic videos (~18 MiB)? [y/N]"
    if ($ans -match "^[Yy]") { $wantSamples = $true }
}
if ($wantSamples) {
    Write-Step "Downloading optional attributed sample videos"
    $samplesDir = Join-Path $DataDir "samples"
    $clip1 = Join-Path $samplesDir "traffic_freeway_pexels_2053100.mp4"
    $clip2 = Join-Path $samplesDir "street_person_bicycle_car_intel.mp4"
    if (-not (Test-Path -LiteralPath $clip1)) {
        try {
            Invoke-WebRequest -Uri "https://videos.pexels.com/video-files/2053100/2053100-sd_960_540_30fps.mp4" -OutFile $clip1 -UseBasicParsing
            Write-Host "[OK] Downloaded traffic_freeway_pexels_2053100.mp4" -ForegroundColor Green
        } catch {
            Write-Host "[WARN] Could not download Pexels sample video. See data/samples/SOURCES.md." -ForegroundColor Yellow
        }
    } else { Write-Host "[SKIP] traffic_freeway_pexels_2053100.mp4 already exists." -ForegroundColor Green }
    if (-not (Test-Path -LiteralPath $clip2)) {
        try {
            Invoke-WebRequest -Uri "https://raw.githubusercontent.com/intel-iot-devkit/sample-videos/master/person-bicycle-car-detection.mp4" -OutFile $clip2 -UseBasicParsing
            Write-Host "[OK] Downloaded street_person_bicycle_car_intel.mp4" -ForegroundColor Green
        } catch {
            Write-Host "[WARN] Could not download Intel sample video. See data/samples/SOURCES.md." -ForegroundColor Yellow
        }
    } else { Write-Host "[SKIP] street_person_bicycle_car_intel.mp4 already exists." -ForegroundColor Green }
}

# 11. Initialize local SQLite database & run diagnostics
Write-Step "Initializing SQLite database and verifying runtime"
Push-Location -LiteralPath $ProjectRoot
try {
    & $VenvPython -c "from backend.app.database.initialization import init_database; from backend.app.core.device import get_runtime_device_info; init_database(); d=get_runtime_device_info(); print('DB=OK | Device=' + d.selected_device + ' | CUDA=' + str(d.cuda_available) + ' | PyTorch=' + str(d.pytorch_version) + ' | OpenCV=' + str(d.opencv_version))"
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERROR] Runtime diagnostics or database initialization failed." -ForegroundColor Red
        exit 1
    }
} finally {
    Pop-Location
}

Write-Host ""
Write-Host "==============================================" -ForegroundColor Green
Write-Host "  BlindGuard setup complete!" -ForegroundColor Green
Write-Host "  Next: Double-click Start-BlindGuard.bat" -ForegroundColor White
Write-Host "  Demo: Double-click Demo-BlindGuard.bat" -ForegroundColor White
Write-Host "==============================================" -ForegroundColor Green
