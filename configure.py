#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""首次配置向导：填写你自己的 CSQAQ ApiToken，并把当前电脑出口 IP 绑定到你的 Token。
只使用 Python 标准库。Token 仅保存在同目录 .csqaq_token，不写入 HTML、日志或发给其他人。
用法：
  python configure.py                  # 交互输入（或双击 首次配置-Windows.bat）
  python configure.py --token 你的Token
  bash 首次配置-MacLinux.sh
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
TOKEN_FILE = os.path.join(BASE, '.csqaq_token')
BIND_URL = 'https://api.csqaq.com/api/v1/sys/bind_local_ip'


def bind_ip(token):
    """用给定 Token 调用官方绑定接口，把当前出口 IP 加入该 Token 的白名单（单次尝试）"""
    req = urllib.request.Request(
        BIND_URL, data=b'{}', method='POST',
        headers={'ApiToken': token, 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            d = json.loads(r.read().decode('utf-8'))
        if d.get('code') == 200:
            return True, str(d.get('data') or d.get('msg') or '绑定成功')
        return False, f"code={d.get('code')} {d.get('msg') or ''}".strip()
    except urllib.error.HTTPError as e:
        body = ''
        try:
            body = e.read().decode('utf-8', 'ignore')[:200]
        except Exception:
            pass
        return False, f'HTTP {e.code} {body}'.strip()
    except Exception as e:
        return False, '无法连接 CSQAQ API（请检查网络后重试）：' + str(e)[:120]


def main():
    ap = argparse.ArgumentParser(description='CSQAQ ApiToken 首次配置（绑定当前出口 IP）')
    ap.add_argument('--token', default='', help='直接传入 ApiToken（不走交互输入）')
    args = ap.parse_args()

    print('=' * 56)
    print('  CS饰品租赁收益计算器 · 首次配置（填写自己的 API Token）')
    print('=' * 56)
    print('请使用你在 csqaq 申请的 ApiToken（不要使用别人的，也不要把 Token 发给别人）。')
    print('API 文档：https://docs.csqaq.com/api-342090738')
    print()
    if os.path.exists(TOKEN_FILE):
        print('检测到本机已有 .csqaq_token；继续将覆盖旧 Token 并重新绑定当前 IP。')

    token = args.token.strip()
    if not token:
        try:
            token = input('请粘贴你的 CSQAQ ApiToken（输入后回车）：').strip()
        except (KeyboardInterrupt, EOFError):
            print('\n已取消。')
            return 1

    if len(token) < 8 or len(token) > 128 or any(c.isspace() for c in token):
        print('\n✗ Token 格式不正确：请确认粘贴完整且不含空格或换行。')
        return 1

    print('\n正在用你的 Token 绑定当前电脑的公网出口 IP…')
    ok, msg = bind_ip(token)
    if not ok:
        print('✗ 绑定失败：' + msg)
        print('  常见原因：Token 填错、csqaq 接口频率限制（稍等再试）或网络不通。')
        print('  本次未写入 .csqaq_token。')
        return 1

    with open(TOKEN_FILE, 'w', encoding='utf-8', newline='') as f:
        f.write(token)
    try:
        os.chmod(TOKEN_FILE, 0o600)
    except Exception:
        pass

    print('✅ 配置成功：')
    print('   - Token 已保存到本机：' + TOKEN_FILE)
    print('   - 已把当前出口 IP 绑定到你的 Token：' + msg)
    print()
    print('下一步：双击「一键启动.bat」，在打开的页面右上角点「⚡ 一键更新」即可。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
