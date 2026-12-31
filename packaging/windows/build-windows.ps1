$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Set-Location $RepoRoot

if (Get-Command py -ErrorAction SilentlyContinue) {
    $PyCmd = @("py", "-3")
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    $PyCmd = @("python")
} else {
    Write-Error "Python was not found. Install Python 3.11+ from python.org or 'winget install Python.Python.3.12'."
}

if (-not (Test-Path ".venv")) {
    Write-Host "1. Creating virtual environment (.venv)..."
    if ($PyCmd.Length -gt 1) {
        & $PyCmd[0] $PyCmd[1] -m venv .venv
    } else {
        & $PyCmd[0] -m venv .venv
    }
}

$VenvPy = Join-Path $RepoRoot ".venv\Scripts\python.exe"
Write-Host "2. Installing backend, desktop, and PyInstaller..."
& $VenvPy -m pip install --upgrade pip
& $VenvPy -m pip install ./backend ./desktop pyinstaller

Write-Host "3. Building portable bundle with PyInstaller..."
& (Join-Path $RepoRoot ".venv\Scripts\pyinstaller.exe") packaging/lattice.spec

$Version = (Select-String -Path "desktop/pyproject.toml" -Pattern '^version\s*=\s*"([^"]+)"' | Select-Object -First 1).Matches.Groups[1].Value
$Iscc = Get-Command iscc -ErrorAction SilentlyContinue
if (-not $Iscc) {
    $DefaultIscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
    if (Test-Path $DefaultIscc) {
        $Iscc = $DefaultIscc
    }
} else {
    $Iscc = $Iscc.Source
}

if ($Iscc) {
    Write-Host "4. Building Windows installer (lattice-windows-x64-setup.exe)..."
    & $Iscc "/DMyAppVersion=$Version" packaging/windows/lattice.iss
} else {
    Write-Host "4. Inno Setup (iscc) not found; skipping .exe installer. Portable bundle is in dist\lattice\"
}
