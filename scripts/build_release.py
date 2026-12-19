#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""构建可分发的发布产物（纯 Python 标准库）。

产物：
  dist/CS2-Landlord_v<version>.zip        便携包（可选内置 Windows 精简 Python）
  build/payload/                          供 Inno Setup 制作安装包的展开目录

做的事：
1. 只收录运行所需文件（含 更新说明.txt 与 CS2-Landlord.ico 图标）；剔除 .csqaq_token / 日志 / 缓存 / 仓库 / .bak / __pycache__；
2. 清空页面里的运行日志 UPDATE_LOG（可能含出包人的出口 IP）；
3. 统一换行符：.bat 用 CRLF，.sh / .py / .html / .txt 用 LF；
4. 统一 ZIP 内 Unix 权限：目录 0755、.sh 与 python 可执行文件 0755、其余 0644，
   避免出现全局可写(0666/0777)与 .sh 丢失执行权限的问题；
5. 脱敏校验：包内不得出现本机 Token 与任何公网 IP，否则直接中止。

用法：
  python scripts/build_release.py                          # 版本取 VERSION
  python scripts/build_release.py --version 3.0.0
  python scripts/build_release.py --python-embed <python-3.11.9-embed-amd64 解压目录或 zip>
  python scripts/build_release.py --no-zip                 # 只生成 build/payload（供安装包）
