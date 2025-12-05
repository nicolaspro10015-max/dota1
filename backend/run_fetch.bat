@echo off
REM Запуск автофетча (Windows)
python -m venv venv
call venv\Scripts\activate.bat
pip install --upgrade pip
pip install -r requirements.txt
REM Пример: загрузить 5000 матчей батчами по 200
python backend/auto_fetch.py 0 5000 200 6 1 0.6
pause
