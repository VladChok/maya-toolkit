@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "FORGE_PYTHON=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
if not exist "%FORGE_PYTHON%" exit /b 2
"%FORGE_PYTHON%" -I -B -X utf8 "%~dp0forge_installation.py" --root "%~dp0." %*
exit /b %ERRORLEVEL%
