<#
Start script for the Loan System (Windows PowerShell).

What it does:
- Creates a Python virtualenv for the backend (if missing)
- Installs backend Python requirements
- Runs Django migrations and creates a default superuser (admin/adminpass)
- Installs frontend NPM packages (if needed)
- Opens two PowerShell windows: one running Django dev server, one running React dev server

Requirements:
- Python (3.8+) on PATH
- Node.js and npm on PATH
- PowerShell execution policy allows running scripts (to run: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force`)

Run from the repository root (double-click or run in PowerShell):
.\start-system.ps1
#>

Write-Host "Starting Loan System bootstrap..."

$root = Split-Path -Parent $MyInvocation.MyCommand.Definition
Write-Host "Root: $root"

# Check Python
$pyCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pyCmd) { $pyCmd = Get-Command py -ErrorAction SilentlyContinue }
if (-not $pyCmd) {
    Write-Error "Python not found on PATH. Install Python 3 and retry."
    exit 1
}

# Backend venv path
$venvPython = Join-Path $root "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    Write-Host "Creating Python virtualenv..."
    & $pyCmd.Source $pyCmd.Name -ArgumentList "-m", "venv", "$root\backend\.venv"
}

if (-not (Test-Path $venvPython)) {
    Write-Error "Failed to create virtualenv. Ensure Python is installed."
    exit 1
}

Write-Host "Installing backend Python requirements..."
& $venvPython -m pip install --upgrade pip
& $venvPython -m pip install -r (Join-Path $root 'backend\requirements.txt')

Write-Host "Running Django migrations..."
& $venvPython (Join-Path $root 'backend\manage.py') migrate

Write-Host "Creating default admin user if it doesn't exist (admin/adminpass)..."
& $venvPython (Join-Path $root 'backend\manage.py') shell -c "from django.contrib.auth.models import User;\
u = User.objects.filter(username='admin').first();\
\
import sys;\
print('admin exists' if u else 'creating admin');\
\
if not u:\
    User.objects.create_superuser('admin','admin@example.com','adminpass')"

# Frontend: ensure npm available
$npm = Get-Command npm -ErrorAction SilentlyContinue
if (-not $npm) {
    Write-Warning "npm not found on PATH. Frontend will not be started. Install Node.js and npm to run frontend."
} else {
    if (-not (Test-Path (Join-Path $root 'frontend\node_modules'))) {
        Write-Host "Installing frontend npm packages (this may take a while)..."
        Push-Location (Join-Path $root 'frontend')
        npm install
        Pop-Location
    }
}

Write-Host "Starting backend and frontend as background jobs (no windows will be opened)..."

# Start backend as a background job
$backendJob = Start-Job -ScriptBlock {
    param($root)
    Set-Location (Join-Path $root 'backend')
    & .\.venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000 > logs\\backend.log 2>&1
} -ArgumentList $root

if ($npm) {
    $frontendJob = Start-Job -ScriptBlock {
        param($root)
        Set-Location (Join-Path $root 'frontend')
        npm start > logs\\frontend.log 2>&1
    } -ArgumentList $root
} else {
    Write-Warning "Skipping frontend start because npm was not found. Start it manually in $root/frontend"
}

Write-Host "Bootstrap complete. Servers started as background jobs. Logs: backend\logs\backend.log  frontend\logs\frontend.log"
