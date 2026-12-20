<#
.SYNOPSIS
    Stops ONLY the backend and frontend processes launched by scripts/start-blindguard.ps1.
    Never kills unrelated Python or Node processes.
#>
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$PidFile = Join-Path $ProjectRoot "data\.blindguard_pids.json"

if (-not (Test-Path $PidFile)) {
    Write-Host "No active BlindGuard PID file found ($PidFile). Nothing to stop." -ForegroundColor Yellow
    exit 0
}

$state = Get-Content -Path $PidFile -Raw | ConvertFrom-Json

function Stop-TrackedPid([object]$TargetPid, [string]$Label) {
    if ($null -eq $TargetPid) {
        return
    }
    $pidInt = [int]$TargetPid
    $proc = Get-Process -Id $pidInt -ErrorAction SilentlyContinue
    if ($null -eq $proc) {
        Write-Host "[INFO] $Label (PID $pidInt) is already stopped." -ForegroundColor DarkGray
        return
    }
    # Kill process tree cleanly without hanging on inherited stdout pipes
    Start-Process -FilePath "taskkill.exe" -ArgumentList @("/PID", "$pidInt", "/T", "/F") -NoNewWindow -Wait | Out-Null
    Write-Host "[STOPPED] $Label (PID $pidInt)." -ForegroundColor Green
}

Stop-TrackedPid -TargetPid $state.frontend_pid -Label "BlindGuard Frontend"
Stop-TrackedPid -TargetPid $state.backend_pid -Label "BlindGuard Backend"

Remove-Item -Path $PidFile -Force -ErrorAction SilentlyContinue
Write-Host "BlindGuard shutdown complete." -ForegroundColor Cyan
