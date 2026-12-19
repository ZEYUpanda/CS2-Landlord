# CS饰品租赁收益计算器 · CS2-Landlord

> 这是一个基于 Python 3 的计算平台，用于在 UU有品 和 CSQAQ 价格基础上的租赁收益计算，及会员增益计算。

[![Release](https://img.shields.io/github/v/release/ZEYUpanda/CS2-Landlord)](https://github.com/ZEYUpanda/CS2-Landlord/releases/latest)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-blue)](#下载与安装)

## 下载与安装

### 方式一：Windows 安装包（推荐）

1. 打开 [Releases 页面](https://github.com/ZEYUpanda/CS2-Landlord/releases/latest)；
2. 下载 `CS2-Landlord-Setup-v*.exe` 并双击安装（内置 Python，**无需电脑安装 Python**）；
3. 安装完成后勾选 “Open first-time API Token setup”，按提示粘贴**你自己的** CSQAQ ApiToken；
4. 以后从桌面 / 开始菜单的 **CS2-Landlord 计算器** 启动，在页面右上角点「⚡ 一键更新」即可。

> 也可以直接下载 `CS2-Landlord_v*.zip` 便携包，解压到固定目录后双击 `一键启动.bat`（同样内置 Python）。

**当前版本 v3.1.0 直接下载：**

- 安装包：[CS2-Landlord-Setup-v3.1.0.exe](https://github.com/ZEYUpanda/CS2-Landlord/releases/download/v3.1.0/CS2-Landlord-Setup-v3.1.0.exe)
- 便携包：[CS2-Landlord_v3.1.0.zip](https://github.com/ZEYUpanda/CS2-Landlord/releases/download/v3.1.0/CS2-Landlord_v3.1.0.zip)

### 方式二：从源码运行（macOS / Linux / 开发）

```bash
git clone https://github.com/ZEYUpanda/CS2-Landlord.git
cd CS2-Landlord

# macOS / Linux
bash 首次配置-MacLinux.sh     # 首次：粘贴自己的 CSQAQ ApiToken，自动绑定当前出口 IP
bash 一键启动.sh              # 启动本地服务并打开网页

# Windows（已安装 Python 3）
首次配置-Windows.bat
一键启动.bat
```

也可以跳过命令行配置：直接启动后在页面右上角「⚙️ API 更新设置」里粘贴 Token 并点「保存并绑定本机 IP」，效果相同。

> **API Token 怎么来？** 在 [CSQAQ 官网](https://csqaq.com/) 申请自己的 ApiToken，接口文档见 [docs.csqaq.com/api-342090738](https://docs.csqaq.com/api-342090738)。每人填写自己的 Token 即可，**不需要手动填 IP**——保存时脚本会调用官方 `bind_local_ip` 接口把当前网络的出口 IP 绑定到你的 Token。

## 功能

包含：**饰品库 / 仓库 / 参数设置 / 收益结果 / 会员增益 / 饰品大全**。

- 饰品库：调用 CSQAQ 官方 API 拉取短租租金、长租租金、短租年化、长租年化四个租赁榜各前 100 条，顺序与官网榜单一一对应；
- 我的仓库：多选加入仓库、手动改单价/数量/租金、自动保存在浏览器与本地 `warehouse.json`，关闭重开不丢；
- 收益计算：按到手比例计算日租金、年到手、年化与会员净增益，对比 V1/V2/V3 会员是否划算；
- 饰品大全：按枪 / 手套 / 刀 / 人物 / 其他分类，离线可搜索并加入仓库。

## 项目结构

```text
CS2-Landlord/
├── CS饰品租赁收益计算器.html   # 单文件前端（UI + 图表 + 内置快照，离线双击可用）
├── server.py                 # 本地 HTTP 服务（127.0.0.1:8765）：页面、一键更新、仓库持久化、Token 配置
├── auto_update.py            # 调用 CSQAQ API 抓取四个租赁榜并注入页面/运行时数据
├── configure.py              # 命令行首次配置（Token 校验 + 绑定当前 IP）
├── 一键启动.bat / .sh         # 启动本地服务并打开浏览器（推荐入口）
├── 首次配置-Windows.bat      # 首次填写 Token（Windows）
├── 首次配置-MacLinux.sh      # 首次填写 Token（macOS / Linux）
├── 每日更新-Windows.bat      # 无界面手动更新一次
├── 每日更新-MacLinux.sh
├── 设置定时任务-Windows.bat  # 每天 09:00 自动更新
├── 设置定时任务-MacLinux.sh
├── 安装依赖-Windows.bat      # 仅检查 Python（标准库即可运行，无第三方依赖）
├── 安装依赖-MacLinux.sh
├── 部署说明（必读）.txt       # 面向普通用户的部署步骤与常见问题
├── 更新说明.txt             # 每次版本更新了什么，都记在这里
├── CS2-Landlord.ico         # 安装包与桌面快捷方式图标
├── VERSION                   # 当前版本号（构建脚本默认读取）
├── scripts/build_release.py  # 构建发布包：脱敏校验、权限/换行规范化、可选内置 Python
├── installer/CS2-Landlord.iss # Inno Setup 安装包脚本
└── .github/workflows/release.yml  # push tag 时自动构建 zip + exe 并发布 Release
```

### 运行时数据不会污染源码

从 Git 克隆仓库后运行（目录里存在 `.git`）时，`一键更新` 会把最新榜单写入 `.runtime/`（已加入 `.gitignore`），`server.py` 在响应页面时动态注入数据，**不会修改受版本控制的 `CS饰品租赁收益计算器.html`**，所以下次 `git pull` 不会冲突。

普通分发包（没有 `.git`）保持原行为：更新结果直接写回 HTML，离线双击 HTML 也能看到最新榜单。

## 隐私与安全

1. **不要泄露任何人的 API Token、运行日志、缓存、仓库记录**；`.gitignore` 已忽略 `.csqaq_token`、`auto_update.log`、`.csqaq_cache.json`、`warehouse.json`、`.runtime/`、`*.bak` 等运行期文件；
2. Token 只保存在本机 `.csqaq_token`（Unix 权限 600），**不会写进 HTML、日志，也不会回传给浏览器**；
3. 保存 Token 时只会用你的 Token 绑定你自己当前网络的出口 IP，不需要填写 IP，也不会使用他人的 API 或白名单；
4. 发布前构建脚本会扫描产物，若发现本机 Token 或任何公网 IP 会中止打包；
5. 请不要把 `.csqaq_token` 文件或自己的 Token 发给任何人。

## 开发与发布

```bash
# 本地构建便携包（不含内置 Python，约 140 KB）
python scripts/build_release.py --version 3.1.0

# 带 Windows 精简 Python 的完整便携包（需要预先下载并解压 python-3.11.9-embed-amd64.zip）
python scripts/build_release.py --version 3.1.0 --python-embed path/to/python-embed

# 只生成安装包用的 build/payload，不生成 zip
python scripts/build_release.py --version 3.1.0 --python-embed path/to/python-embed --no-zip
```

**发布新版本**：修改 `VERSION`（例如 `3.1.1`）并提交 → 打 tag 并推送：

```bash
git tag v3.1.1
git push origin main v3.1.1
```

GitHub Actions 会自动在 `windows-latest` 上：

1. 下载 Python 3.11.9 embeddable 并运行 `scripts/build_release.py`，生成 `CS2-Landlord_v3.1.1.zip`（权限 / 换行 / 脱敏均规范化）；
2. 用 Inno Setup 编译 `installer/CS2-Landlord.iss`，生成 `CS2-Landlord-Setup-v3.1.1.exe`；
3. 把 zip 和 exe 一起上传到 GitHub Releases（同时保留为 Actions artifact）。

> 构建脚本会校验 ZIP 的 Unix 权限（目录 0755、`.sh` 与 `python.exe` 0755、其余 0644）和换行符（`.bat` = CRLF，其余 = LF），并清空页面内嵌的 `UPDATE_LOG`。

## 声明

- 感谢 CSQAQ 的数据库和 API 免费接口支持
- 禁止一切未经授权的商业用途
- 该脚本数据和运行结果仅作为参考，不构成任何投资建议，一切行为自负
- 如有建议或 BUG 欢迎指出，一起学习
- 邮箱：iPanda02@qq.com
- 交流群 QQ：1134024845

## 支持一下熊猫

这是一个包租公收益计算的小项目，完全免费、没有广告，熊猫一直在与 AI 斗智斗勇，作为项目经理还是觉得很有成就感的。如果这个项目为各位包租公起到了帮助，赏根竹子支持一下熊猫就好啦 🥰 大家的支持是我迭代更新的动力（Token 在燃烧 😭）

<p align="center">
  <img src="docs/sponsor-alipay.jpg" alt="支付宝收款码" width="300">
</p>
