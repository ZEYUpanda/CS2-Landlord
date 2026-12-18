@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ================================
echo  CS饰品租赁收益计算器 - 环境检查
echo ================================
echo.
if exist "%~dp0python\python.exe" (
  echo [OK] 检测到包内内置 Python，无需另外安装：
  "%~dp0python\python.exe" --version
) else (
  echo 包内未找到 python 目录，尝试系统 Python：
  python --version
  if errorlevel 1 (
    echo 未检测到 Python，请重新解压完整压缩包（内含 python 目录）或安装 Python 3。
    pause
    exit /b 1
  )
)
echo.
echo 当前 API 版更新脚本只用 Python 标准库，无需安装其他依赖。
echo 首次使用请先双击「首次配置-Windows.bat」填写自己的 API Token，之后可运行「一键启动.bat」或「每日更新-Windows.bat」。
pause
