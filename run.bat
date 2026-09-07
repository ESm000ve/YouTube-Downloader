@echo off
setlocal

set "VENV_DIR=.venv"
set "APP_FILE=app.py"

cd /d "%~dp0"

if not exist "%VENV_DIR%" (
    echo Virtual environment "%VENV_DIR%" not found.
    if exist "venv" (
        set "VENV_DIR=venv"
        echo Found "venv" directory, using that instead.
    ) else (
        echo Please create a virtual environment first: python -m venv .venv
        exit /b 1
    )
)

call "%VENV_DIR%\Scripts\activate.bat"

echo Starting YouTube Downloader...
python "%APP_FILE%"
