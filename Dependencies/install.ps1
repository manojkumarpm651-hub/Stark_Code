# Rebuild the ML environment from scratch.
#   powershell -ExecutionPolicy Bypass -File Dependencies\install.ps1
# Add -Lock to install exact pinned versions instead of the layered ranges.
param([switch]$Lock)

$ErrorActionPreference = 'Stop'
$root   = Split-Path -Parent $PSScriptRoot
$deps   = Join-Path $root 'Dependencies'
$venv   = Join-Path $deps '.venv'
$python = Join-Path $venv 'Scripts\python.exe'

if (-not (Test-Path $python)) {
    Write-Host '==> Creating virtualenv (Python 3.13)' -ForegroundColor Cyan
    & py -3.13 -m venv $venv
}

Write-Host '==> Upgrading pip' -ForegroundColor Cyan
& $python -m pip install --upgrade pip setuptools wheel

if ($Lock) {
    Write-Host '==> Installing pinned versions from lockfile' -ForegroundColor Cyan
    & $python -m pip install -r (Join-Path $deps 'requirements-lock.txt')
} else {
    # torch first, from the CPU index -- this machine has no NVIDIA GPU.
    Write-Host '==> Installing PyTorch (CPU)' -ForegroundColor Cyan
    & $python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu

    Write-Host '==> Installing remaining layers' -ForegroundColor Cyan
    & $python -m pip install -r (Join-Path $deps 'requirements.txt')
}

Write-Host '==> Verifying' -ForegroundColor Cyan
& $python (Join-Path $deps 'verify_install.py')
if ($LASTEXITCODE -ne 0) { throw 'Verification failed.' }
Write-Host 'Environment ready.' -ForegroundColor Green
