@echo off
rem VIT Pune placement-cell demo: simulated reports + one server for the API and website.
rem Every seeded report is SIMULATED (fictional senders, .example domains, made-up UPI IDs and
rem phone number). The site labels them "simulated demo data" wherever they appear.
rem PowerShell equivalent: run_demo.ps1
setlocal EnableExtensions
cd /d "%~dp0"

set "PY=%~dp0.venv\Scripts\python.exe"
set "URL=http://127.0.0.1:8000"

if not exist "%PY%" (
  echo [run_demo] ERROR: Python virtual environment not found at .venv\Scripts\python.exe
  echo [run_demo] Create it first:
  echo [run_demo]   python -m venv .venv
  echo [run_demo]   .venv\Scripts\python.exe -m pip install -r requirements-dev.txt
  exit /b 1
)
where npm >nul 2>nul
if errorlevel 1 (
  echo [run_demo] ERROR: npm was not found on PATH. Install Node.js 20+ from https://nodejs.org and reopen the terminal.
  exit /b 1
)

rem --- Demo environment -------------------------------------------------------
set "DEMO_MODE=1"
set "DATABASE_URL=sqlite:///./data/demo/demo.sqlite3"
set "RATE_LIMIT=100/minute"
set "LINK_CHECKS_PER_HOUR=500"
set "INDICATOR_KEY_VERSION=1"
set "ALLOWED_ORIGINS=%URL%"
if not exist "data\demo" mkdir "data\demo"
if not exist "data\demo\indicator_pepper.txt" (
  "%PY%" -c "import secrets; print(secrets.token_hex(32))" > "data\demo\indicator_pepper.txt"
)
set /p INDICATOR_PEPPER=<"data\demo\indicator_pepper.txt"
if not defined INDICATOR_PEPPER (
  echo [run_demo] ERROR: could not create the demo indicator pepper.
  exit /b 1
)

rem --- Fictional company register (test fixture companies; idempotent) ---------
echo [run_demo] Loading the fictional company register...
"%PY%" scripts\load_mca_master.py tests\fixtures\offers\company_registry.csv --db data\demo_registry.sqlite3
if errorlevel 1 ( echo [run_demo] ERROR: loading the fictional company register failed. & exit /b 1 )
set "MCA_DB_PATH=data\demo_registry.sqlite3"

rem --- Simulated VIT Pune reports and checks (idempotent) ----------------------
echo [run_demo] Seeding simulated VIT Pune reports...
"%PY%" scripts\seed_demo_reports.py
if errorlevel 1 ( echo [run_demo] ERROR: seeding simulated reports failed. & exit /b 1 )

rem --- Frontend demo build (every run; VITE_DEMO=1 adds the demo letters picker) -
if not exist "frontend\node_modules" (
  echo [run_demo] Installing frontend dependencies...
  call npm --prefix frontend ci
  if errorlevel 1 ( echo [run_demo] ERROR: npm ci failed. & exit /b 1 )
)
echo [run_demo] Building the frontend with the demo letters picker...
set "VITE_API_URL="
set "VITE_DEMO=1"
call npm --prefix frontend run build
if errorlevel 1 ( echo [run_demo] ERROR: frontend build failed. & exit /b 1 )

rem --- One server: API + frontend/dist ----------------------------------------
echo.
echo [run_demo] Demo running at %URL%   (press Ctrl+C to stop)
echo [run_demo] Placement cell page: %URL%/placement-cell
echo.
"%PY%" scripts\run_demo_server.py --host 127.0.0.1 --port 8000
endlocal
