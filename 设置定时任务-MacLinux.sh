#!/bin/bash
DIR="$(cd "$(dirname "$0")" && pwd)"
echo "正在设置每天 09:00 自动更新..."
(
  crontab -l 2>/dev/null | grep -v 'auto_update.py'
  echo "0 9 * * * cd \"$DIR\" && python3 auto_update.py >> auto_update.log 2>&1"
) | crontab -
echo "设置成功！每天 09:00 会自动更新饰品库（目录：$DIR）"
echo "如需改时间，运行 crontab -e 编辑。"
