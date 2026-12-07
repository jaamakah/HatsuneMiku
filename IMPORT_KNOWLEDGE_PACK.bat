@echo off
setlocal
cd /d "%~dp0"
echo ============================================
echo       Tsuki Knowledge Pack Importer
echo ============================================
if not exist ".venv\Scripts\python.exe" (
  echo Project virtual environment not found.
  echo Extract this pack into the Tsuki project root and run setup.bat first.
  pause
  exit /b 1
)
where ollama >nul 2>nul
if errorlevel 1 (
  echo Ollama command not found. Install or start Ollama first.
  pause
  exit /b 1
)
ollama list | findstr /i "embeddinggemma" >nul
if errorlevel 1 (
  echo The embedding model is not installed.
  set /p PULL=Download embeddinggemma now? [y/N]:
  if /I not "%PULL%"=="Y" exit /b 1
  ollama pull embeddinggemma
  if errorlevel 1 (
    echo Model download failed.
    pause
    exit /b 1
  )
)
".venv\Scripts\python.exe" import_knowledge_pack.py
if errorlevel 1 (
  echo.
  echo Import failed. Check that Ollama is running and embeddinggemma is installed.
  pause
  exit /b 1
)
echo.
echo Import complete.
pause
