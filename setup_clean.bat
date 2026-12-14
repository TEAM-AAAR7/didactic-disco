@echo off
cd /d "%~dp0"
if not exist venv python -m venv venv
call venv\Scripts\activate.bat
pip install -r requirements.txt
if not exist instance mkdir instance
flask db upgrade
python seed_academic.py
echo.
echo Now create your first HOD account:
python create_admin.py
echo.
echo Setup complete. Now run start.bat