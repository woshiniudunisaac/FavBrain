# ⚡ FavBrain（收藏大脑）

[English](./README.md) | **简体中文**

> **别再让 700+ 收藏夹吃灰——在本地将跨平台书签、文章、视频、长播客与 GitHub Stars 转化为结构化知识与可执行的 AI Agent Skills（`SKILL.md`），闲置 0 Token 消耗。**

[![Release v0.3.0](https://img.shields.io/badge/release-v0.3.0-orange.svg)](https://github.com/woshiniudunisaac/FavBrain/releases)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](./LICENSE)
[![零核心依赖](https://img.shields.io/badge/%E6%A0%B8%E5%BF%83%E4%BE%9D%E8%B5%96-0%20(%E7%BA%AF%E6%A0%87%E5%87%86%E5%BA%93)-brightgreen.svg)](#5-%E5%88%86%E9%92%9F%E5%BF%AB%E9%80%9F%E4%B8%8A%E6%89%8B)

![FavBrain 本地中文工作台](docs/assets/favbrain-workbench-zh.png)

![FavBrain 结构化笔记与技能详情](docs/assets/favbrain-skill-detail-zh.png)

> 觉得顺手欢迎右上角点个 ⭐ Star 防走丢，后续发新版第一时间可见。

---

## 双入口选择（快速上手）

### 💿 Tauri v2 独立原生桌面版（首发聚焦抖音 + 小红书 · 零 Python · 零假数据）

想要真正的独立原生桌面窗口（~8–15 MB、不跳浏览器、零 Python 运行时依赖）？直接前往 **[GitHub Releases](https://github.com/woshiniudunisaac/FavBrain/releases)** 下载最新 **v0.3.0 原生客户端**：

- **干净 0 假数据首次启动 + 3 步配置向导**：开箱不塞 Mock 数据，3 步选定 ① **免费桥接模式**（0 API Key，一键复制给豆包/Kimi/DeepSeek 网页并粘贴写回）、② **一键全自动 BYOK**（内置火山方舟豆包 / DeepSeek / OpenAI 兼容预设 + 测试连通，Key 仅本机 `chmod 600` 保存）或 ③ **Agent 宿主模式**（本地 `~/FavBrain-Vault/` + `SKILL.md`）。
- **菜单栏托盘常驻 + 可开关剪贴板感知条**：开启后复制抖音/小红书分享链接，顶部轻提示「一键入夹」，你点一下才存。
- **macOS（Apple Silicon `.dmg`）**：下载 `FavBrain-v0.3.0-macos-arm64.dmg` → 将 `FavBrain.app` 拖入 `Applications（应用程序）` → 双击即开原生暖纸工作台。
  - **macOS 首次打开 5 秒放行说明**（开源免费版未购买苹果付费公证证书）：对 `FavBrain.app` 点 **右键 → 打开**，或在「系统设置 → 隐私与安全性」点击 **仍要打开**，或在终端执行一行命令：
    ```bash
    xattr -cr /Applications/FavBrain.app
    ```
- **Windows（x64 `.exe` / `.msi`）**：下载 `FavBrain-v0.3.0-windows-x64-setup.exe`（或 `.msi`）→ 双击安装运行（若弹出 SmartScreen 提示，点击「更多信息 → 仍要运行」即可）。

> **本地优先 · 严守 0 爬虫红线**：数据 100% 存于本机 SQLite（WAL + FTS5）与 `~/FavBrain-Vault/`（Obsidian 直接打开）；抖音支持检测本机 `douyin-open-cli` 一键拉取，小红书严守 0 爬虫不偷 Cookie 红线。

按你的使用习惯任选其一——所有版本共享同一套 **「轻量 Skill 五步闭环：拿收藏 → 语音转文字 → 结构化核查 → 播客深度拆解 → 蒸馏 Skill」**，且随时无缝升级：

| 对比维度 | ⚡ 轻量纯 Skill 版（10 秒零安装，首选） | 🖥️ 完整本地工作台版 |
|---|---|---|
| **安装门槛** | **零安装、仅 1 个文件**（`skills/favbrain/SKILL.md`） | Python 3.11+（`pip install -e .`），零核心依赖 |
| **适用人群** | 想 10 秒体验的 AI Agent 用户 / 网页聊天小白（< 100 条收藏） | 深度收藏重度用户（百条至上万条）、播客视频党 |
| **存储方式** | 纯文本 Markdown 知识库（`~/FavBrain-Vault/`） | SQLite WAL + FTS5 全文检索（`~/.favbrain/favbrain.sqlite3`） |
| **核心能力** | 五步闭环（拿收藏/生态桥接、离线转写、事实与软广核查、播客深度拆解、蒸馏 `SKILL.md`） | 包含轻量版全部能力 + **本地 Web UI**、**批量导入**、**Ollama 本地批跑**、**只读 MCP** |
| **闲置开销** | **0 Token、无常驻进程、无数据库** | **0 Token**，仅本地 `127.0.0.1:8765` |

### ⚡ 入口 A：10 秒轻量纯 Skill 版（不装 Python、不起服务）

- **AI Agent 一行安装**（支持 Claude Code / Cursor / Codex / Antigravity / OpenClaw）：
  ```bash
  npx skills add woshiniudunisaac/FavBrain
  ```
- **或单文件手动放入**：直接复制 [`skills/favbrain/SKILL.md`](./skills/favbrain/SKILL.md) 到你的 Agent 技能目录即可使用。
- **完全不会命令行？小白直接复制提示词**：打开 [`skills/favbrain/references/quick-prompt-cn.md`](./skills/favbrain/references/quick-prompt-cn.md)，复制约 250 字提示词粘贴进 **豆包 / Kimi / ChatGPT / Claude 网页版** 立即可用。

*收藏超过 ~100 条、需要本地网页界面 / SQLite FTS5 / 离线 Whisper / MCP？请看下方 [入口 B：5 分钟完整本地工作台](#5-分钟快速上手)。*

---

## 🐣 非程序员 / 小白 3 分钟避坑指南（高频卡点 FAQ）

> **不知道怎么开口？直接把下面这句「破冰口令」连同仓库链接发给 WorkBuddy / Claude / Cursor / ChatGPT：**
> ```text
> 帮我看懂这个仓库（https://github.com/woshiniudunisaac/FavBrain），先按【10 秒纯 Skill 轻量版】带我跑通 1 条收藏，不要一上来让我配 API Key 或装 Docker。
> ```

### 1. 「发给 AI 还是自己看？拿到这个仓库第一步怎么做？」
**不用自己硬啃代码，直接把仓库链接发给 AI 就对了。** 把这个仓库地址和上面的破冰口令一起粘贴给 **WorkBuddy / Claude / Cursor / ChatGPT / 豆包 / Kimi**，让 AI 先用「10 秒纯 Skill 轻量版」带你整理第 1 条收藏，跑通感觉后再决定要不要装完整本地工作台。

### 2. 「这是个网页，还是装在 WorkBuddy / AI 里的？」
一句话讲清分工：**本地网页（`http://127.0.0.1:8765`）只是给人翻看、搜索和点选的「目录面板」；真正干活（读收藏、去水、核查软广、拆结构、蒸馏 `SKILL.md`）的是你正在聊天的 AI。** 如果你只用入口 A（轻量纯 Skill 版），甚至不用打开网页，AI 会直接帮你在本地整理成清晰的 Markdown 文件夹（`~/FavBrain-Vault/`）。

### 3. 「手机里点的收藏能用吗？为什么 AI 说只能在电脑打开？」
**完全能用！「手机收藏 + 电脑整理」本来就是连通的，并不是手机收藏不能用。** 你在手机小红书 / 抖音 / B 站照常点收藏（数据保存在你的平台云端账号里）；电脑端只是用来打开本地目录网页，或者让电脑上的 AI 帮你批量读取、整理这些云端收藏。

### 4. 「每次都要手动复制链接点 Add 吗？能不能点完收藏就全自动？」
按你的熟练度分两档，千万别一上来给自己上难度：
- **新手先跑 A 档（0 门槛、0 风险，强烈推荐）**：先从手机收藏夹挑出最近最想学透的 **3~5 条精华链接**（或直接复制正文、浏览器导出的书签清单）贴给 AI，10 秒就能看到效果；
- **进阶再上 B 档（全自动同步）**：用顺手之后，再按需接入社区开源插件（比如 [`xpzouying/xiaohongshu-mcp`](https://github.com/xpzouying/xiaohongshu-mcp)）扫码登录；接好后手机上点完收藏，电脑 AI 就能自动拉取整理，不用手动一条条贴链接。

### 5. 「什么是 MCP？它跟小红书“端口”是一回事吗？」
大白话讲：**MCP 不是小红书专属端口，它是 AI 世界的「USB-C 通用插口协议」。** 小红书、抖音、GitHub、本地文件各有各的开源插件，只是大家都按同一套 MCP 接口插到 AI 上——你给 AI 装上哪个插件，AI 就能直接调用哪个平台（FavBrain 自带的 `favbrain mcp` 也是同理，让编程助手能直接读你的本地收藏库）。

### 6. 「装 `xiaohongshu-mcp` 时弹出“登录器（xiaohongshu-login）”安全吗？难装吗？」
跟你说句大实话：
- **安不安全**：`xiaohongshu-login` 是社区开源插件 `xiaohongshu-mcp` 自带的扫码弹窗工具，用来获取一次你自己的登录态，**不是木马**（FavBrain 主仓本身不碰任何账号密码和 Cookie）；
- **难不难装**：对程序员大约 3 分钟；但对没碰过命令行或 Docker 的新手来说**确实容易卡住**（需要装 Docker 或二进制程序 + 改 `mcp.json` + 扫码）。万一卡住完全不用硬磕，退回上面的 A 档直接贴链接，一样能吃透 90% 的价值；
- **两条必看避坑**：① **不要和电脑网页版小红书同时登录同一个账号**（会互相踢掉线）；② 小红书对高频拉取比较敏感，**建议先用小号测试、不要短时间猛刷**，平时只整理几条精华的话，直接把链接贴给 AI 最省心。

### 7. 「WorkBuddy 弹出红字『是否允许模型访问敏感凭证』，是不是泄密了？以及为什么说免费版一次只能跑 5~10 条？」
- **关于红字安全弹窗**：这是客户端安全扫描看到仓库里的 `.env.example` 配置模板触发的**误报**。`.env.example` 只是一份空配置模板，里面没有任何真实密码或密钥；**`v0.1.3` 已彻底清空所有会触发扫描误报的示例 token 字符串**，放心即可（唯一要注意的是：如果你以后复制出了 `.env` 并填了自己的真实 Key，不要把 `.env` 发给别人）。
- **关于为什么每次只建议跑 5~10 条 & 3 种零焦虑批跑选择**：聊天窗一次塞太多条会撑爆上下文，导致 AI 偷懒敷衍或撞到免费额度上限。你可以按需三选一：
  1. **免费对话窗（0 元，日常首选）**：每次精选 **3~5 条**（最多 5~10 条）发给 AI，思考质量最高；
  2. **本机免费 Ollama（无限量、0 元）**：想一口气清理上百条旧收藏时，设置 `FAVBRAIN_PROVIDER=ollama` 即可离线免费批跑；
  3. **低价 API Key（几毛钱跑百条）**：比如 DeepSeek / 硅基流动，配合**本机免费离线 Whisper** 转写长音频/视频，处理 100 条收藏通常不到 1 元。

### 🪟 Windows 电脑 + 腾讯 WorkBuddy 专属防翻车指南
- **一键发给 Windows 版 WorkBuddy 的防翻车口令**（明确告诉它你的系统和首选方案）：
  ```text
  帮我看懂这个仓库（https://github.com/woshiniudunisaac/FavBrain）。我用的是 Windows 电脑 + WorkBuddy：请先按【10 秒纯 Skill 轻量版】带我跑通 1 条收藏；如果后面要本地安装，统一用 python 和 .env 文件配置，不要让我装 Docker。
  ```
- **Windows 命令对照（强烈推荐写 `.env` 文件，省去记 PowerShell / CMD 差异）**：
  ```powershell
  python -m venv .venv
  .venv\Scripts\activate
  pip install -e .
  ```
  配置模型直接复制 `.env.example` 为 `.env` 填写最省心；如果需要在 PowerShell 临时指定本机 Ollama：
  ```powershell
  $env:FAVBRAIN_PROVIDER="ollama"
  $env:FAVBRAIN_MODEL="qwen2.5:14b"
  favbrain process
  ```
- **Windows 语音 / 视频离线转写**：Mac（Apple Silicon）用 `mlx-whisper`（`pip install "favbrain[apple-silicon]"`）；**Windows 请用 `faster-whisper`（`pip install "favbrain[transcribe]"`）或 `openai-whisper`**，再装个 `ffmpeg`（PowerShell 运行 `winget install Gyan.FFmpeg`）即可离线 0 元转写。
- **Windows 接 `xiaohongshu-mcp` 避坑**：没装 Docker Desktop 的小白**不要硬装 Docker**——若确实需要自动同步，直接去 `xpzouying/xiaohongshu-mcp` 的 GitHub Releases 下载 Windows 预编译程序（`xiaohongshu-mcp-windows-amd64.exe` + `xiaohongshu-login-windows-amd64.exe`）；**更推荐新手先不装 MCP**，直接挑 3~5 条精华链接贴给 WorkBuddy 跑通闭环。

> 💡 **别慌，卡住非常正常：** 大多数人点完收藏就再也没打开过，你已经是在动手搭自己的 AI 知识工作流了。如果在上手中遇到新的卡点，欢迎随时去 [GitHub Issues](https://github.com/woshiniudunisaac/FavBrain/issues) 告诉我们，我们会持续把避坑经验补进这份指南。

---

## 为什么做 FavBrain（收藏大脑）？

绝大多数收藏夹都是「只进不出」的吃灰墓地。**FavBrain（收藏大脑）**是一个 **100% 本地运行、零核心依赖的 Python 知识工作台**：

1. **合规多源导入**：支持公开 URL（内置严格 SSRF 防护）、Chrome/Safari/Edge 书签 HTML、X 离线书签 JSON（完整保留 `note_tweet` 长文、`quoted_tweet` 与 X Article）、官方 `gh` CLI（`gh api user/starred`）、官方 `douyin-open-cli` JSON 与 Markdown 收件箱。
2. **本地零 Token 转写**：字幕优先（0 MB 下载）；无字幕长音频采用 5 分钟切片防 OOM 策略调用本地 `mlx-whisper` / `faster-whisper`，`finally` 保证临时音视频 `0 MB` 残留，转写稿原子压缩归档为 `.md.gz`。
3. **模块化 Pattern + 异步队列流水线（借鉴 Fabric & Karakeep）**：支持 `--queue` 毫秒级秒收进队（`queued -> processing -> ready / failed` 原子状态机 + 失败重试），并按可插拔 **Pattern**（`default`、`extract_wisdom`、`viral_teardown`、`fact_check`、`skill_distill` 及自定义 `~/.favbrain/patterns/<name>.md`）拆解并 **一键蒸馏独立 `SKILL.md`**（兼容 Cursor / Claude Code / Codex / OpenClaw）。
4. **三位一体访问**：现代本地 **Web 工作台**（`127.0.0.1:8765`）、AI 原生 **CLI**、以及默认只读 **MCP Server**。

---

## 系统架构

```mermaid
flowchart LR
    A["公开 URL 与离线导出\n(网页/YouTube/B站/播客/\nGitHub gh CLI/X JSON/书签HTML)"] --> B["favbrain.ingest\n(SSRF 防护 + --queue 秒收入队)"]
    B --> C["favbrain.transcribe\n(字幕优先 + 5分钟切片 Whisper\n-> 原子 .md.gz <= 4 MiB)"]
    B --> D[("SQLite WAL + FTS5\n队列: queued->processing->ready|failed\n~/.favbrain/favbrain.sqlite3")]
    C --> D
    P["favbrain.patterns\n(内置 5 Pattern + ~/.favbrain/patterns/*.md)"] --> E["favbrain.ai_engine (BYOK)\n1. 智能归类 (严格尊重 folder_locked=1)\n2. Pattern 拆解 / 事实核查 / 钩子拆解\n3. SKILL.md 技能蒸馏"]
    D --> E
    E --> D
    E --> F["导出标准 Agent Skills\n~/.favbrain/skills/<slug>/SKILL.md"]
    D --> G["本地 Web 工作台\nhttp://127.0.0.1:8765"]
    D --> H["CLI 命令行\nfavbrain add --queue / analyze / process"]
    D --> I["MCP Server\nJSON-RPC 2.0 over stdio"]
```

---

## 模块化 Pattern 管道与秒收队列（Fabric + Karakeep 架构升级）

### 1. 借鉴 Fabric：可插拔 Pattern 拆解管道
既可使用内置 5 套高频 Pattern，也可直接把任意 Markdown 提示词放进 `~/.favbrain/patterns/<name>.md` 即插即用：

| Pattern | 适用场景 | 核心输出结构 |
|---|---|---|
| `default` | 通用五步闭环（默认） | 智能路由摘要 + 事实核查 + 结构拆解 + 条件蒸馏 `SKILL.md` |
| `extract_wisdom` | 长文/深度观点提纯 | `Core Insights` / `Counter-Intuitive Ideas` / `Verbatim Quotes` / `Actionable Items` |
| `viral_teardown` | 短视频/爆款图文拆解 | `Opening Hook Mechanics` / `Pacing & Structure Rhythm` / `Emotional Triggers` / `Reusable Template` |
| `fact_check` | 事实核查与软广排雷 | `Trust Verdict` / `Verifiable Facts vs. Opinions` / `Reasoning Gaps` / `Promo Signals` |
| `skill_distill` | 方法论直接转技能 | 强制输出工作流蓝图并导出独立 `SKILL.md` |

```bash
favbrain patterns                               # 列出内置与自定义 ~/.favbrain/patterns/*.md
favbrain analyze 1 --pattern extract_wisdom     # 按指定 Pattern 重拆已有收藏
```

### 2. 借鉴 Karakeep：极速秒收 + 后台加工队列
丢进链接毫秒级落库返回（不阻塞等待抓取或模型推理），再串行批量加工，单条异常绝不拖垮整批并支持一键重试：

```text
favbrain add <url> --queue  ──▶  [queued] ──▶ [processing] ──▶ [ready]
                                                   │
                                                   └──(异常写入 last_error)──▶ [failed]
                                                                                  │
                                    favbrain process --retry-failed ──────────────┘
```

- `favbrain add https://example.org/post --queue --pattern extract_wisdom`：完成 SSRF 校验后毫秒级入队（`status=queued`）。
- `favbrain queue`：查看 `queued / processing / ready / partial / failed` 队列分布及失败原因。
- `favbrain process --limit 20 --retry-failed`：延迟补抓网页内容、串行运行 AI 并重试失败/部分成功条目。
- **Web API & 工作台**：提供 `GET /api/patterns`、`GET /api/queue`、`POST /api/queue/process`，界面顶部与详情页可直接切换 Pattern 并一键 **Process Queue / Retry Failed**。
- **强制蒸馏与 CLI 退出码约定**：`--pattern skill_distill` 始终会生成并导出 `SKILL.md`（不受 `--no-auto-distill` 跳过限制）。CLI 退出码：`0` = 全部成功；`1` = 运行期/Pattern 异常或批处理存在 `partial`/`failed`；`2` = 非法参数组合或 `--limit` 越界（如 `0` 或负数）。

---

## 5 分钟快速上手

核心运行仅依赖 Python 3.11+ 标准库，无需 C++ 编译环境，Mac / Linux / Windows 开箱即用。

### 1. 克隆并安装

```bash
git clone https://github.com/woshiniudunisaac/FavBrain.git
cd FavBrain
pip install -e .
```

*（也支持免安装直接运行：`python3 -m favbrain --help`）*

### 2. 一键初始化 Demo 数据（无需 API Key 即可体验）

```bash
# 中文演示样例（含小红书 / 抖音 / GitHub 零隐私虚拟收藏与已蒸馏 SKILL.md）
favbrain init --demo --lang zh

# 如需英文演示样例：favbrain init --demo
```

该命令会在 `~/.favbrain/` 下创建本地 SQLite FTS5 数据库，写入 3 条 100% 合成零隐私演示收藏，并自动蒸馏出 1 份标准 `SKILL.md`。Web 界面支持原生中英双语（自动跟随系统语言 + 右上角一键切换 `EN / 中文`），并置前展示 **小红书 / 抖音 / B站 / 播客 / GitHub** 筛选标签。

### 3. 启动本地 Web 工作台

```bash
favbrain serve
# 浏览器打开 http://127.0.0.1:8765（或 ?lang=zh / ?lang=en 指定语言）
```

也可以直接在终端秒搜：

```bash
favbrain search "SQLite"
```

### 如何更新到最新版
- **完整本地工作台版**：在仓库目录执行 `git pull && pip install -e .`（原有 `~/.favbrain/` 数据完整保留）。
- **轻量纯 Skill 版**：执行 `npx skills update`，或重新复制最新的 [`skills/favbrain/SKILL.md`](./skills/favbrain/SKILL.md)。

---

## 可选生态集成：一键打通全平台收藏自动同步

> **安全边界声明**：FavBrain 主仓始终保持 **0 爬虫、0 私密 Cookie、不绕过验证码/登录墙**；是否安装下列社区生态工具完全由你自行决定。

如果你本机已经安装了以下社区高星工具或官方 CLI，无论是使用轻量 `SKILL.md`（Agent 按需自动调用）还是完整版 CLI，都可以把拉取结果直接喂进 FavBrain 完成五步闭环：

| 平台 / 来源 | 推荐外部工具（可选） | 接入 FavBrain 方式 |
|---|---|---|
| **跨平台网页 / 社媒 / 播客** | [`Agent-Reach`](https://github.com/Panniantong/Agent-Reach) | 在 Agent 中直接触发 `favbrain` Skill，自动调用本机 `Agent-Reach` 拉取公开内容并沉淀归档 |
| **小红书收藏 / 笔记** | [`xiaohongshu-mcp`](https://github.com/xpzouying/xiaohongshu-mcp) | 通过 MCP 读取收藏笔记后直接交由 `favbrain` Skill 结构化核查并蒸馏技能 |
| **抖音开放平台收藏** | 官方 `douyin-open-cli` | 导出 JSON 后执行 `favbrain import-douyin-json ~/Downloads/douyin-open.json`（或由 Agent 直接读取） |
| **GitHub Stars** | 官方 `gh` CLI（`gh api user/starred`） | 执行 `favbrain import-github --limit 100` 一键导入并做工程拆解 |

---

## 大批量整理如何省钱 / 零 API 费（WorkBuddy & 本地批量）

1. **WorkBuddy / 聊天窗口增量整理（推荐日常节奏）**：单次发送 **5–10 条** 收藏，既避免撑爆上下文导致总结敷衍，又能让高阶模型保持高信噪比。
2. **百条以上旧收藏清库：0 元本机 Ollama 批跑**：长音频由本机离线 `mlx-whisper` / `faster-whisper` 转写（0 云端费），文本整理直接走免费本机 Ollama，闲置 0 Token：
   ```bash
   # 先启动本机 Ollama 并拉取模型：ollama pull qwen2.5:14b
   favbrain import-inbox ~/FavBrain-Vault/topics/
   FAVBRAIN_PROVIDER=ollama FAVBRAIN_MODEL=qwen2.5:14b favbrain process
   ```
3. **无高配显卡？低价云端 DeepSeek / OpenAI 兼容方案**：几毛钱即可跑完上百条积压收藏：
   ```bash
   FAVBRAIN_PROVIDER=openai \
   FAVBRAIN_BASE_URL=https://api.deepseek.com/v1 \
   FAVBRAIN_API_KEY="<填入你的 DeepSeek Key>" \
   FAVBRAIN_MODEL=deepseek-chat \
   favbrain process
   ```
4. **渐进式清库策略**：不必一次性导入几千条陈年链接——优先挑最近 20–50 条高价值收藏跑通闭环，确认标签与 `SKILL.md` 风格顺手后再分批增量导入。

---

## 模型适配（BYOK — 自带模型）

复制 `.env.example` 为 `.env` 即可接入任意主流模型。未配置密钥时默认降级为离线确定性 `mock` 模式，方便零成本体验完整功能。

| 提供商 | 环境变量 | 说明 |
|---|---|---|
| **Ollama（本地免费）** | `FAVBRAIN_PROVIDER=ollama`, `FAVBRAIN_MODEL=qwen2.5:14b` | 100% 本地离线推理，默认连接 `http://localhost:11434/v1` |
| **OpenAI / DeepSeek / OpenRouter / Moonshot / Qwen** | `FAVBRAIN_API_KEY`, `FAVBRAIN_BASE_URL`, `FAVBRAIN_MODEL` | 兼容所有 OpenAI `/v1/chat/completions` 接口 |
| **Anthropic Claude** | `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | 原生 Anthropic Messages API |
| **Google Gemini** | `GEMINI_API_KEY`, `GEMINI_MODEL` | 原生 Gemini REST API |
| **自定义本地 CLI** | `FAVBRAIN_CLI_CMD` | 通过 stdin/stdout 对接任意本地命令行模型 |
| **离线 Mock（默认兜底）** | `FAVBRAIN_PROVIDER=mock` | 无需密钥，开箱体验完整 UI 与流程 |

---

## 接入 AI 编程助手（MCP Server）

`favbrain mcp` 默认以**只读模式**通过 JSON-RPC 2.0 stdio 暴露工具（传入 `--allow-write` 可解锁 `process_queue`）：
- `search_stashes(query, platform?, folder?, limit?)`
- `get_stash_detail(item_id)`
- `list_folders()`
- `list_skills(query?)`
- `get_skill_markdown(slug)`
- `list_patterns()`
- `process_queue(item_id?, pattern?, limit?, retry_failed?, provider?)` *（需使用 `favbrain mcp --allow-write` 启动）*

### Cursor（`.cursor/mcp.json`）

```json
{
  "mcpServers": {
    "favbrain": {
      "command": "favbrain",
      "args": ["mcp"]
    }
  }
}
```

### Claude Code

```bash
claude mcp add favbrain -- favbrain mcp
```

### Codex（`~/.codex/config.toml`）

```toml
[mcp_servers.favbrain]
command = "favbrain"
args = ["mcp"]
```

---

## 合规与隐私声明

- **100% 本地存储**：所有收藏、`.md.gz` 压缩转写稿与 `SKILL.md` 均保存在本地 `~/.favbrain`（或 `$FAVBRAIN_HOME`），零云端同步、零遥测上报。
- **零爬虫外挂**：不读取浏览器私人 Cookie、不绕过验证码、不调用非官方私有接口；仅使用带 SSRF 防护的公开网页抓取、可选 `yt-dlp` 公开字幕、官方 `gh` CLI 及用户自主导出的离线文件。
- **纵深安全防御**：SSRF 防护在首次请求与每一次重定向均拦截内网/回环/链路本地 IP；`.md.gz` 解压强制 4 MiB 上限与路径穿越检查；本地 Web 服务默认仅监听 `127.0.0.1`，前端严格转义防 XSS 并校验 Origin。

---

## ⭐ Roadmap / 公开路线图（按呼声解锁）

社区呼声越高的方向越优先落地，欢迎在 [GitHub Issues](https://github.com/woshiniudunisaac/FavBrain/issues) 投票或补充你的真实卡点：

- **`⭐ 50 Stars`**：补齐「手机微信转发链接 → 家里电脑 WorkBuddy 自动跑 `FavBrain` 整理回传」保姆级实操方案
- **`⭐ 100 Stars`**：提供 Windows / macOS 双击一键启动包（彻底告别命令行）
- **`⭐ 200 Stars`**：按 GitHub Issues / 社区投票 Top 1 的平台优先补齐官方合规适配

### 后续探索方向（v0.2+）

- **浏览器插件**：在 Chrome / Arc / Safari 中一键收藏并直送本地 `127.0.0.1:8765`。
- **聊天机器人速存**：支持 Telegram / 飞书 / 手机快捷指令将链接投递至本地 Inbox 自动入库。
- **创作者雷达**：订阅 RSS / YouTube / GitHub Release，将高频更新沉淀为可持续迭代的 Skills。

---

## 👋 作者与更多 AI 工作流

持续用「人话拆解本地 AI 工作流与实用开源工具」。

- **中文演示视频、后续更新与新手答疑**：小红书 / 抖音 / B 站 搜索 **`Isaac 睡不着`**
- **问题反馈与需求**：遇到 Bug 或想看哪个平台适配，欢迎直接在 [GitHub Issues](https://github.com/woshiniudunisaac/FavBrain/issues) 提 Issue。

---

## 开源协议

MIT — 详见 [LICENSE](./LICENSE)。欢迎通过 [CONTRIBUTING.md](./CONTRIBUTING.md) 参与共建。
