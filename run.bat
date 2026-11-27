@echo off
title AutoTicket AI Platform
cd /d "%~dp0"
echo ======================================================================
echo    Starting AutoTicket AI - Customer Support & Ticket Management
echo ======================================================================
echo.
echo Opening browser in 3 seconds...
start "" http://localhost:8000
echo.
if exist .venv\Scripts\python.exe (
    call .venv\Scripts\python.exe run.py
) else if exist venv\Scripts\python.exe (
    call venv\Scripts\python.exe run.py
) else (
    python run.py
)
pause
