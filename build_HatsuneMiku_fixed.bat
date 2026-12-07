
@echo off
setlocal
cd /d "%~dp0"

title HatsuneMiku - Build

echo ==========================================
echo       HatsuneMiku - Windows Build
echo ==========================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo ERROR: Python virtual environment was not found.
    echo Run setup.bat first.
    pause
    exit /b 1
)

call ".venv\Scripts\activate.bat"

echo [1/2] Updating packaging tools...
python -m pip install --upgrade pip pyinstaller
if errorlevel 1 goto :error

echo.
echo [2/2] Building HatsuneMiku...

if exist "dist\HatsuneMiku" rmdir /s /q "dist\HatsuneMiku"
if exist "build\HatsuneMiku" rmdir /s /q "build\HatsuneMiku"

set "ICON_ARG="
if exist "hatsune_miku.ico" set ICON_ARG=--icon "hatsune_miku.ico"

pyinstaller --noconfirm --clean --windowed --onedir --name "HatsuneMiku" %ICON_ARG% ^
  --collect-all PySide6 ^
  --hidden-import PySide6.QtMultimedia ^
  --hidden-import PySide6.QtMultimediaWidgets ^
  --collect-all google.genai ^
  --collect-all websocket ^
  --collect-data certifi ^
  --collect-all chromadb ^
  --collect-all faster_whisper ^
  --collect-all ctranslate2 ^
  --hidden-import pyttsx3.drivers.sapi5 ^
  --hidden-import vosk ^
  --hidden-import sounddevice ^
  --hidden-import pyautogui ^
  --collect-all pyautogui ^
  --add-data "ai_desktop_hub\assets;ai_desktop_hub\assets" ^
  main.py

if errorlevel 1 goto :error

if not exist "dist\HatsuneMiku\HatsuneMiku.exe" (
    echo ERROR: Build command finished, but the EXE was not found.
    goto :error
)

echo.
echo ==========================================
echo BUILD COMPLETED SUCCESSFULLY
echo EXE: dist\HatsuneMiku\HatsuneMiku.exe
echo ==========================================
echo.
echo Gemini API key is configured inside application Settings.
echo API key is stored in Windows Credential Manager.
echo No API key is embedded in the EXE.
echo.
pause
exit /b 0

:error
echo.
echo ==========================================
echo BUILD FAILED - review the error messages above.
echo ==========================================
pause
exit /b 1
