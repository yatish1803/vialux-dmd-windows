@echo off
REM One-time setup on Windows. Double-click or run from the repo folder.
cd /d "%~dp0"
where py >nul 2>nul || (echo Python not found. Install 64-bit Python 3.10+ from python.org, tick "Add to PATH". & pause & exit /b 1)
py -3 -c "import struct,sys; sys.exit(0 if struct.calcsize('P')==8 else 1)" || (echo Need 64-bit Python. & pause & exit /b 1)
if not exist .venv py -3 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
echo.
echo Running hardware-free tests...
python -m pytest -q
echo.
echo Setup done. Next (DMD connected, ALP-5.1 installed):  python examples\01_info.py
pause