"""
import argparse
import hashlib
import os
import re
import shutil
import sys
import tempfile
import time
import zipfile

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = 'CS饰品租赁收益计算器.html'

# 进包文件（仓库根目录下的相对路径）
FILES = [
    HTML,
    'server.py',
    'auto_update.py',
    'configure.py',
    '一键启动.bat',
    '一键启动.sh',
    '首次配置-Windows.bat',
    '首次配置-MacLinux.sh',
    '安装依赖-Windows.bat',
    '安装依赖-MacLinux.sh',
    '每日更新-Windows.bat',
    '每日更新-MacLinux.sh',
    '设置定时任务-Windows.bat',
    '设置定时任务-MacLinux.sh',
    '部署说明（必读）.txt',
    '更新说明.txt',
]

# 二进制素材（原样复制，不改换行、不做文本脱敏扫描）
BINARY_FILES = [
    'CS2-Landlord.ico',
]

PKG_ROOT = 'CS2-Landlord'
FORBIDDEN_NAMES = [
    '.csqaq_token', '.csqaq_token.tmp', '.csqaq_cache.json', 'auto_update.log',
    'warehouse.json', 'warehouse.json.tmp', '_api_trial_merged.json',
]

IPV4 = re.compile(r'(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])')
TEXT_EXT = {'.py', '.html', '.txt', '.sh', '.bat', '.md', '.json', '.iss'}


def is_local_ip(ip):
    parts = [int(x) for x in ip.split('.')]
    if any(p > 255 for p in parts):
        return True  # 不是合法 IP，当作普通数字忽略
    if parts[0] in (0, 10, 127) or parts[0] >= 224:
        return True
    if parts[0] == 192 and parts[1] == 168:
        return True
    if parts[0] == 172 and 16 <= parts[1] <= 31:
        return True
    if parts[0] == 169 and parts[1] == 254:
        return True
    return False


def read_token():
    tok = os.environ.get('CSQAQ_API_TOKEN', '').strip()
    if tok:
        return tok
    for p in (os.path.join(ROOT, '.csqaq_token'),):
        try:
            return open(p, encoding='utf-8').read().strip()
        except Exception:
            pass
    return ''


def sanitize_html(src):
    """清空页面内嵌运行日志，保留其余功能与数据"""
    s, n = re.subn(r'(?:let|const) UPDATE_LOG = \[.*?\];', 'let UPDATE_LOG = [];', src, count=1, flags=re.S)
    if not n:
        raise SystemExit('✗ 未找到页面里的 UPDATE_LOG 数组，打包中止')
    return s


def scan_text(name, text, token):
    hits = []
    if token and token in text:
        hits.append('包含本机 API Token')
    pub = sorted({ip for ip in IPV4.findall(text) if not is_local_ip(ip)})
    if pub:
        hits.append('包含公网 IP: ' + ', '.join(pub[:8]))
    if hits:
        raise SystemExit('✗ 脱敏校验失败 [%s]：%s\n  已中止打包，未生成产物。' % (name, '；'.join(hits)))


def normalize_newlines(name, text):
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    if name.lower().endswith('.bat'):
        return text.replace('\n', '\r\n')
    return text


def collect_sources(token):
    """读取、清洗、校验源码文本；返回 {filename: (text, mode)}"""
    missing = [f for f in FILES + BINARY_FILES if not os.path.exists(os.path.join(ROOT, f))]
    if missing:
        raise SystemExit('✗ 缺少文件：' + ', '.join(missing))
    out = {}
    for fn in FILES:
        with open(os.path.join(ROOT, fn), encoding='utf-8', newline='') as f:
            src = f.read()
        if fn == HTML:
            src = sanitize_html(src)
        src = normalize_newlines(fn, src)
        scan_text(fn, src, token)
        if fn.lower().endswith('.sh'):
            mode = 0o755
        elif fn.lower().endswith('.bat'):
            mode = 0o644
        else:
            mode = 0o644
        out[fn] = (src, mode)
    return out


def copy_python_embed(src, dst):
    """复制内置 Python（目录或 zip）到 dst；返回文件数"""
    tmp = None
    try:
        zip_path = None
        if os.path.isdir(src):
            src_dir = src
        elif os.path.isfile(src):
            tmp = tempfile.mkdtemp(prefix='pyembed_')
            with zipfile.ZipFile(src) as z:
                z.extractall(tmp)
            src_dir = tmp
            zip_path = src
        else:
            raise SystemExit('✗ --python-embed 路径不存在：' + src)
        os.makedirs(dst, exist_ok=True)
        n = 0
        for base, dirs, files in os.walk(src_dir):
            rel = os.path.relpath(base, src_dir)
            out_dir = dst if rel == '.' else os.path.join(dst, rel)
            os.makedirs(out_dir, exist_ok=True)
            for fn in files:
                shutil.copy2(os.path.join(base, fn), os.path.join(out_dir, fn))
                n += 1
        print('  · 内置 Python：%d 个文件（来自 %s）' % (n, os.path.basename(src)))
        return n
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)


def zip_mode_for(arc):
    """按后缀决定 zip 内 Unix 权限"""
    low = arc.lower()
    if low.endswith('/'):
        return 0o755, True
    if low.endswith('.sh'):
        return 0o755, False
    if low.endswith(('.exe',)):
        return 0o755, False
    if '/python/' in low and low.endswith(('python.exe', 'pythonw.exe')):
        return 0o755, False
    return 0o644, False


def add_zip_dir(zf, arc):
    zi = zipfile.ZipInfo(arc.rstrip('/') + '/', date_time=time.localtime()[:6])
    zi.create_system = 3
    zi.external_attr = (0o040755 << 16) | 0x10
    zi.compress_type = zipfile.ZIP_STORED
    zf.writestr(zi, b'')


def add_zip_file(zf, arc, data):
    mode, _ = zip_mode_for(arc)
    zi = zipfile.ZipInfo(arc, date_time=time.localtime()[:6])
    zi.create_system = 3
    zi.external_attr = ((0o100000 | mode) << 16)
    zi.compress_type = zipfile.ZIP_DEFLATED
    zf.writestr(zi, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)


def verify_zip(zip_path, token):
    with zipfile.ZipFile(zip_path) as z:
        names = z.namelist()
        if not any(n.endswith('/' + HTML) for n in names):
            raise SystemExit('✗ 分发包缺少主页面')
        for n in names:
            low = n.lower()
            for bad in FORBIDDEN_NAMES:
                if low.endswith('/' + bad) or low.endswith(bad) or ('/' + bad + '.') in low:
                    raise SystemExit('✗ 分发包内出现禁止文件：' + n)
            if n.endswith('/'):
                continue
            ext = os.path.splitext(n)[1].lower()
            if ext in TEXT_EXT:
                text = z.read(n).decode('utf-8', 'ignore')
                scan_text('zip:' + n, text, token)
            if n.endswith('/' + HTML):
                text = z.read(n).decode('utf-8', 'ignore')
                if 'let UPDATE_LOG = [];' not in text:
                    raise SystemExit('✗ 页面内嵌运行日志未清空')


def build_zip(base_dir, out_path, token):
    tmp = out_path + '.tmp'
    if os.path.exists(tmp):
        os.remove(tmp)
    files = []
    for root, dirs, fnames in os.walk(base_dir):
        dirs.sort()
        for fn in sorted(fnames):
            full = os.path.join(root, fn)
            rel = os.path.relpath(full, base_dir).replace(os.sep, '/')
            files.append((rel, full))
    with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        add_zip_dir(zf, PKG_ROOT + '/')
        # 记录已添加的目录，保证父目录条目存在
        added_dirs = set([PKG_ROOT + '/'])
        # 先目录后文件
        for rel, _ in files:
            parts = rel.split('/')[:-1]
            cur = PKG_ROOT
            for part in parts:
                cur += '/' + part
                if cur + '/' not in added_dirs:
                    add_zip_dir(zf, cur + '/')
                    added_dirs.add(cur + '/')
        for rel, full in files:
            arc = PKG_ROOT + '/' + rel
            with open(full, 'rb') as f:
                data = f.read()
            add_zip_file(zf, arc, data)
    verify_zip(tmp, token)
    os.replace(tmp, out_path)


def main():
    ap = argparse.ArgumentParser(description='构建 CS2-Landlord 发布包')
    ap.add_argument('--version', default='')
    ap.add_argument('--python-embed', default='', help='Windows 精简 Python 目录或 zip（如 python-3.11.9-embed-amd64）')
    ap.add_argument('--out-dir', default=os.path.join(ROOT, 'dist'))
    ap.add_argument('--payload-dir', default=os.path.join(ROOT, 'build', 'payload'))
    ap.add_argument('--no-zip', action='store_true', help='只生成 payload 目录，不生成 zip')
    args = ap.parse_args()

    version = args.version.strip()
    if not version:
        vp = os.path.join(ROOT, 'VERSION')
        version = open(vp, encoding='utf-8').read().strip() if os.path.exists(vp) else ''
    version = version.lstrip('vV')
    if not re.fullmatch(r'\d+\.\d+(\.\d+)?', version):
        raise SystemExit('✗ 版本号不合法：' + repr(version))
    token = read_token()

    print('== 构建 CS2-Landlord v%s ==' % version)
    sources = collect_sources(token)

    payload = args.payload_dir
    if os.path.isdir(payload):
        shutil.rmtree(payload)
    os.makedirs(payload, exist_ok=True)
    for fn in FILES:
        text, _ = sources[fn]
        with open(os.path.join(payload, fn), 'w', encoding='utf-8', newline='') as f:
            f.write(text)
    # 二进制素材原样复制
    for fn in BINARY_FILES:
        shutil.copy2(os.path.join(ROOT, fn), os.path.join(payload, fn))

    has_python = False
    if args.python_embed:
        copy_python_embed(args.python_embed, os.path.join(payload, 'python'))
        has_python = True

    # payload 里再查一遍文本
    for fn in FILES:
        scan_text('payload:' + fn, open(os.path.join(payload, fn), encoding='utf-8', newline='').read(), token)
    print('✓ payload 就绪：%s（%d 个文件%s）' % (payload, len(FILES) + len(BINARY_FILES), ' + 内置 Python' if has_python else ''))
    if args.no_zip:
        return 0

    os.makedirs(args.out_dir, exist_ok=True)
    zip_path = os.path.join(args.out_dir, 'CS2-Landlord_v%s.zip' % version)
    build_zip(payload, zip_path, token)
    size = os.path.getsize(zip_path)
    sha = hashlib.sha256(open(zip_path, 'rb').read()).hexdigest()[:16]
    with zipfile.ZipFile(zip_path) as z:
        nfiles = sum(1 for i in z.infolist() if not i.filename.endswith('/'))
        bad = []
        for i in z.infolist():
            mode = (i.external_attr >> 16) & 0o7777
            if i.filename.endswith('/'):
                if mode != 0o755:
                    bad.append((i.filename, oct(mode)))
            elif mode not in (0o644, 0o755) or mode & 0o002:
                bad.append((i.filename, oct(mode)))
        if bad:
            raise SystemExit('✗ zip 权限异常：' + str(bad[:3]))
    print('✓ 便携包：%s（%.0f KB，%d 个文件，SHA256 %s…）' % (os.path.relpath(zip_path, ROOT), size / 1024, nfiles, sha))
    print('  已清空内嵌运行日志；已校验不含 Token、公网 IP、日志、缓存、仓库与 .bak；')
    print('  zip 权限已规范（目录 0755 / .sh 0755 / 其余 0644），换行符已规范（bat=CRLF，其余=LF）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
