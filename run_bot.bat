@echo off
title Bot Runner

echo Uruchamianie bota...
start /b py main.py

echo Czekanie 3600 sekund przed zakonczeniem bota...
timeout /t 3600 /nobreak

echo Zakonczenie bota...
taskkill /im python.exe /f

echo Wylaczanie laptopa za 10 sekund...
timeout /t 10 /nobreak
shutdown /s /t 0

echo Bot zakonczony. Nacisnij dowolny klawisz, aby wyjsc...
pause