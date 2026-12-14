@echo off
cd /d "%~dp0"
call venv\Scripts\activate.bat
for /f %%i in ('python -c "import secrets; print(secrets.token_hex(32))"') do set SECRET_KEY=%%i
echo ARETE Stay.Ahead running at http://localhost:5000
python -m waitress --listen=0.0.0.0:5000 run:app