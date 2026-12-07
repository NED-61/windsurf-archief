@echo off
rem Back-up van de bronbestanden naar de NAS. Dubbelklik; de eerste keer vraagt het naar de map.
cd /d "%~dp0"
set PYEXE=python
where py >nul 2>nul
if not errorlevel 1 set PYEXE=py -3
%PYEXE% tools/backup_bronnen.py %*
pause
