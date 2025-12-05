@echo off
REM Запуск DotA Insight Pro (Windows)
if not exist venv (
  python -m venv venv
)
call venv\Scripts\activate.bat
pip install --upgrade pip
pip install -r requirements.txt

REM Сгенерировать симуляцию и аналитики (если хочешь собрать реальные матчи через API - пропиши ключи в config.py)
python backend/simulate_matches.py 5000
python backend/compute_analytics.py

REM Запуск веб-приложения
start /B python webapp/app.py
echo Web server started at http://localhost:5000
pause
