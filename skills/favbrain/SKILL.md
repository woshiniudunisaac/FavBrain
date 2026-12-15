---
name: favbrain
description: "Zero-install local bookmark brain and knowledge distiller. Use whenever the user drops a bare URL, bookmark, article, video, podcast, social post, or GitHub repo, or asks to organize, fact-check, extract wisdom, do a viral teardown, or distill into SKILL.md. Triggers: \"整理收藏\", \"吃灰收藏夹\", \"核查真伪\", \"爆款拆解\", \"深度提纯\", \"把文章/视频/播客蒸馏成 Skill\", \"存到 FavBrain\", \"搜一下我收藏的\", \"save to FavBrain\", \"turn bookmark into skill\", \"fact-check this bookmark\", \"extract_wisdom\", \"viral_teardown\"."
---

# FavBrain (Lite Skill Edition)

Turn scattered bookmarks, articles, video/podcast transcripts, social posts, and GitHub stars into a clean, searchable local Markdown knowledge vault and reusable `SKILL.md` files — **zero installation, zero scraping core, zero background daemon, 0 Token when idle**.

> Looking for a web-chat copy-paste version without CLI or local files? See `references/quick-prompt-cn.md`.

---

## Default Trigger Routing & Pattern Pipeline（默认触发路由 & Pattern 管道表）

**Bare-Link Hard Rule（裸链接强制规则）**：当用户在聊天窗 / WorkBuddy 中直接丢入任意裸链接或原始正文、未额外说明要求时，**默认强制走 `default` 五步闭环管道**——严禁退化成泛泛的 3 句话概括！若用户指令命中下表关键词，则自动切换对应 Pattern：

| Trigger Intent（触发词 / 意图） | Pattern | Pipeline Output & Behavior（输出结构与动作） |
|---|---|---|
| 丢入裸链接 /「整理收藏 / 存到 FavBrain」 | **`default`** *(默认)* | 完整五步闭环：拉取/转写 → 归档 + 三层核查 → 自适应拆解 → 条件蒸馏 `SKILL.md` |
| 「提纯 / 洞察 / 金句 / `extract_wisdom`」 | **`extract_wisdom`** | 深度提纯：`Core Insights` / `Counter-Intuitive Ideas` / `Verbatim Quotes` / `Actionable Items` |
| 「爆款拆解 / 拆钩子 / 结构节奏 / `viral_teardown`」 | **`viral_teardown`** | 爆款拆解：`Opening Hook Mechanics` / `Pacing & Structure Rhythm` / `Emotional Triggers` / `Reusable Template` |
| 「核查真伪 / 查软广 / 打假 / `fact_check`」 | **`fact_check`** | 真伪审计：`Trust Verdict` / `Verifiable Facts vs. Opinions` / `Reasoning Gaps & Biases` / `Items Requiring Verification` / `Promo / Hidden-Ad Signals` |
| 「蒸馏成 Skill / 做成技能 / `skill_distill`」 | **`skill_distill`** | 强制蒸馏：直接输出可执行工作流蓝图并生成独立 `SKILL.md` |

> **Full CLI / Queue Mode**: Plug custom Markdown patterns into `~/.favbrain/patterns/<name>.md`, fast-capture via `favbrain add <url> --queue --pattern <name>`, check queue via `favbrain queue`, and batch-process/retry via `favbrain process --retry-failed` or `favbrain analyze <id> --pattern <name>`.

---

## Local Vault Auto-Initialization

Default vault root: `~/FavBrain-Vault/` (or any directory the user specifies).
On first run, silently create the structure below if it does not exist:

```text
~/FavBrain-Vault/
├── INDEX.md                              # Lightweight master catalog (read first on search)
├── topics/
│   └── <topic-slug>/
│       └── <YYYY-MM-DD>-<slug>.md        # Structured knowledge note
└── skills/
    └── <skill-slug>/
        └── SKILL.md                      # Distilled standalone Agent Skill
```

Initialize `INDEX.md` with:

```markdown
# FavBrain Vault Index

| Date | Title | Topic | Type | Fact Check | Skill | Path |
|---|---|---|---|---|---|---|
```

---

## 5-Step Lightweight Skill Loop（五步轻量闭环）

Whenever the user asks to save, sync, or organize bookmarks, run this 5-step loop in one pass:

