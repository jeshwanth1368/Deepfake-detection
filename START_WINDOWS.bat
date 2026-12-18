@echo off
setlocal
cd /d "%~dp0"
title Veriscope 2
echo Veriscope 2     Local analysis
echo Keep this window open. First start needs internet and downloads about 760 MB.
echo If interrupted, run this launcher again to reuse completed downloads.
if not exist "runtime\python.exe" goto missing
"runtime\python.exe" -X utf8 setup_models.py --windows
if errorlevel 1 goto failed
"runtime\python.exe" -X utf8 app.py --open
if errorlevel 1 goto failed
exit /b
:missing
echo Please extract the entire ZIP into a writable folder first.
:failed
echo Veriscope could not start. See the message above and START_HERE.txt.
pause
exit /b 1
