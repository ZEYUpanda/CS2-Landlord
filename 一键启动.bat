@echo off
chcp 65001 >nul
cd /d "%~dp0"
title CS饰品租赁计算器 - 本地一键更新服务

set "PY="
rem 0) 优先使用【内置 Python】（随包附带，无需电脑安装 Python）
if exist "%~dp0python\python.exe" set "PY=%~dp0python\python.exe"
rem 1) PATH 里的 python（跳过 WindowsApps 商店占位程序）
if not defined PY (
  for /f "delims=" %%i in ('where python 2^>nul') do (
    echo %%i | findstr /i "WindowsApps" >nul
    if errorlevel 1 if not defined PY set "PY=%%i"
  )
)
rem 2) WorkBuddy 自带的 Python
if not defined PY (
  for /d %%d in ("%USERPROFILE%\.workbuddy\binaries\python\versions\*") do (
    if exist "%%~d\python.exe" set "PY=%%~d\python.exe"
  )
)
rem 3) 最后尝试 py 启动器
if not defined PY (
  where py >nul 2>nul
  if not errorlevel 1 set "PY=py"
)

if not defined PY (
  echo 未找到可用的 Python，且包内 python 目录缺失。请重新解压完整的压缩包。
  echo 按任意键关闭...
  pause >nul
  exit /b 1
)

echo 使用 Python: %PY%
echo 正在启动本地更新服务...
"%PY%" server.py --open %*
set "RC=%errorlevel%"
if not "%RC%"=="0" (
  echo.
  echo 服务异常退出（错误码 %RC%），请把上面的报错信息发给助手。
  echo 按任意键关闭...
  pause >nul
)
