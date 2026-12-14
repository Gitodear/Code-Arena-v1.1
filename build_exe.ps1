# Build a standalone Windows executable (dist\CodeArena.exe) for itch.io / GitHub Releases
# Usage: .\build_exe.ps1

$ErrorActionPreference = "Stop"
$python = ".\venv\Scripts\python.exe"

Write-Host "Checking PyInstaller..." -ForegroundColor Cyan
& $python -m pip install --quiet pyinstaller

Write-Host "Building CodeArena.exe..." -ForegroundColor Cyan
& $python -m PyInstaller `
    --noconfirm `
    --onefile `
    --windowed `
    --name "CodeArena" `
    --add-data "assets;assets" `
    main.py

Write-Host "`nDone! Standalone executable created at: dist\CodeArena.exe" -ForegroundColor Green
