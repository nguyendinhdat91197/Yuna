@echo off
setlocal
set "PY=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
if not exist "%PY%" set "PY=python"
set "PYTHONPATH=%~dp0"
"%PY%" -X utf8 -m haru %*
