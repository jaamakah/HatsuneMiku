@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Run setup.bat first.
  pause
  exit /b 1
)
.venv\Scripts\python.exe -c "from ai_desktop_hub.config import DB_PATH; from ai_desktop_hub.services.database import Database; db=Database(DB_PATH); db.set_setting('welcome_intro_completed','0'); db.set_setting('local_session_authenticated','0'); print('Welcome and login will appear on the next launch. Your local account and other data were preserved.')"
if errorlevel 1 echo Could not update onboarding settings.
pause
