# AutoTicket AI - One-Click PowerShell Runner
Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host "🚀 Launching AutoTicket AI Platform" -ForegroundColor Green
Write-Host "=================================================================" -ForegroundColor Cyan

$VenvPython = ".\.venv\Scripts\python.exe"

if (-Not (Test-Path $VenvPython)) {
    Write-Host "Virtual environment not detected. Creating .venv..." -ForegroundColor Yellow
    python -m venv .venv
    .\.venv\Scripts\pip install --upgrade pip
    .\.venv\Scripts\pip install -r requirements.txt
}

Write-Host "Ensuring database tables & demo seed data are initialized..." -ForegroundColor Cyan
& $VenvPython scripts\seed_data.py

Write-Host "`nServer ready! Open your browser at:" -ForegroundColor Green
Write-Host "👉 Dashboard:    http://localhost:8000" -ForegroundColor White
Write-Host "👉 Swagger Docs: http://localhost:8000/docs" -ForegroundColor White
Write-Host "👉 ReDoc:        http://localhost:8000/redoc" -ForegroundColor White

& $VenvPython run.py