### Step 1 — 跨平台拉收藏（可选生态对接，零爬虫主仓）
Accept public URLs, transcripts, copied text (X/Twitter, Xiaohongshu, WeChat, newsletters), or exported bookmark files directly in chat.

**Optional Ecosystem Auto-Bridge（按需调用本机已有生态工具）**:
If you detect that the user has already installed community tools or official CLIs locally, call them on demand to pull bookmarks and feed the results directly into this Skill:
- **`Agent-Reach`** (`Panniantong/Agent-Reach`): pull public web pages, social threads, or podcast pages across platforms.
- **`xiaohongshu-mcp`** (`xpzouying/xiaohongshu-mcp`): fetch structured Xiaohongshu saved notes / collections.
- **Official `douyin-open-cli`**: query authorized Douyin open-platform favorites and video metadata.
- **Official `gh` CLI** (`gh api user/starred --paginate`): fetch starred GitHub repositories.

**Hard Compliance Guardrail（合规红线）**:
- FavBrain itself is **zero-scraping and zero-cookie**: **never** read browser private cookies, **never** bypass CAPTCHAs, login walls, or paywalls.
- Whether to install any external tool above is strictly the user's choice. If a link is login-gated or unreachable, stop fetching and ask the user to paste the text or transcript directly.

### Step 2 — 语音/视频转文字（零云端费）
When the input is a video or podcast URL/file without a transcript:
1. **Subtitle-First (0 Traffic)**: Extract existing public subtitles/captions first (e.g., via `yt-dlp --write-auto-sub --skip-download`).
2. **Local Offline Whisper Fallback**: If no subtitles exist, invoke local offline **`mlx-whisper`** (macOS Apple Silicon) or **`faster-whisper`** / **`openai-whisper`** (Windows/Linux CPU/GPU) — zero cloud transcription API cost.
3. **Anti-OOM & Zero Residue**: For long audio (≥20 min), split into **5-minute chunks** to prevent memory spikes, and immediately delete temporary audio/video files after transcription (`0 MB` residue).

### Step 3 — 原文结构化 + 事实与软广核查
1. **Smart Categorize & Archive**: Pick a clean `<topic-slug>` (e.g., `ai-agents`, `engineering`, `growth`, `product`, `finance`, `reading`). If the user specifies a topic/folder, preserve it verbatim — never silently move or rename user-assigned topics.
2. **3-Layer Fact & Hidden-Ad Audit**: Always separate source content into:
   - **可验证事实 (Verifiable Facts)**: concrete data, benchmarks, dates, primary sources. If offline or unverifiable, explicitly mark `[待核实]` / `[Unverified]` — **never fabricate facts, numbers, or citations**.
   - **主观观点与推理 (Opinions & Inferences)**: author's subjective reasoning or extrapolations; flag unsupported leaps.
   - **软广 / 利益立场核查 (Hidden-Ad / Conflict-of-Interest)**: flag affiliate links, undisclosed sponsorships, course/tool upsells, or survivor bias. State `未发现明显软广信号` if none is detected.
3. Save the structured note to `topics/<topic-slug>/<YYYY-MM-DD>-<slug>.md` and append/update one row in `INDEX.md` (deduplicate by URL or title).

### Step 4 — 长播客与深度访谈专项拆解（自适应拆解）
Route the breakdown format by content type:
- **`podcast_long`（≥15–30 分钟长播客 / 深度访谈）**: **Never** crudely compress into 3 empty sentences. Always output:
  1. **一句话商业/核心判断** (Core Thesis)
  2. **时间轴章节导览** (Timeline / Section Guide with `[MM:SS]` anchors when available)
  3. **关键论点与底层机制** (Key Arguments, Mental Models & First-Principles Mechanics)
  4. **3–5 条原话金句** (High-Signal Verbatim Quotes)
- **`article` (Deep Article)**: Core thesis, structured argument tree, concrete evidence, and key takeaways.
- **`short_post` (Short Video / Social Post)**: Opening hook (first 3–5s / first line), narrative rhythm, core insight, and immediately reusable actions.
- **`repo` (GitHub Repository)**: Core problem solved, architecture & tech stack, minimal quickstart, and real-world trade-offs.

