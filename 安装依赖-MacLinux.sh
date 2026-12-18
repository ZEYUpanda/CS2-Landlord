#!/bin/bash
echo "================================"
echo " CS饰品租赁收益计算器 - 环境检查"
echo "================================"
echo
python3 --version || { echo "未检测到 python3，请先安装 Python 3"; exit 1; }
echo
echo "当前 API 版更新脚本只用 Python 标准库，无需安装其他依赖。"
echo "请确认 .csqaq_token 已填好，然后运行 ./每日更新-MacLinux.sh 测试一次。"
