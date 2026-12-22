@echo off
cd /d "%~dp0"
title YouTube 4K Downloader PRO

where uv >nul 2>nul
if errorlevel 1 (
    echo O "uv" nao foi encontrado. Instale com: winget install astral-sh.uv
    pause
    exit /b 1
)

if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" "app.py"
) else (
    where uvw >nul 2>nul
    if errorlevel 1 (
        start "" uv run app.py
    ) else (
        start "" uvw run app.py
    )
)
