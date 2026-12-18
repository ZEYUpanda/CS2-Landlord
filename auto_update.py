#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CSQAQ 租赁榜每日自动更新脚本（官方 API 版，纯 Python 标准库）
- 调用 https://api.csqaq.com/api/v1/info/get_rank_list
- 鉴权：请求头 ApiToken，从同目录 .csqaq_token 或环境变量 CSQAQ_API_TOKEN 读取
- 频率：官方限制单 IP 1 次/秒，脚本内置 1.3 秒最小间隔 + 429/5xx 退避重试
- 四个租赁榜（短租租金 / 长租租金 / 短租年化 / 长租年化）各取前 PER 条，按饰品 id 去重
- 结果注入同目录 CS饰品租赁收益计算器.html 的 ITEMS 数组与快照日期
- 日志写入同目录 auto_update.log
用法：
  python auto_update.py            # 默认每类 PER 条（见文件顶部）
  python auto_update.py --per 15   # 临时只取每类前 15 条做试验
  python auto_update.py --dry-run  # 只抓取并预览，不改写 HTML
"""
import argparse, json, os, re, shutil, sys, time, urllib.error, urllib.request
from datetime import date, datetime

BASE = os.path.dirname(os.path.abspath(__file__))
HTML = os.path.join(BASE, 'CS饰品租赁收益计算器.html')
CACHE = os.path.join(BASE, '.csqaq_cache.json')
TOKEN_FILE = os.path.join(BASE, '.csqaq_token')
LOG = os.path.join(BASE, 'auto_update.log')
RUNTIME_DIR = os.path.join(BASE, '.runtime')
RUNTIME_HTML = os.path.join(RUNTIME_DIR, 'CS饰品租赁收益计算器.html')
RUNTIME_DATA = os.path.join(RUNTIME_DIR, 'rental_data.json')
API_URL = 'https://api.csqaq.com/api/v1/info/get_rank_list'

CATS = ['短租租金', '长租租金', '短租年化', '长租年化']
SORT_VALUE = {
    '短租租金': '租赁_短租租金',
    '长租租金': '租赁_长租租金',
    '短租年化': '租赁_短租收益率(年化)',
    '长租年化': '租赁_长租收益率(年化)',
}
RANK_KEY = {'短租租金': 'rkShort', '长租租金': 'rkLong',
            '短租年化': 'rkShortA', '长租年化': 'rkLongA'}
# 与 csqaq 网站租赁榜默认筛选完全一致（抓自网站实际请求），保证名次与网页一一对应
SITE_FILTER = {'价格最低价': 50, '在售最少': 50, '求购最少': 20, '类别': ['★', '普通']}
PER = 100           # 每类抓取条数（四个租赁榜各前 100 条，去重后合并）
MIN_INTERVAL = 1.5  # 官方限流 1 次/秒，留余量
MAX_RETRY = 20      # 出口 IP 池会轮换，401 IP 不符时多试几次直到命中已绑定 IP


def log(msg):
    line = f'[{datetime.now().strftime("%Y-%m-%d %H:%M:%S")}] {msg}'
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(line + '\n')
    print(line, flush=True)


def read_log_tail(lines=120):
    """读取 auto_update.log 末尾若干行"""
    try:
        data = open(LOG, encoding='utf-8', errors='ignore').read().splitlines()
        return data[-lines:]
    except Exception:
        return []


def load_token():
    tok = os.environ.get('CSQAQ_API_TOKEN', '').strip()
    if not tok and os.path.exists(TOKEN_FILE):
        tok = open(TOKEN_FILE, encoding='utf-8').read().strip()
    if not tok:
        raise RuntimeError('未找到 ApiToken：请把令牌写入同目录 .csqaq_token 或设置环境变量 CSQAQ_API_TOKEN')
    return tok


_last_call = 0.0
_last_bind = 0.0
BIND_URL = 'https://api.csqaq.com/api/v1/sys/bind_local_ip'


def _throttle():
    global _last_call
    wait = MIN_INTERVAL - (time.time() - _last_call)
    if wait > 0:
        time.sleep(wait)
    _last_call = time.time()


BIND_MAX_TRY = 3          # 单次重绑最多尝试 3 次，仍失败则等下一轮 401 再试
BIND_RETRY_WAIT = 20      # 重绑失败后的等待基数（秒），递增 20s / 40s，避开官方频率限制


def bind_current_ip(token, force=False):
    """出口 IP 变化时调用官方接口重新绑定本机 IP。
    最多尝试 BIND_MAX_TRY 次；遇 429 等失败时按 20s、40s 退避后再换绑，直到成功。"""
    global _last_bind
    if not force and time.time() - _last_bind < 31:
        return False
    for attempt in range(1, BIND_MAX_TRY + 1):
        _last_bind = time.time()
        req = urllib.request.Request(BIND_URL, data=b'{}', method='POST',
                                     headers={'ApiToken': token, 'Content-Type': 'application/json'})
        err = ''
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                d = json.loads(r.read().decode('utf-8'))
            if d.get('code') == 200:
                log(f'IP 白名单更新成功（第 {attempt}/{BIND_MAX_TRY} 次）: ' + str(d.get('data') or d.get('msg')))
                return True
            err = f"code={d.get('code')} {d.get('msg')}"
        except urllib.error.HTTPError as e:
            err = f'HTTP {e.code} ' + e.read().decode('utf-8', 'ignore')[:80]
        except Exception as e:
            err = str(e)[:80]
        log(f'IP 绑定失败（第 {attempt}/{BIND_MAX_TRY} 次）: {err}')
        if attempt < BIND_MAX_TRY:
            wait = BIND_RETRY_WAIT * attempt  # 20s、40s
            log(f'等待 {wait} 秒后重新换绑白名单 IP…')
            time.sleep(wait)
    log(f'IP 白名单连续 {BIND_MAX_TRY} 次绑定失败，稍后会自动再试')
    return False


def api_post(token, payload):
    """带节流和退避的 POST；失败返回 None"""
    data = json.dumps(payload, ensure_ascii=False).encode('utf-8')
    for attempt in range(1, MAX_RETRY + 1):
        _throttle()
        req = urllib.request.Request(
            API_URL, data=data, method='POST',
            headers={'ApiToken': token, 'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                d = json.loads(r.read().decode('utf-8'))
            if d.get('code') == 200:
                return d
            log(f'接口返回 code={d.get("code")} msg={d.get("msg")}（第 {attempt} 次）')
            if d.get('code') in (429, 503):
                time.sleep(3 * attempt)
                continue
            # 业务错误一般不重试
            return None
        except urllib.error.HTTPError as e:
            body = e.read().decode('utf-8', 'ignore')[:200]
            log(f'HTTP {e.code}（第 {attempt} 次）{body}')
            if e.code == 401 and 'IP' in body:
                # 出口 IP 可能漂移：优先尝试官方重新绑定；无论成功与否都继续重试，等出口命中已绑定 IP
                bind_current_ip(token)
                time.sleep(1.2)
                continue
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(3 * attempt)
                continue
            return None
        except Exception as e:
            log(f'请求异常 {type(e).__name__}: {str(e)[:80]}（第 {attempt} 次）')
            time.sleep(2 * attempt)
    return None


def it2norm(it):
    return {
        'id': it.get('id'),
        'name': it.get('name') or '',
        'sell': it.get('yyyp_sell_price'),
        'buy': it.get('yyyp_buy_price'),
        'shortRent': it.get('yyyp_lease_price'),
        'longRent': it.get('yyyp_long_lease_price'),
        'buffBuy': it.get('buff_buy_price'),
        'buffSell': it.get('buff_sell_price'),
    }


def fetch_cat(token, cat, per, page_size=50):
    """抓某个租赁榜前 per 条（自动翻页），返回有序 list"""
    sort_val = SORT_VALUE[cat]
    collected, page_index = [], 1
    page_size = max(1, min(page_size, per, 500))
    while len(collected) < per:
        d = api_post(token, {
            'page_index': page_index,
            'page_size': min(page_size, per - len(collected)),
            'filter': {'排序': [sort_val], **SITE_FILTER},
            'show_recently_price': False,
        })
        if not d:
            log(f'{cat} 第 {page_index} 页获取失败')
            break
        arr = (d.get('data') or {}).get('data') or []
        log(f'{cat} 第 {page_index} 页 OK: {len(arr)} 条')
        if not arr:
            break
        collected.extend(arr)
        if len(arr) < page_size:
            break
        page_index += 1
    return collected[:per]


def fetch_all(per, rounds=3):
    """抓取四个租赁榜；某榜因出口 IP 漂移/限流失败时，等其它榜抓完后再补抓（最多 rounds 轮）
    注：接口翻页结果偶尔有重复 id（去重后比 per 少 1~2 条），因此允许少量缺口；
    若某榜补抓后条数没有增长（说明已翻到底/只差重复项），不再重复消耗请求。"""
    token = load_token()
    seen = {c: {} for c in CATS}
    need = per if per < 20 else max(1, per - max(1, per // 20))  # 100 -> 95
    stalled = set()
    for rnd in range(1, rounds + 1):
        for cat in CATS:
            if len(seen[cat]) >= need or cat in stalled:
                continue
            before = len(seen[cat])
            arr = fetch_cat(token, cat, per)
            for it in arr:
                iid = str(it.get('id'))
                if iid and iid not in seen[cat]:
                    seen[cat][iid] = it2norm(it)
            log(f'{cat} 完成: {len(seen[cat])} 条（第 {rnd} 轮）')
            if before > 0 and len(seen[cat]) == before:
                stalled.add(cat)
        if all(len(seen[c]) >= need for c in CATS):
            break
        if rnd < rounds:
            log('部分榜单未完整（可能是 IP 白名单漂移/限流），稍后补抓…')
            time.sleep(3)
    complete = all(len(seen[c]) >= need for c in CATS)
    return seen, complete


def save_cache(seen):
    json.dump({'date': date.today().isoformat(), 'seen': seen},
              open(CACHE, 'w', encoding='utf-8'), ensure_ascii=False)


def in_git_repo():
    """是否在源码 Git 仓库里运行（以此决定运行时数据是否写入 .runtime/，避免改脏源码）"""
    return os.path.exists(os.path.join(BASE, '.git'))


def _atomic_write(path, text):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    os.replace(tmp, path)


def apply_injection(src, items, per, now_str, tail):
    """把 items / 更新时间 / 日志注入 HTML 文本并返回（纯函数，不落盘）；找不到 ITEMS 返回 None"""
    data_js = json.dumps(items, ensure_ascii=False, separators=(',', ':'))
    s, n = re.subn(r'const ITEMS = \[.*?\];', lambda m: 'const ITEMS = ' + data_js + ';', src, count=1, flags=re.S)
    if not n:
        return None
    snap = now_str[:10] if re.match(r'\d{4}-\d{2}-\d{2}', now_str or '') else date.today().isoformat()
    s = re.sub(r'数据快照 \d{4}-\d{2}-\d{2}', '数据快照 ' + snap, s)
    # <b> 可能带属性，用分组保留原标签属性
    s, n2 = re.subn(r'(内置饰品库 <b[^>]*>)\d+ 条(</b>)',
                    lambda m: m.group(1) + str(len(items)) + ' 条' + m.group(2), s, count=1)
    if not n2:
        s = re.sub(r'内置饰品库 <b>\d+ 条</b>', '内置饰品库 <b>' + str(len(items)) + ' 条</b>', s)
    s = re.sub(r'各前 \d+ 条去重合并', '各前 ' + str(per) + ' 条去重合并', s)
    # 写入最新更新时间（精确到秒）与最近运行日志，供页面展示
    log_js = json.dumps(tail, ensure_ascii=False).replace('</', '<\\/')
    s, n3 = re.subn(r"(?:const|let) LAST_UPDATE = '[^']*';",
                    lambda m: "let LAST_UPDATE = '" + now_str + "';", s, count=1)
    s, n4 = re.subn(r'(?:const|let) UPDATE_LOG = \[.*?\];',
                    lambda m: 'let UPDATE_LOG = ' + log_js + ';', s, count=1, flags=re.S)
    if not (n3 and n4):
        log(f'提示：页面缺少 LAST_UPDATE/UPDATE_LOG 占位（{n3}/{n4}），本次未写入更新时间与日志')
    return s


def merge_inject(seen, per, html_path=None):
    """沿用 csqaq 原生名次合并注入；返回 (是否成功, 合并后条数)

    - 显式传入 html_path：直接写入该文件（兼容旧用法与单测）；
    - 源码 Git 仓库（存在 .git）：写入 .runtime/ 下的页面与 rental_data.json，
      不修改受版本控制的 HTML，避免每次「一键更新」后 git pull 冲突；
    - 普通分发包：直接写回 HTML，离线双击也能看到最新榜单。
    """
    byid, ranks = {}, {}
    for cat in CATS:
        rk_field = RANK_KEY[cat]
        for rank, it in enumerate(list(seen.get(cat, {}).values())[:per], start=1):
            iid = str(it.get('id'))
            ranks.setdefault(iid, {})[rk_field] = rank
            cur = byid.get(iid)
            if not cur or (it.get('buffBuy') and not cur.get('buffBuy')):
                byid[iid] = it
    items = []
    for iid, it in byid.items():
        items.append({
            'name': it.get('name') or '',
            'sell': it.get('sell') if it.get('sell') is not None else '',
            'buy': it.get('buy') if it.get('buy') is not None else '',
            'rent': it.get('shortRent') if it.get('shortRent') is not None else '',
            'shortRent': it.get('shortRent') if it.get('shortRent') is not None else '',
            'longRent': it.get('longRent') if it.get('longRent') is not None else '',
            'rkShort': ranks.get(iid, {}).get('rkShort', 99999),
            'rkLong': ranks.get(iid, {}).get('rkLong', 99999),
            'rkShortA': ranks.get(iid, {}).get('rkShortA', 99999),
            'rkLongA': ranks.get(iid, {}).get('rkLongA', 99999),
        })
    if not items:
        log('无数据，跳过注入')
        return False, 0
    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    tail = read_log_tail(120)
    tail.append(f'[{now_str}] 注入成功: {len(items)} 条饰品 (四品类各前{per}去重)')

    runtime = False
    if html_path is None:
        if in_git_repo():
            runtime = True
            src_path = HTML
            html_path = RUNTIME_HTML
        else:
            src_path = HTML
            html_path = HTML
    else:
        src_path = html_path
    try:
        src = open(src_path, encoding='utf-8').read()
    except FileNotFoundError:
        log('找不到页面文件：' + src_path)
        return False, 0
    s = apply_injection(src, items, per, now_str, tail)
    if s is None:
        log('未找到 ITEMS 数组')
        return False, 0
    os.makedirs(os.path.dirname(os.path.abspath(html_path)), exist_ok=True)
    if runtime:
        _atomic_write(html_path, s)
        data = {'updatedAt': now_str, 'snap': now_str[:10], 'per': per,
                'count': len(items), 'items': items, 'log': tail}
        _atomic_write(RUNTIME_DATA, json.dumps(data, ensure_ascii=False))
        log(f'注入成功: {len(items)} 条饰品 (四品类各前{per}去重)（源码仓库模式：写入 .runtime/，未改动源码 HTML）')
        return True, len(items)
    if os.path.abspath(html_path) == os.path.abspath(HTML):
        shutil.copy(html_path, html_path + '.bak')
    _atomic_write(html_path, s)
    log(f'注入成功: {len(items)} 条饰品 (四品类各前{per}去重)')
    return True, len(items)


def main():
    ap = argparse.ArgumentParser(description='CSQAQ 租赁榜 API 更新')
    ap.add_argument('--per', type=int, default=PER, help=f'每个榜单抓取条数（默认 {PER}）')
    ap.add_argument('--dry-run', action='store_true', help='只抓取并输出预览 JSON，不改写 HTML')
    ap.add_argument('--html', default=HTML, help='目标 HTML 路径')
    args = ap.parse_args()
    per = max(1, args.per)
    log(f'=== 开始更新（API 模式，每类前 {per} 条）===')
    try:
        seen, complete = fetch_all(per)
    except Exception as e:
        log('更新异常: ' + str(e))
        return 2
    total = sum(len(seen.get(c, {})) for c in CATS)
    if total == 0:
        log('未抓到任何数据，保留原饰品库')
        return 1
    if not complete:
        log('抓取不完整（有榜单失败或条数不足），保留原饰品库')
        return 1
    save_cache(seen)
    if args.dry_run:
        merged = {}
        for cat in CATS:
            merged[cat] = list(seen.get(cat, {}).values())
        out = os.path.join(BASE, '_api_trial_merged.json')
        json.dump(merged, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        log(f'预览已写入 {os.path.basename(out)}（未改写 HTML）')
        return 0
    ok, cnt = merge_inject(seen, per, html_path=args.html)
    if not ok:
        log('未能注入 HTML，保留原饰品库')
        return 1
    log(f'=== 更新完成，共 {cnt} 件 ===')
    return 0


if __name__ == '__main__':
    sys.exit(main())
