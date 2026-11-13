@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "FORGE_PYTHON=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
if not exist "%FORGE_PYTHON%" (
  echo Expected Python 3.13 at "%FORGE_PYTHON%".
  exit /b 2
)
"%FORGE_PYTHON%" -I -X utf8 -B "%~dp0tools\forge_owner.py" %*
exit /b %ERRORLEVEL%
