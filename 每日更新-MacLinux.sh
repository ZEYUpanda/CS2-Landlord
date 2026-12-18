#!/bin/bash
cd "$(dirname "$0")"
echo "正在调用 CSQAQ 官方 API 更新租赁榜，请稍候..."
python3 auto_update.py
echo
echo "本次更新结束。详细日志见 auto_update.log"
