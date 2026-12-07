
@echo off
setlocal
cd /d "%~dp0"

title HatsuneMiku - Setup

echo ==============================================
echo       HatsuneMiku - Windows Setup
echo ==============================================
echo.

where py >nul 2>nul
if errorlevel 1 (
    echo ERROR: Python Launcher was not found.
    echo Install Python 3.11 or 3.12 from:
    echo https://www.python.org/downloads/
    echo Make sure Python Launcher is installed.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo Creating Python virtual environment...

    py -3.12 -m venv .venv
    if errorlevel 1 py -3.11 -m venv .venv
    if errorlevel 1 goto :error
)

call ".venv\Scripts\activate.bat"
if errorlevel 1 goto :error

echo.
echo [1/2] Updating pip...
python -m pip install --upgrade pip
if errorlevel 1 goto :error

echo.
echo [2/2] Installing project dependencies...
python -m pip install -r requirements.txt
if errorlevel 1 goto :error

echo.
echo ==============================================
echo SETUP COMPLETED SUCCESSFULLY
echo ==============================================
echo.
echo Open HatsuneMiku and enter your Gemini API key
echo through the application Settings.
echo.
pause
exit /b 0

:error
echo.
echo ==============================================
echo SETUP FAILED
echo Review the error messages above.
echo ==============================================
pause
exit /b 1
