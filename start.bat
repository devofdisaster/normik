@echo off
setlocal

set "SCRIPT_DIR=%~dp0"
cd /d "%SCRIPT_DIR%"

set "VENV_PYTHON=.venv\Scripts\python.exe"

if not exist "%VENV_PYTHON%" (
  echo Brak interpretera virtualenv: %VENV_PYTHON%
  echo Utworz .venv i zainstaluj zaleznosci przed uruchomieniem serwera.
  exit /b 1
)

"%VENV_PYTHON%" -m app.main serve
