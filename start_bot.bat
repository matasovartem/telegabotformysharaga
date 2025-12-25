@echo off
cd /d "%~dp0"

REM Интервал проверки расписания в секундах (по умолчанию 1800 = 30 минут)
REM Можно изменить на 900 (15 мин), 600 (10 мин), 300 (5 мин)
set CHECK_INTERVAL=1800

echo Starting NRTK Schedule Bot...
echo Check interval: %CHECK_INTERVAL% seconds (%CHECK_INTERVAL:~0,-2% minutes)
echo.

.venv\Scripts\python.exe main.py
pause
