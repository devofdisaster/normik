@echo off
setlocal

set "SCRIPT_DIR=%~dp0"
cd /d "%SCRIPT_DIR%"

if not exist ".venv\Scripts\activate.bat" (
  echo Brak virtualenv: .venv\Scripts\activate.bat
  echo Utworz .venv i zainstaluj zaleznosci przed uruchomieniem serwera.
  exit /b 1
)

call ".venv\Scripts\activate.bat"
python -m app.main serve
