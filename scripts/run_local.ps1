$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not (Test-Path '.env')) { Copy-Item '.env.example' '.env' }
if (-not (Test-Path '.venv\Scripts\python.exe')) { py -3.11 -m venv .venv }
$python = Join-Path $root '.venv\Scripts\python.exe'
& $python -m pip install -r requirements.txt
Push-Location frontend
try {
    if (-not (Test-Path 'node_modules')) { npm ci }
} finally { Pop-Location }

Get-Content '.env' | ForEach-Object {
    $line = $_.Trim()
    if ($line -and -not $line.StartsWith('#') -and $line.Contains('=')) {
        $parts = $line.Split('=', 2)
        [Environment]::SetEnvironmentVariable($parts[0].Trim(), $parts[1].Trim().Trim([char[]]@('"', "'")), 'Process')
    }
}
& $python -m alembic upgrade head
& $python -m alembic check
& $python scripts/seed_demo.py
$api = Start-Process -FilePath $python -ArgumentList '-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8000','--no-access-log' -WorkingDirectory $root -WindowStyle Hidden -PassThru
try {
    $ready = $false
    for ($attempt = 0; $attempt -lt 40; $attempt++) {
        try { Invoke-RestMethod 'http://127.0.0.1:8000/health' -TimeoutSec 1 | Out-Null; $ready = $true; break }
        catch { Start-Sleep -Milliseconds 500 }
    }
    if (-not $ready) { throw 'Backend did not become ready at http://127.0.0.1:8000/health' }
} catch {
    Stop-Process -Id $api.Id -Force -ErrorAction SilentlyContinue
    throw
}
Write-Host "Backend started (process $($api.Id)); demo files are in data/demo. Frontend is in this window. Press Ctrl+C to stop the frontend."
Start-Process 'http://localhost:5173'
Push-Location frontend
try { npm run dev } finally { Pop-Location }
