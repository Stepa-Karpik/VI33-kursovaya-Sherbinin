@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  uv venv --python 3.12 || goto fail
)
if not exist ".venv\Scripts\waitress-serve.exe" (
  uv pip install -r requirements.txt || goto fail
)
.venv\Scripts\python.exe launch.py
if errorlevel 1 goto fail
exit /b
:fail
pause
exit /b 1