### Step 5 — 一键蒸馏可复用 `SKILL.md`
Evaluate whether the content contains a **repeatable SOP, decision framework, or executable workflow**:
- **YES (Distill)**: Write a standalone Agent Skill to `skills/<new-slug>/SKILL.md` containing:
  - Valid YAML frontmatter (`name: <new-slug>`, `description` with clear triggers)
  - Scope ("When to use" & "When NOT to use")
  - Step-by-step execution procedure, output format, and explicit guardrails
  - Link back to the archived source note
- **NO (Skip)**: For pure news, announcements, rants, or emotional posts, **skip without padding** and record `Skill: N/A (跳过蒸馏)` in both the note and `INDEX.md`.

---

## Archived Note Template & Reply Receipt

```markdown
---
title: "<Title>"
source: "<URL or pasted-text>"
date: "<YYYY-MM-DD>"
topic: "<topic-slug>"
type: "<podcast_long | article | short_post | repo | note>"
pattern: "<default | extract_wisdom | viral_teardown | fact_check | skill_distill>"
verdict: "<可信 | 部分待核实 | 警惕软广>"
skill: "<skills/<slug>/SKILL.md or N/A>"
---

# <Title>

## TL;DR
- <1–3 high-signal bullet points>

## Fact vs. Opinion & Hidden-Ad Audit
- **可验证事实**: ...
- **主观观点与推理**: ...
- **软广 / 利益立场核查**: ...

## Adaptive Breakdown
<!-- podcast_long: 核心判断 + 时间轴导览 + 关键论点与底层机制 + 3–5 条原话金句 -->

## Actionable Next Steps
- [ ] <Concrete action, or "仅归档参考">
```

**Chat Reply Receipt (Concise)**: Reply in 4–6 lines with: (1) archived note path & topic, (2) 1-sentence core takeaway, (3) fact-check / hidden-ad verdict, and (4) distilled `SKILL.md` path (or why skipped).

---

## Instant Local Search (Token-Saving Protocol)

When the user asks to find a saved item (e.g., "搜一下我收藏的...", "find my bookmark on..."):
1. **Read `~/FavBrain-Vault/INDEX.md` first** — never scan all files in `topics/` blindly.
2. Match top 1–5 rows by title, topic, type, or skill, then read only those targeted `.md` files and reply with clickable paths and source links.

---

## 批量整理与零 API 费建议（Batch & Zero-Cost Guide）

- **WorkBuddy / 对话窗口单批建议**：每次整理 **5–10 条** 收藏，避免上下文过长导致降智或重复消耗 Token。
- **大批量清库（100+ 条）零 API 费方案**：升级搭配同仓库完整版 `FavBrain` CLI（`https://github.com/woshiniudunisaac/FavBrain`），导入现有笔记后用 **免费本机 Ollama** 或低价 **DeepSeek / OpenAI 兼容模型** 离线批跑，闲置 0 Token、长音频本机离线转写：
  ```bash
  favbrain import-inbox ~/FavBrain-Vault/topics/
  FAVBRAIN_PROVIDER=ollama FAVBRAIN_MODEL=qwen2.5:14b favbrain process
  ```
- **低价云端备选**：配置 `FAVBRAIN_BASE_URL=https://api.deepseek.com/v1`、`FAVBRAIN_API_KEY=...`、`FAVBRAIN_MODEL=deepseek-chat` 即可低成本批量处理。

---

## Windows & WorkBuddy 适配要点（Windows Quick Rules）

When assisting a **Windows + WorkBuddy** user:
- Start with the zero-install Lite Skill loop (`~/FavBrain-Vault/`) first; **never** ask beginners to install Docker Desktop.
- If installing the full workbench locally on Windows, guide them with `python -m venv .venv`, `.venv\Scripts\activate`, `pip install -e .`, and prefer saving settings in `.env` (or PowerShell `$env:FAVBRAIN_PROVIDER="ollama"`).
- For offline audio/video transcription on Windows, use **`faster-whisper`** (`pip install "favbrain[transcribe]"`) or **`openai-whisper`** + `ffmpeg` (never `mlx-whisper`).
- For optional `xiaohongshu-mcp` on Windows without Docker, point to the Windows release executables (`xiaohongshu-mcp-windows-amd64.exe` + `xiaohongshu-login-windows-amd64.exe`), or recommend pasting 3–5 links directly first.
