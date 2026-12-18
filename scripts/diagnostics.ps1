<#
.SYNOPSIS
    Runs BlindGuard environment diagnostics (Python, Node, Git, NVIDIA GPU, PyTorch CUDA, OpenCV).
#>
$ErrorActionPreference = "Continue"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"

Write-Host "=== BlindGuard Environment Diagnostics ===" -ForegroundColor Cyan
Write-Host "Project Root: $ProjectRoot"
Write-Host ""

Write-Host "--- System Tools ---" -ForegroundColor Yellow
Write-Host -NoNewline "Git: "; git --version 2>&1
Write-Host -NoNewline "Node.js: "; node --version 2>&1
Write-Host -NoNewline "npm: "; npm --version 2>&1
Write-Host ""

Write-Host "--- NVIDIA GPU ---" -ForegroundColor Yellow
if (Get-Command nvidia-smi -ErrorAction SilentlyContinue) {
    nvidia-smi --query-gpu=name,driver_version,memory.total,memory.free --format=csv
} else {
    Write-Host "nvidia-smi not found (CPU fallback will be used)."
}
Write-Host ""

Write-Host "--- Python Virtual Environment ---" -ForegroundColor Yellow
if (-not (Test-Path $VenvPython)) {
    Write-Error "Virtual environment not found at '$VenvPython'."
    exit 1
}

Push-Location $ProjectRoot
try {
    & $VenvPython -c @"
import platform, json
report = {'python': platform.python_version(), 'platform': platform.platform()}
for mod_name in ['torch', 'torchvision', 'cv2', 'ultralytics', 'numpy', 'scipy', 'fastapi', 'uvicorn', 'pydantic', 'sqlalchemy']:
    try:
        mod = __import__(mod_name)
        report[mod_name] = getattr(mod, '__version__', 'installed')
    except Exception as exc:
        report[mod_name] = f'ERROR: {exc}'

try:
    import torch
    cuda_ok = bool(torch.cuda.is_available() and torch.cuda.device_count() > 0)
    report['cuda_available'] = cuda_ok
    report['torch_cuda_build'] = torch.version.cuda
    if cuda_ok:
        props = torch.cuda.get_device_properties(0)
        report['gpu_name'] = props.name
        report['gpu_vram_mb'] = int(props.total_memory // (1024 * 1024))
        x = torch.tensor([1.0, 2.0, 3.0], device='cuda:0')
        report['tensor_smoke_test'] = f'PASS (cuda:0 sum={float((x * 2).sum().item())})'
    else:
        x = torch.tensor([1.0, 2.0, 3.0], device='cpu')
        report['tensor_smoke_test'] = f'PASS (cpu sum={float((x * 2).sum().item())})'
except Exception as exc:
    report['cuda_available'] = False
    report['tensor_smoke_test'] = f'FAIL: {exc}'

print(json.dumps(report, indent=2))
"@
}
finally {
    Pop-Location
}
