@echo off
setlocal
cd /d "%~dp0"

python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=1)" >nul 2>&1
if not errorlevel 1 (
    echo Null Delusions is already running. Opening it in your browser...
    start "" http://127.0.0.1:8000
    exit /b 0
)

if not exist "api_key.txt" if "%GEMINI_API_KEY%"=="" (
    echo.
    echo No API key found.
    echo Either set a GEMINI_API_KEY environment variable, or create an
    echo api_key.txt file in this folder containing your Gemini API key.
    echo.
    pause
    exit /b 1
)

echo Installing or checking dependencies...
python -m pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo Dependency installation failed. Check that Python and pip are installed.
    pause
    exit /b 1
)

echo.
echo Starting Null Delusions at http://127.0.0.1:8000
start "" http://127.0.0.1:8000
python main.py
pause
