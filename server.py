#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
本地一键更新服务（纯 Python 标准库，无第三方依赖）
- 双击「一键启动.bat」后启动：浏览器打开 http://127.0.0.1:8765/ 里的计算器页面
- 页面右上角点「⚡ 一键更新」→ 浏览器请求本机 /api/update → 服务端调用 CSQAQ 官方 API
  拉取四个租赁榜 → 注入并保存 CS饰品租赁收益计算器.html → 页面自动刷新为最新数据
- 令牌只存在本机 .csqaq_token，不会发给浏览器
用法：
  python server.py [--port 8765] [--per 15] [--no-open]
"""
import argparse
import json
import re
import os
import sys
import threading
import webbrowser
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

import auto_update as au  # noqa: E402

HTML_PATH = os.path.join(BASE, 'CS饰品租赁收益计算器.html')
RUNTIME_DATA = au.RUNTIME_DATA
WH_PATH = os.path.join(BASE, 'warehouse.json')
UPDATE_LOCK = threading.Lock()
CFG = {'per': au.PER}


def current_token():
    """当前生效的 Token：环境变量优先，其次本机 .csqaq_token；不对外返回 Token 本身"""
    tok = os.environ.get('CSQAQ_API_TOKEN', '').strip()
    if not tok:
        try:
            tok = open(au.TOKEN_FILE, encoding='utf-8').read().strip()
        except Exception:
            tok = ''
    return tok


def bind_ip_once(token):
    """用用户自己的 Token 绑定其当前出口 IP（单次尝试，不长时间阻塞）"""
    import urllib.error
    import urllib.request
    req = urllib.request.Request(
        au.BIND_URL, data=b'{}', method='POST',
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
            body = e.read().decode('utf-8', 'ignore')[:160]
        except Exception:
            pass
        return False, f'HTTP {e.code} {body}'.strip()
    except Exception as e:
        return False, '无法连接 CSQAQ API：' + str(e)[:100]


def save_token(token):
    """仅写入本机 .csqaq_token（UTF-8，无 BOM），Unix 上尽量收紧为 600 权限"""
    tmp = au.TOKEN_FILE + '.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='') as f:
        f.write(token)
    os.replace(tmp, au.TOKEN_FILE)
    try:
        os.chmod(au.TOKEN_FILE, 0o600)
    except Exception:
        pass


def runtime_data():
    """源码 Git 仓库模式下 auto_update 写入 .runtime/rental_data.json 的数据；无则返回 None"""
    if not au.in_git_repo():
        return None
    try:
        d = json.load(open(RUNTIME_DATA, encoding='utf-8'))
        if isinstance(d, dict) and isinstance(d.get('items'), list):
            return d
    except Exception:
        pass
    return None


def served_html():
    """返回要发给浏览器的页面：Git 源码仓库模式按运行时数据动态注入，不修改源码 HTML"""
    raw = open(HTML_PATH, 'rb').read()
    if not au.in_git_repo():
        return raw
    data = runtime_data()
    if not data:
        return raw
    try:
        src = raw.decode('utf-8')
        out = au.apply_injection(src, data.get('items') or [], int(data.get('per') or au.PER),
                                 str(data.get('updatedAt') or ''), data.get('log') or [])
        if out:
            return out.encode('utf-8')
    except Exception:
        pass
    return raw


def current_state():
    """读取当前快照日期与饰品条数（Git 模式优先读运行时数据，否则读 HTML）"""
    data = runtime_data()
    if data:
        return str(data.get('snap') or ''), len(data.get('items') or [])
    try:
        s = open(HTML_PATH, encoding='utf-8').read()
        import re
        m = re.search(r'数据快照 (\d{4}-\d{2}-\d{2})', s)
        snap = m.group(1) if m else ''
        m2 = re.search(r'const ITEMS = (\[.*?\]);', s, re.S)
        cnt = len(json.loads(m2.group(1))) if m2 else 0
        return snap, cnt
    except Exception:
        return '', 0


def last_update():
    """最近一次成功更新时间（精确到秒）：Git 模式读运行时数据，否则读 HTML"""
    data = runtime_data()
    if data:
        return str(data.get('updatedAt') or '')
    try:
        s = open(HTML_PATH, encoding='utf-8').read(400000)
        m = re.search(r"(?:const|let) LAST_UPDATE = '([^']*)';", s)
        return m.group(1) if m else ''
    except Exception:
        return ''


def read_log_tail(lines=120):
    try:
        path = os.path.join(BASE, 'auto_update.log')
        data = open(path, encoding='utf-8', errors='ignore').read().splitlines()
        return data[-max(1, min(lines, 500)):]
    except Exception:
        return []


def read_warehouse():
    """读取仓库持久化文件（warehouse.json），无则返回空"""
    try:
        d = json.load(open(WH_PATH, encoding='utf-8'))
        if isinstance(d, dict) and isinstance(d.get('items'), list):
            return {'savedAt': int(d.get('savedAt') or 0), 'items': d['items']}
    except Exception:
        pass
    return {'savedAt': 0, 'items': []}


def write_warehouse(data):
    """原子写入仓库持久化文件"""
    items = data.get('items')
    if not isinstance(items, list):
        raise ValueError('items 必须是数组')
    payload = {'savedAt': int(data.get('savedAt') or 0), 'items': items}
    tmp = WH_PATH + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
    os.replace(tmp, WH_PATH)
    return payload


def do_update():
    """阻塞式执行一次更新，返回结果 dict"""
    if not UPDATE_LOCK.acquire(blocking=False):
        return {'ok': False, 'msg': '已有更新任务在进行中，请稍候'}
    try:
        if not current_token():
            return {'ok': False, 'msg': '尚未配置 API Token：请点右上角「⚙️ API 更新设置」，填写你自己的 CSQAQ Token 并保存（会自动绑定本机 IP）'}
        per = max(1, int(CFG['per']))
        au.log(f'=== [一键更新] 开始（API 模式，每类前 {per} 条）===')
        try:
            seen, complete = au.fetch_all(per)
        except Exception as e:
            au.log('更新异常: ' + str(e))
            return {'ok': False, 'msg': '调用 API 失败: ' + str(e)[:160]}
        total = sum(len(seen.get(c, {})) for c in au.CATS)
        if total == 0:
            return {'ok': False, 'msg': 'API 没有返回任何数据，已保留原饰品库'}
        if not complete:
            return {'ok': False, 'msg': '四个榜单数据不完整（可能被限流或 IP 白名单失效），已保留原饰品库，稍后再试'}
        au.save_cache(seen)
        ok, cnt = au.merge_inject(seen, per, html_path=HTML_PATH)
        if not ok:
            return {'ok': False, 'msg': '写入 HTML 失败，已保留原饰品库'}
        au.log(f'=== [一键更新] 完成，共 {cnt} 件 ===')
        snap, _ = current_state()
        return {'ok': True, 'count': cnt, 'snap': snap, 'per': per, 'lastUpdate': last_update()}
    finally:
        UPDATE_LOCK.release()


class Handler(BaseHTTPRequestHandler):
    server_version = 'CSRentalLocal/1.0'

    def log_message(self, fmt, *args):  # 静默默认访问日志
        pass

    def _send(self, code, body, ctype='application/json; charset=utf-8', extra=None):
        if isinstance(body, str):
            body = body.encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store, no-cache, must-revalidate')
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if body:
            self.wfile.write(body)

    def do_GET(self):
        path = self.path.split('?', 1)[0]
        if path in ('/', '/index.html', '/CS饰品租赁收益计算器.html'):
            try:
                html = served_html()
            except FileNotFoundError:
                self._send(404, '找不到 CS饰品租赁收益计算器.html', 'text/plain; charset=utf-8')
                return
            self._send(200, html, 'text/html; charset=utf-8')
            return
        if path == '/api/status':
            snap, cnt = current_state()
            self._send(200, json.dumps({
                'ok': True, 'count': cnt, 'snap': snap, 'per': CFG['per'],
                'today': date.today().isoformat(), 'lastUpdate': last_update(),
                'tokenReady': bool(current_token()),
            }, ensure_ascii=False))
            return
        if path == '/api/token':
            self._send(200, json.dumps({'ok': True, 'configured': bool(current_token())}, ensure_ascii=False))
            return
        if path == '/api/logs':
            qs = {}
            if '?' in self.path:
                for kv in self.path.split('?', 1)[1].split('&'):
                    if '=' in kv:
                        k, v = kv.split('=', 1)
                        qs[k] = v
            try:
                lines = int(qs.get('lines', '120'))
            except Exception:
                lines = 120
            self._send(200, json.dumps({
                'ok': True, 'lines': read_log_tail(lines),
                'lastUpdate': last_update(), 'snap': date.today().isoformat(),
            }, ensure_ascii=False))
            return
        if path == '/api/warehouse':
            wh = read_warehouse()
            self._send(200, json.dumps({'ok': True, 'savedAt': wh['savedAt'], 'items': wh['items']}, ensure_ascii=False))
            return
        if path == '/favicon.ico':
            self._send(204, b'', 'image/x-icon')
            return
        self._send(404, json.dumps({'ok': False, 'msg': 'not found'}, ensure_ascii=False))

    def do_POST(self):
        path = self.path.split('?', 1)[0]
        length = int(self.headers.get('Content-Length') or 0)
        raw = self.rfile.read(length) if length else b''
        if path == '/api/warehouse':
            try:
                data = json.loads(raw.decode('utf-8')) if raw else {}
                saved = write_warehouse(data)
                self._send(200, json.dumps({'ok': True, 'savedAt': saved['savedAt'], 'count': len(saved['items'])}, ensure_ascii=False))
            except Exception as e:
                self._send(400, json.dumps({'ok': False, 'msg': '保存仓库失败: ' + str(e)[:120]}, ensure_ascii=False))
            return
        if path == '/api/token':
            try:
                req = json.loads(raw.decode('utf-8')) if raw else {}
            except Exception:
                req = {}
            token = str(req.get('token') or '').strip()
            if len(token) < 8 or len(token) > 128 or any(c.isspace() for c in token):
                self._send(400, json.dumps({'ok': False, 'msg': 'Token 格式不正确：请粘贴完整的 CSQAQ ApiToken（不能有空格或换行）', 'configured': bool(current_token())}, ensure_ascii=False))
                return
            ok, msg = bind_ip_once(token)
            if not ok:
                self._send(200, json.dumps({'ok': False, 'msg': 'Token 校验/绑定失败：' + msg, 'configured': bool(current_token())}, ensure_ascii=False))
                return
            try:
                save_token(token)
            except Exception as e:
                self._send(200, json.dumps({'ok': False, 'msg': '保存 Token 失败：' + str(e)[:80]}, ensure_ascii=False))
                return
            self._send(200, json.dumps({'ok': True, 'configured': True, 'msg': '已保存你的 API Token，并绑定当前出口 IP：' + msg}, ensure_ascii=False))
            return
        if path == '/api/update':
            try:
                req = json.loads(raw.decode('utf-8')) if raw else {}
            except Exception:
                req = {}
            if req.get('per'):
                try:
                    CFG['per'] = max(1, min(int(req['per']), 500))
                except Exception:
                    pass
            res = do_update()
            self._send(200 if res.get('ok') else 200, json.dumps(res, ensure_ascii=False))
            return
        self._send(404, json.dumps({'ok': False, 'msg': 'not found'}, ensure_ascii=False))


def main():
    global CFG
    ap = argparse.ArgumentParser(description='CS饰品租赁计算器 · 本地一键更新服务')
    ap.add_argument('--port', type=int, default=int(os.environ.get('CS_RENTAL_PORT', '8765')))
    ap.add_argument('--per', type=int, default=au.PER, help=f'每个榜单抓取条数（默认 {au.PER}）')
    ap.add_argument('--no-open', action='store_true', help='不自动打开浏览器')
    ap.add_argument('--open', action='store_true', help='启动后打开浏览器（默认行为，保留兼容）')
    args = ap.parse_args()
    CFG['per'] = max(1, args.per)

    url = f'http://127.0.0.1:{args.port}/'
    try:
        httpd = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    except OSError:
        print(f'端口 {args.port} 已被占用：可能服务已在运行，直接打开 {url}')
        if not args.no_open:
            webbrowser.open(url)
        return 0

    print('=' * 56)
    print('  CS饰品租赁计算器 · 本地一键更新服务已启动')
    print(f'  页面地址: {url}')
    print(f'  每榜条数: {CFG["per"]}（可在启动参数 --per 100 修改）')
    print('  使用：在打开的页面右上角点「⚡ 一键更新」')
    print('  关闭本窗口或按 Ctrl+C 即停止服务')
    print('=' * 56, flush=True)
    if not args.no_open:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print('\n已停止。')
    finally:
        httpd.server_close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
