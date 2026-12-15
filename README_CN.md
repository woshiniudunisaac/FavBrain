# ⚡ FavBrain（收藏大脑）

[English](./README.md) | **简体中文**

> **别再让 700+ 收藏夹吃灰——在本地将跨平台书签、文章、视频、长播客与 GitHub Stars 转化为结构化知识与可执行的 AI Agent Skills（`SKILL.md`），闲置 0 Token 消耗。**

[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](./LICENSE)
[![零核心依赖](https://img.shields.io/badge/%E6%A0%B8%E5%BF%83%E4%BE%9D%E8%B5%96-0%20(%E7%BA%AF%E6%A0%87%E5%87%86%E5%BA%93)-brightgreen.svg)](#5-%E5%88%86%E9%92%9F%E5%BF%AB%E9%80%9F%E4%B8%8A%E6%89%8B)

---

## 双入口选择（快速上手）

按你的使用习惯任选其一——两个版本共享同一套 **「轻量 Skill 五步闭环：拿收藏 → 语音转文字 → 结构化核查 → 播客深度拆解 → 蒸馏 Skill」**，且随时无缝升级：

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

## 为什么做 FavBrain（收藏大脑）？

绝大多数收藏夹都是「只进不出」的吃灰墓地。**FavBrain（收藏大脑）**是一个 **100% 本地运行、零核心依赖的 Python 知识工作台**：

1. **合规多源导入**：支持公开 URL（内置严格 SSRF 防护）、Chrome/Safari/Edge 书签 HTML、X 离线书签 JSON（完整保留 `note_tweet` 长文、`quoted_tweet` 与 X Article）、官方 `gh` CLI（`gh api user/starred`）、官方 `douyin-open-cli` JSON 与 Markdown 收件箱。
2. **本地零 Token 转写**：字幕优先（0 MB 下载）；无字幕长音频采用 5 分钟切片防 OOM 策略调用本地 `mlx-whisper` / `faster-whisper`，`finally` 保证临时音视频 `0 MB` 残留，转写稿原子压缩归档为 `.md.gz`。
3. **四合一 AI 处理流水线（BYOK）**：按内容类型智能路由（长播客 `podcast_long` 原文保留 + 时间轴摘要、GitHub `repo` 工程拆解、文章/短视频结构拆解），同时产出 **事实核查与隐形广告检测**、**爆款/结构拆解**，以及 **一键蒸馏独立 `SKILL.md`**（兼容 Cursor / Claude Code / Codex / OpenClaw）。
4. **三位一体访问**：现代本地 **Web 工作台**（`127.0.0.1:8765`）、AI 原生 **CLI**、以及只读 **MCP Server**。

---

## 系统架构

```mermaid
flowchart LR
    A["公开 URL 与离线导出\n(网页/YouTube/B站/播客/\nGitHub gh CLI/X JSON/书签HTML)"] --> B["favbrain.ingest\n(SSRF 防护 + 合规解析器)"]
    B --> C["favbrain.transcribe\n(字幕优先 + 5分钟切片 Whisper\n-> 原子 .md.gz <= 4 MiB)"]
    B --> D[("SQLite WAL + FTS5\n~/.favbrain/favbrain.sqlite3")]
    C --> D
    D --> E["favbrain.ai_engine (BYOK)\n1. 智能归类 (严格尊重 folder_locked=1)\n2. 事实核查与隐形广告识别\n3. 开头钩子与结构拆解\n4. SKILL.md 技能蒸馏"]
    E --> D
    E --> F["导出标准 Agent Skills\n~/.favbrain/skills/<slug>/SKILL.md"]
    D --> G["本地 Web 工作台\nhttp://127.0.0.1:8765"]
    D --> H["CLI 命令行\nfavbrain search / distill"]
    D --> I["只读 MCP Server\nJSON-RPC 2.0 over stdio"]
```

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
favbrain init --demo
```

该命令会在 `~/.favbrain/` 下创建本地 SQLite FTS5 数据库，写入 3 条真实感示例收藏（AI 工作流文章、55 分钟系统设计播客、GitHub 开源仓库），并自动蒸馏出 1 份标准 `SKILL.md`。

### 3. 启动本地 Web 工作台

```bash
favbrain serve
# 浏览器打开 http://127.0.0.1:8765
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
   FAVBRAIN_API_KEY=sk-your-deepseek-key \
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

## 接入 AI 编程助手（只读 MCP Server）

`favbrain mcp` 通过标准 JSON-RPC 2.0 stdio 暴露 5 个只读工具：
- `search_stashes(query, platform?, folder?, limit?)`
- `get_stash_detail(item_id)`
- `list_folders()`
- `list_skills(query?)`
- `get_skill_markdown(slug)`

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

## 路线图（v0.2）

- **浏览器插件**：在 Chrome / Arc / Safari 中一键收藏并直送本地 `127.0.0.1:8765`。
- **聊天机器人速存**：支持 Telegram / 飞书 / 手机快捷指令将链接投递至本地 Inbox 自动入库。
- **创作者雷达**：订阅 RSS / YouTube / GitHub Release，将高频更新沉淀为可持续迭代的 Skills。

---

## 开源协议

MIT — 详见 [LICENSE](./LICENSE)。欢迎通过 [CONTRIBUTING.md](./CONTRIBUTING.md) 参与共建。
