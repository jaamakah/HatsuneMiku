
@echo off
setlocal
cd /d "%~dp0"

title HatsuneMiku - Launch

if not exist ".venv\Scripts\python.exe" (
    echo ERROR: Python environment was not found.
    echo Please run setup.bat first.
    pause
    exit /b 1
)

echo Starting HatsuneMiku...
echo.

".venv\Scripts\python.exe" main.py

if errorlevel 1 (
    echo.
    echo HatsuneMiku closed with an error.
    pause
)
