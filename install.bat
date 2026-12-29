@echo off
chcp 65001 >nul
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto deps
if exist ".venv" goto fail
py -3.13 -m venv .venv || python -m venv .venv || goto fail
:deps
".venv\Scripts\python.exe" -c "import sys; assert sys.version_info >= (3,12)" || goto fail
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
".venv\Scripts\python.exe" db.py || goto fail
echo 安装完成，请双击 start.bat。
pause
exit /b 0
:fail
echo 安装失败，请检查 Python 3.12 以上版本、虚拟环境目录及网络连接。
pause
exit /b 1
