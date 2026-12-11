# VIT Pune placement-cell demo: simulated reports + one server for the API and website.
# Every seeded report is SIMULATED (fictional senders, .example domains, made-up UPI IDs and
# phone number). The site labels them "simulated demo data" wherever they appear.
# Usage: powershell -ExecutionPolicy Bypass -File run_demo.ps1   (cmd equivalent: run_demo.bat)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$url = 'http://127.0.0.1:8000'
if (-not (Test-Path $python)) {
    throw "Python virtual environment not found at .venv\Scripts\python.exe. Create it with: python -m venv .venv; .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt"
}
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    throw 'npm was not found on PATH. Install Node.js 20+ from https://nodejs.org and reopen the terminal.'
}

# --- Demo environment (this process only) ---------------------------------------
$env:DEMO_MODE = '1'
$env:DATABASE_URL = 'sqlite:///./data/demo/demo.sqlite3'
$env:RATE_LIMIT = '100/minute'
$env:INDICATOR_KEY_VERSION = '1'
$env:ALLOWED_ORIGINS = $url
New-Item -ItemType Directory -Force 'data\demo' | Out-Null
$pepperFile = 'data\demo\indicator_pepper.txt'
if (-not (Test-Path $pepperFile)) {
    $bytes = New-Object byte[] 32
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    Set-Content -Path $pepperFile -Value (($bytes | ForEach-Object { $_.ToString('x2') }) -join '') -Encoding ascii
}
$env:INDICATOR_PEPPER = (Get-Content $pepperFile -TotalCount 1).Trim()

# --- Fictional company register (test fixture companies; idempotent) -------------
Write-Host '[run_demo] Loading the fictional company register...'
& $python scripts\load_mca_master.py tests\fixtures\offers\company_registry.csv --db data\demo_registry.sqlite3
if ($LASTEXITCODE -ne 0) { throw 'Loading the fictional company register failed.' }
$env:MCA_DB_PATH = 'data\demo_registry.sqlite3'

# --- Simulated VIT Pune reports and checks (idempotent) --------------------------
Write-Host '[run_demo] Seeding simulated VIT Pune reports...'
& $python scripts\seed_demo_reports.py
if ($LASTEXITCODE -ne 0) { throw 'Seeding simulated reports failed.' }

# --- Frontend build (only when missing) ----------------------------------------
if (-not (Test-Path 'frontend\dist\index.html')) {
    if (-not (Test-Path 'frontend\node_modules')) {
        Write-Host '[run_demo] Installing frontend dependencies...'
        npm --prefix frontend ci
        if ($LASTEXITCODE -ne 0) { throw 'npm ci failed.' }
    }
    Write-Host '[run_demo] Building the frontend...'
    $env:VITE_API_URL = ''
    npm --prefix frontend run build
    if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
}

# --- One server: API + frontend/dist ---------------------------------------------
Write-Host ''
Write-Host "[run_demo] Demo running at $url   (press Ctrl+C to stop)"
Write-Host "[run_demo] Placement cell page: $url/placement-cell"
Write-Host ''
& $python scripts\run_demo_server.py --host 127.0.0.1 --port 8000
