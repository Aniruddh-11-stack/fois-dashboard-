@echo off
title FOIS Data Extractor - Installer & Launcher
echo ==================================================
echo      FOIS Data Extractor - Auto Launcher
echo ==================================================
echo.

:: 1. Check for Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not found in your PATH!
    echo.
    echo Please install Python (3.10, 3.11, or 3.12) from:
    echo https://www.python.org/downloads/
    echo.
    echo IMPORTANT: Check the box "Add Python to PATH" during installation.
    echo.
    pause
    exit
) else (
    echo [OK] Python is installed.
)

:: 2. Check/Create Virtual Environment
if not exist ".venv" (
    echo [INFO] Creating virtual environment (.venv)...
    python -m venv .venv
    echo [OK] Virtual environment created.
)

:: 3. Activate Virtual Environment
echo [INFO] Activating virtual environment...
call .venv\Scripts\activate.bat

:: 4. Install Dependencies
echo [INFO] Checking and installing dependencies...
echo (This might take a minute initially...)
pip install -r requirements.txt >nul
echo [OK] Dependencies installed.

:: 5. Run the App
echo.
echo ==================================================
echo [SUCCESS] Launching the App...
echo Your browser should open automatically.
echo To stop: Close the terminal window.
echo ==================================================
echo.
streamlit run app.py
pause
