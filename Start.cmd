@echo off
setlocal
cd /d "%~dp0"
python -m workbench serve --port 0 --open
if errorlevel 1 pause
