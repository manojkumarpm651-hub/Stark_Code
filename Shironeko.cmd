@echo off
rem Shironeko: opens the collections work list's window with a double-click.
rem It runs from its own folder, so it works wherever the workspace is copied; it quotes every
rem path, so a folder with spaces cannot break it; and it checks the environment's Python is there
rem before starting it. pythonw opens no console: every start and every failure is written to
rem %LOCALAPPDATA%\Shironeko\shironeko.log instead.
setlocal
set "HERE=%~dp0"
set "PYW=%HERE%Dependencies\.venv\Scripts\pythonw.exe"
if exist "%PYW%" goto start
echo Shironeko cannot start: there is no Python environment where it looked:
echo     "%PYW%"
echo Create it as the README describes, then double-click Shironeko again.
pause
exit /b 1
:start
start "Shironeko" /D "%HERE%Project Shironeko" "%PYW%" -m shironeko.gui %*
endlocal
