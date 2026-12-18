@echo off
chcp 65001 >nul
cd /d "%~dp0"
rem 0) 优先使用内置 Python
set "PY=%~dp0python\python.exe"
if not exist "%PY%" set "PY=python"
echo 正在调用 CSQAQ 官方 API 更新租赁榜，请稍候...
"%PY%" auto_update.py %*
echo.
echo 本次更新结束。详细日志见 auto_update.log
pause
