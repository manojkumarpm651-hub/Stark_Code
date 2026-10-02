# Rebuild the ML environment from scratch.
#   powershell -ExecutionPolicy Bypass -File Dependencies\install.ps1
# Add -Lock to install exact pinned versions instead of the layered ranges.
# Add -Fresh to delete and recreate the virtualenv rather than install into the existing one.
#
# -Fresh matters after dependencies are removed: `pip uninstall` does not remove a package's
# own dependencies, and it can leave an empty directory behind that Python still imports as a
# namespace package. Removing the layers in October 2026 left exactly that -- an importable
# but empty `torch` -- so a prune should be followed by a fresh build, not an uninstall alone.
param([switch]$Lock, [switch]$Fresh)

$ErrorActionPreference = 'Stop'
$root   = Split-Path -Parent $PSScriptRoot
$deps   = Join-Path $root 'Dependencies'
$venv   = Join-Path $deps '.venv'
$python = Join-Path $venv 'Scripts\python.exe'

if ($Fresh -and (Test-Path $venv)) {
    Write-Host '==> Removing the existing virtualenv' -ForegroundColor Cyan
    Remove-Item -Recurse -Force $venv
}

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
    Write-Host '==> Installing layers' -ForegroundColor Cyan
    & $python -m pip install -r (Join-Path $deps 'requirements.txt')
}

Write-Host '==> Installing the project (editable)' -ForegroundColor Cyan
& $python -m pip install -e (Join-Path $root 'Project Shironeko')

Write-Host '==> Verifying' -ForegroundColor Cyan
& $python (Join-Path $deps 'verify_install.py')
if ($LASTEXITCODE -ne 0) { throw 'Verification failed.' }
Write-Host 'Environment ready.' -ForegroundColor Green
