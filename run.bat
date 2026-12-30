@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist .venv (
    py -3 -m venv .venv || python -m venv .venv
)
call .venv\Scripts\activate.bat
python -m pip install -r requirements.txt || goto :erreur
start "" http://127.0.0.1:5000
python app.py
goto :eof
:erreur
echo Installation impossible. Verifiez Python et la connexion Internet.
pause
