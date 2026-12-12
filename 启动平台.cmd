@echo off
chcp 65001 >nul
cd /d "%~dp0"
setlocal
if not exist ".venv\Scripts\python.exe" (
  py -3.13 -m venv .venv || python -m venv .venv
)
if not exist ".venv\Scripts\python.exe" goto fail
if not exist ".venv\hub-ready" (
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto fail
  echo ok> ".venv\hub-ready"
)
".venv\Scripts\python.exe" -m streamlit run src/app.py --server.address=127.0.0.1
if errorlevel 1 goto fail
exit /b 0
:fail
echo 请确认已安装 Python 3.13 且首次安装依赖时网络正常。
pause
exit /b 1
