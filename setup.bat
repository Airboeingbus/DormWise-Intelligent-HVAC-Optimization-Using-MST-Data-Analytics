@echo off
echo ============================================
echo   DormWise — Setup Script (Windows)
echo ============================================

python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found. Install Python 3.9+ from python.org
    pause
    exit /b 1
)

echo [1/3] Creating virtual environment...
python -m venv venv
echo venv created

echo [2/3] Installing dependencies...
call venv\Scripts\activate
pip install --upgrade pip -q
pip install -r requirements.txt -q
echo Dependencies installed

echo [3/3] Generating hostel data...
python backend\utils\data_generator.py

echo.
echo ============================================
echo   Setup complete! To run DormWise:
echo.
echo     venv\Scripts\activate
echo     python run.py
echo.
echo   Then open: frontend\index.html
echo ============================================
pause
