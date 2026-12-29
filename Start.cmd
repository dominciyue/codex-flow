@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "project=%~f1"
if not defined project set "project=."
cd /d "%~dp0" || goto failed

set "runner=python.exe"
%runner% -I -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1
if not errorlevel 1 goto launch
set "runner=py.exe -3"
%runner% -I -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1
if not errorlevel 1 goto launch
echo Codex Flow requires Python 3.11 or newer. Install Python and reopen Start.cmd.
echo https://www.python.org/downloads/windows/
goto failed

:launch
%runner% -m workbench serve --port 0 --open --root "%project%\."
if not errorlevel 1 exit /b 0

:failed
pause
exit /b 1
