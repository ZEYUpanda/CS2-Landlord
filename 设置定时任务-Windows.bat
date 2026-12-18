@echo off
chcp 65001 >nul
echo 正在设置每天 09:00 自动更新...
schtasks /Create /TN "CSQAQ每日更新" /TR "\"%~dp0每日更新-Windows.bat\"" /SC DAILY /ST 09:00 /F
if errorlevel 1 (
  echo 设置失败，请右键以管理员身份运行本脚本
) else (
  echo 设置成功！每天 09:00 会自动更新饰品库。
  echo 如需改时间，到「任务计划程序」里编辑 CSQAQ每日更新。
)
pause
