@echo off
REM Single-file starter for Loan System (backend + frontend)
SETLOCAL ENABLEDELAYEDEXPANSION

SET ROOT=%~dp0
SET BACKEND=%ROOT%backend
SET FRONTEND=%ROOT%frontend

echo Starting Loan System...

where python >nul 2>&1
IF %ERRORLEVEL% NEQ 0 (
  echo Python not found on PATH. Please install Python 3 and try again.
  pause
  exit /b 1
)

IF NOT EXIST "%BACKEND%\.venv\Scripts\python.exe" (
  echo Creating Python virtualenv...
  python -m venv "%BACKEND%\.venv"
)

echo Installing backend Python requirements...
"%BACKEND%\.venv\Scripts\python.exe" -m pip install --upgrade pip >nul 2>&1
"%BACKEND%\.venv\Scripts\python.exe" -m pip install -r "%BACKEND%\requirements.txt"

echo Running Django migrations...
"%BACKEND%\.venv\Scripts\python.exe" "%BACKEND%\manage.py" migrate

echo Ensuring admin user exists (admin/adminpass)...
"%BACKEND%\.venv\Scripts\python.exe" "%BACKEND%\create_admin.py"

where npm >nul 2>&1
IF %ERRORLEVEL% NEQ 0 (
  echo npm not found on PATH. Frontend will not be started automatically.
) ELSE (
  echo Installing frontend npm packages (if needed)...
  IF NOT EXIST "%FRONTEND%\node_modules" (
    pushd "%FRONTEND%"
    npm install
    popd
  )
)

echo Starting Loan System silently...
call "%~dp0run-loan-system.bat"
echo Opening browser to http://localhost:3000 ...
start "" "http://localhost:3000"
echo Done. Backend log: %BACKEND%logs\backend.log
echo Frontend log: %FRONTEND%logs\frontend.log
ENDLOCAL
