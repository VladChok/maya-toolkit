@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "FORGE_PYTHON=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
if not exist "%FORGE_PYTHON%" exit /b 2
if "%~1"=="" if exist "%~dp0FORGE Operator.pyw" (
    start "" "%LOCALAPPDATA%\Programs\Python\Python313\pythonw.exe" -I -B "%~dp0FORGE Operator.pyw"
    exit /b 0
)
"%FORGE_PYTHON%" -I -B -X utf8 "%~dp0forge_installation.py" --root "%~dp0." %*
exit /b %ERRORLEVEL%
