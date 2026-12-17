@echo off
REM Run Loan System silently in background without opening windows or browser.
SETLOCAL ENABLEDELAYEDEXPANSION

SET ROOT=%~dp0
SET BACKEND=%ROOT%backend
SET FRONTEND=%ROOT%frontend

echo Starting Loan System...

where python >nul 2>&1
IF %ERRORLEVEL% NEQ 0 (
  echo ERROR: Python not found on PATH. Install Python 3 and retry.
  pause
  exit /b 1
)

IF NOT EXIST "%BACKEND%\.venv\Scripts\python.exe" (
  echo Creating Python virtualenv...
  python -m venv "%BACKEND%\.venv"
)

IF NOT EXIST "%BACKEND%\.venv\Scripts\python.exe" (
  echo ERROR: Virtualenv creation failed.
  pause
  exit /b 1
)

echo Installing backend requirements...
"%BACKEND%\.venv\Scripts\python.exe" -m pip install --upgrade pip >nul 2>&1
"%BACKEND%\.venv\Scripts\python.exe" -m pip install -r "%BACKEND%\requirements.txt" >nul 2>&1

echo Running migrations...
"%BACKEND%\.venv\Scripts\python.exe" "%BACKEND%\manage.py" migrate >nul 2>&1

echo Ensuring admin user exists...
"%BACKEND%\.venv\Scripts\python.exe" "%BACKEND%\create_admin.py" >nul 2>&1

where npm >nul 2>&1
IF %ERRORLEVEL% NEQ 0 (
  echo npm not found on PATH. Frontend will not be started.
) ELSE (
  IF NOT EXIST "%FRONTEND%\node_modules" (
    echo Installing frontend packages...
    pushd "%FRONTEND%"
    npm install --no-audit --no-fund >nul 2>&1
    popd
  )
)

mkdir "%BACKEND%\logs" 2>nul
mkdir "%FRONTEND%\logs" 2>nul

echo Starting backend server in background...
start "" /B cmd /c "cd /d "%BACKEND%" && .venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000 > "%BACKEND%\logs\backend.log" 2>&1"

where npm >nul 2>&1
IF %ERRORLEVEL% EQU 0 (
  echo Starting frontend server in background...
  start "" /B cmd /c "cd /d "%FRONTEND%" && npm start > "%FRONTEND%\logs\frontend.log" 2>&1"
) ELSE (
  echo Frontend not started; logs will only be available if frontend is started manually.
)

echo Loan System started in background.
echo Backend log: %BACKEND%logs\backend.log
echo Frontend log: %FRONTEND%logs\frontend.log

ENDLOCAL