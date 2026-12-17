<#
Start backend and frontend and stream logs to this terminal.

Run:
  Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
  .\start-system-foreground.ps1

Requirements: Python and Node/npm on PATH.
#>

Write-Host "Starting Loan System (foreground log streaming)..."

$root = Split-Path -Parent $MyInvocation.MyCommand.Definition
$backend = Join-Path $root 'backend'
$frontend = Join-Path $root 'frontend'

function Ensure-PythonVenv {
    param($backend)
    $py = Get-Command python -ErrorAction SilentlyContinue
    if (-not $py) { $py = Get-Command py -ErrorAction SilentlyContinue }
    if (-not $py) { throw "Python not found on PATH" }

    $venvPython = Join-Path $backend '.venv\Scripts\python.exe'
    if (-not (Test-Path $venvPython)) {
        Write-Host "Creating virtualenv..."
        & $py.Source $py.Name -ArgumentList '-m','venv',$backend + '\.venv'
    }
    return Join-Path $backend '.venv\Scripts\python.exe'
}

try {
    $pythonExe = Ensure-PythonVenv -backend $backend
} catch {
    Write-Error $_.Exception.Message
    exit 1
}

Write-Host "Installing backend requirements (may take a moment)..."
& $pythonExe -m pip install --upgrade pip | Out-Null
& $pythonExe -m pip install -r (Join-Path $backend 'requirements.txt') | Out-Null

Write-Host "Applying migrations..."
& $pythonExe (Join-Path $backend 'manage.py') migrate | Out-Null

Write-Host "Creating admin if missing..."
& $pythonExe (Join-Path $backend 'create_admin.py') | Out-Null

# Frontend install
$npm = Get-Command npm -ErrorAction SilentlyContinue
if ($npm) {
    if (-not (Test-Path (Join-Path $frontend 'node_modules'))) {
        Write-Host "Installing frontend npm packages..."
        Push-Location $frontend
        npm install | Out-Null
        Pop-Location
    }
} else {
    Write-Warning "npm not found on PATH; frontend not installed/launched."
}

# Ensure logs
New-Item -ItemType Directory -Force -Path (Join-Path $backend 'logs') | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $frontend 'logs') | Out-Null

$backendLog = Join-Path $backend 'logs\backend.log'
$frontendLog = Join-Path $frontend 'logs\frontend.log'

Write-Host "Starting backend and frontend processes..."

# Start backend process
$backendProc = Start-Process -FilePath $pythonExe -ArgumentList "manage.py runserver 0.0.0.0:8000" -WorkingDirectory $backend -RedirectStandardOutput $backendLog -RedirectStandardError $backendLog -PassThru

# Start frontend if npm available
if ($npm) {
    $node = $npm.Source -replace 'npm.exe','node.exe'
    if (-not (Test-Path $node)) { $node = 'node' }
    # Use npm start to preserve create-react-app behaviour
    $frontendCmd = "$env:COMSPEC /c npm start"
    $frontendProc = Start-Process -FilePath $env:COMSPEC -ArgumentList '/c','npm start' -WorkingDirectory $frontend -RedirectStandardOutput $frontendLog -RedirectStandardError $frontendLog -PassThru
} else {
    $frontendProc = $null
}

Write-Host "Streaming logs. Press Ctrl+C to stop and terminate child processes."

# Start background jobs to tail logs and prefix lines
$bJob = Start-Job -ScriptBlock { param($log) Get-Content $log -Wait | ForEach-Object { Write-Host "[BACKEND] $_" } } -ArgumentList $backendLog
$fJob = $null
if ($frontendProc) { $fJob = Start-Job -ScriptBlock { param($log) Get-Content $log -Wait | ForEach-Object { Write-Host "[FRONTEND] $_" } } -ArgumentList $frontendLog }

try {
    while ($true) { Start-Sleep -Seconds 1 }
} catch {
    Write-Host "Stopping..."
}

Write-Host "Cleaning up processes..."
if ($backendProc -and -not $backendProc.HasExited) { $backendProc.Kill() }
if ($frontendProc -and -not $frontendProc.HasExited) { $frontendProc.Kill() }

Get-Job | Stop-Job -Force | Out-Null
Get-Job | Remove-Job | Out-Null

Write-Host "Done."
