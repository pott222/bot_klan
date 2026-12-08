@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Бот расписания

where python >nul 2>nul
if errorlevel 1 (
  echo Python не найден. Установите его с https://www.python.org/downloads/
  echo При установке поставьте галочку "Add python.exe to PATH".
  pause
  exit /b 1
)

if not exist venv (
  echo Первый запуск: ставлю библиотеки, это займёт минуту...
  python -m venv venv || goto :fail
  venv\Scripts\python.exe -m pip install --upgrade pip >nul
  venv\Scripts\python.exe -m pip install -r requirements.txt || goto :fail
)

if not exist .env (
  echo.
  echo Нужен токен бота от @BotFather.
  echo Важно: возьмите НОВЫЙ токен ^(/revoke^), старый засвечен.
  set /p TOKEN=Вставьте токен и нажмите Enter: 
  call :writeenv
)

echo.
echo Бот запущен. Не закрывайте это окно, пока бот нужен.
echo Остановить: Ctrl+C
echo.
venv\Scripts\python.exe bot.py
pause
exit /b 0

:writeenv
> .env echo BOT_TOKEN=%TOKEN%
>> .env echo SCHEDULE_URL=https://rasp.vgppk.ru/cg198.htm
>> .env echo CHECK_INTERVAL_MIN=10
>> .env echo TIMEZONE=Europe/Moscow
exit /b 0

:fail
echo Что-то пошло не так, пришлите скриншот этого окна (без токена).
pause
exit /b 1
