@echo off
chcp 65001 >nul
title 高校课程任务统一管理平台 - 本地启动
cd /d "%~dp0"

echo.
echo  ==========================================
echo   高校课程任务统一管理平台（本地版）
echo  ==========================================
echo.

set "RUN="

rem ---- 1) 项目自带虚拟环境（最优先）----
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -c "import streamlit,pandas" >nul 2>&1 && set "RUN=.venv\Scripts\python.exe"
)

rem ---- 2) 本机已装好依赖的 Python ----
if not defined RUN (
  if exist "C:\Users\LMZ\.workbuddy\binaries\python\versions\3.13.12\python.exe" (
    "C:\Users\LMZ\.workbuddy\binaries\python\versions\3.13.12\python.exe" -c "import streamlit,pandas" >nul 2>&1 && set "RUN=C:\Users\LMZ\.workbuddy\binaries\python\versions\3.13.12\python.exe"
  )
)

rem ---- 3) 系统 Python ----
if not defined RUN (
  py -3.13 -c "import streamlit,pandas" >nul 2>&1 && set "RUN=py -3.13"
)
if not defined RUN (
  python -c "import streamlit,pandas" >nul 2>&1 && set "RUN=python"
)

if defined RUN goto run

echo  首次运行：正在创建虚拟环境并安装依赖。
echo  大约需要 3 到 8 分钟，只需要装一次，请耐心等待...
echo.
py -3.13 -m venv .venv 2>nul || python -m venv .venv 2>nul
if not exist ".venv\Scripts\python.exe" goto fail
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul 2>&1
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
set "RUN=.venv\Scripts\python.exe"

:run
echo.
echo  正在启动，浏览器会自动打开：http://localhost:8501
echo  使用完毕后，直接关闭这个黑色窗口即可退出。
echo.
%RUN% -m streamlit run src/app.py --server.address=127.0.0.1 --server.port=8501
if errorlevel 1 goto fail
exit /b 0

:fail
echo.
echo  [错误] 启动失败。
echo  请确认电脑已安装 Python 3.13，且首次安装依赖时网络正常。
echo  也可以把本窗口的报错信息截图发给协助者。
echo.
pause
exit /b 1
