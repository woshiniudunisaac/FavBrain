# ⚡ FavBrain

**English** | [简体中文](./README_CN.md)

> **Stop letting 700+ bookmarks collect dust — turn cross-platform bookmarks, articles, videos, podcasts, and GitHub stars into structured knowledge & executable AI Agent Skills (`SKILL.md`) locally, with 0 Token standby.**

[![Release v0.3.0](https://img.shields.io/badge/release-v0.3.0-orange.svg)](https://github.com/woshiniudunisaac/FavBrain/releases)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](./LICENSE)
[![Zero Core Dependencies](https://img.shields.io/badge/core%20deps-0%20(stdlib)-brightgreen.svg)](#5-minute-quickstart)

![FavBrain Local Workbench](docs/assets/favbrain-workbench.png)

![FavBrain Structured Note & Skill Detail](docs/assets/favbrain-skill-detail.png)

> If FavBrain saves you time, consider giving it a ⭐ Star so you don't lose track of upcoming updates.

---

## Choose Your Edition (Quickstart)

### 💿 Native Desktop App — Tauri v2 MVP (Douyin & Xiaohongshu · Zero Python · Zero Mock Data)

Want a true standalone native desktop window (~8–15 MB, no browser pop-up, zero Python runtime) focused on **Douyin + Xiaohongshu**? Download the latest **v0.3.0 Tauri v2** native app from **[GitHub Releases](https://github.com/woshiniudunisaac/FavBrain/releases)**:

- **Clean First Launch (0 Mock Data) + 3-Step Onboarding**: Choose between ① **Free Bridge Mode** (0 API Key — 1-click copy to Doubao/Kimi/DeepSeek web & paste back), ② **BYOK Auto Mode** (built-in Volcano Ark Doubao / DeepSeek / OpenAI-compatible presets with connection test & local `chmod 600` config), or ③ **Agent Host Mode** (Obsidian-ready `~/FavBrain-Vault/` + `SKILL.md`).
- **System Tray + Optional Clipboard Watcher**: Lives quietly in your menu bar; when enabled, copying a Douyin or Xiaohongshu link shows a gentle top bar to save with one click.
- **macOS (Apple Silicon `.dmg`)**: Download `FavBrain-v0.3.0-macos-arm64.dmg` → drag `FavBrain.app` into `Applications` → double-click to launch.
  - **macOS first-open 5-second Gatekeeper note** (unsigned open-source build): Right-click `FavBrain.app` → **Open**, or go to **System Settings → Privacy & Security → Open Anyway**, or run one line in Terminal:
    ```bash
    xattr -cr /Applications/FavBrain.app
    ```
- **Windows (x64 `.exe` / `.msi`)**: Download `FavBrain-v0.3.0-windows-x64-setup.exe` (or `.msi`) → run installer (if SmartScreen appears, click **More info → Run anyway**).

> **Local-First & Zero-Crawler**: 100% local SQLite (WAL + FTS5) + Markdown Vault (`~/FavBrain-Vault/`). Douyin supports optional local `douyin-open-cli` sync; Xiaohongshu strictly obeys the zero-crawler / no-cookie-theft rule.

Pick the entry point that matches how you work — all editions share the same **5-Step Lightweight Skill Loop (`Collect -> Local Transcribe -> Structured Fact-Check -> Deep Podcast Breakdown -> Distill Skill`)** and seamlessly upgrade into each other:

| Dimension | ⚡ Lite Pure-Skill Edition (10s Zero-Install, Recommended) | 🖥️ Full Local Workbench Edition |
|---|---|---|
| **Setup** | **0 install, 1 file** (`skills/favbrain/SKILL.md`) | Python 3.11+ (`pip install -e .`), 0 core deps |
| **Best For** | Try in 10 seconds in any AI Agent or web chat (< 100 bookmarks) | Heavy bookmark vaults (100–10,000+), local search & media |
| **Storage** | Plain Markdown vault (`~/FavBrain-Vault/`) | SQLite WAL + FTS5 (`~/.favbrain/favbrain.sqlite3`) |
| **Core Features** | 5-step loop (ecosystem bridge, offline transcribe, fact/ad audit, deep podcast breakdown, `SKILL.md` distillation) | Everything in Lite + **Web UI**, **bulk importers**, **Ollama local batching**, **Read-Only MCP** |
| **Idle Cost** | **0 Token, 0 background process** | **0 Token**, local-only on `127.0.0.1:8765` |

### ⚡ Option A: 10-Second Lite Pure-Skill Edition (No Python / No Server)

- **Install via `skills.sh` (Claude Code / Cursor / Codex / Antigravity / OpenClaw)**:
  ```bash
  npx skills add woshiniudunisaac/FavBrain
  ```
- **Or drop 1 file manually**: Copy [`skills/favbrain/SKILL.md`](./skills/favbrain/SKILL.md) into your agent's skills directory.
- **No CLI? Web-chat copy-paste**: Copy the ready-to-use Chinese prompt card in [`skills/favbrain/references/quick-prompt-cn.md`](./skills/favbrain/references/quick-prompt-cn.md) into ChatGPT, Claude, Kimi, or Doubao.

*Need Web UI, SQLite FTS5, offline Whisper, or MCP? Jump to [Option B: 5-Minute Full Local Workbench](#5-minute-quickstart).*

---

## 🐣 Beginner Quick-Start & FAQ (Non-Developer Friendly)

> **Not sure what to say first? Paste this starter prompt + repo link straight into WorkBuddy / Claude / Cursor / ChatGPT:**
> ```text
> Help me understand this repo (https://github.com/woshiniudunisaac/FavBrain) and walk me through organizing 1 bookmark using the 10-Second Lite Pure-Skill Edition first — do not ask me to set up an API key or Docker right away.
> ```

1. **Where do I start — read the code myself or hand it to my AI?**
   Send the repo link and the starter prompt above straight to **WorkBuddy, Claude, Cursor, or ChatGPT**. Let the AI walk you through 1 bookmark with the Lite Pure-Skill Edition before touching any terminal setup.
2. **Is this a website or something installed inside WorkBuddy / my AI client?**
   **The local webpage (`http://127.0.0.1:8765`) is only a catalog dashboard for human browsing; the AI you chat with does the real work** (reading links, auditing hidden ads, structuring notes, and distilling `SKILL.md`). With Lite Pure-Skill Edition, you don't even need the web UI — the AI writes clean Markdown into `~/FavBrain-Vault/`.
3. **Can I use bookmarks saved on my phone? Why does the AI say it only runs on desktop?**
   **Yes — mobile saving and desktop organizing work together.** Bookmarks you tap on your phone (Xiaohongshu, Douyin, Bilibili, etc.) live in your platform cloud account; your desktop simply hosts the local catalog view or runs your AI batch workflow against them.
4. **Do I have to paste links manually every time, or can it auto-sync?**
   Start simple in two tiers:
   - **Tier A — Beginner (0 risk, recommended):** Paste **3–5 top links** (or an exported browser bookmarks file) straight into chat for 10-second results.
   - **Tier B — Optional Auto-Sync:** Once comfortable, connect community plugins like [`xpzouying/xiaohongshu-mcp`](https://github.com/xpzouying/xiaohongshu-mcp) via QR login so newly saved mobile posts sync into AI automatically.
5. **What is MCP? Is it a Xiaohongshu-specific port?**
   No — **MCP is the "USB-C universal plug standard" for AI.** Xiaohongshu, Douyin, GitHub, local files, and FavBrain's own `favbrain mcp` each provide a plugin on the same open protocol; plug in whichever platform you want your AI to access.
6. **Is the `xiaohongshu-mcp` login window (`xiaohongshu-login`) safe? Is it hard to set up?**
   `xiaohongshu-login` is the built-in QR login helper from the open-source `xiaohongshu-mcp` plugin, not malware (and FavBrain core never touches your cookies). Honestly, setup takes ~3 minutes for developers, but **non-coders often get stuck** on Docker/binary installs, `mcp.json`, and QR pairing — pasting links in Tier A is totally fine. Two crucial tips: ① **never stay logged into Xiaohongshu desktop web on the same account simultaneously** (sessions kick each other out); ② **test with a secondary account first and avoid rapid bulk polling**.
7. **Why did WorkBuddy warn about "sensitive credentials", and why only 5–10 items per chat?**
   - **Credential prompt:** Client scanners previously flagged placeholder strings in the `.env.example` template. `.env.example` holds zero real secrets, and **`v0.1.3` removes every token-like placeholder** to stop false alarms (just keep your own populated `.env` private).
   - **5–10 items & zero-stress batching:** Packing too many items into one chat degrades reasoning and hits free limits. Pick what fits: **free chat** (3–5, up to 5–10 items at $0), **local Ollama** (`FAVBRAIN_PROVIDER=ollama`, unlimited $0), or **low-cost BYOK API** (e.g., DeepSeek/SiliconFlow with free offline Whisper transcription — usually pennies per 100 items).

### 🪟 Windows + WorkBuddy Quick Notes
- **Starter prompt for Windows + WorkBuddy** (prevents unnecessary Docker suggestions):
  ```text
  Help me understand this repo (https://github.com/woshiniudunisaac/FavBrain). I am on Windows using WorkBuddy: start by walking me through 1 bookmark with the 10-Second Lite Pure-Skill Edition, and if we install locally later, use python and a .env file — do NOT ask me to install Docker.
  ```
- **Windows commands (prefer `.env` so you never worry about PowerShell vs CMD syntax):**
  ```powershell
  python -m venv .venv
  .venv\Scripts\activate
  pip install -e .
  ```
  Or set Ollama temporarily in PowerShell: `$env:FAVBRAIN_PROVIDER="ollama"; $env:FAVBRAIN_MODEL="qwen2.5:14b"; favbrain process`
- **Windows local transcription:** Apple Silicon macOS uses `mlx-whisper`; **Windows uses `faster-whisper` (`pip install "favbrain[transcribe]"`) or `openai-whisper`**, plus `ffmpeg` (`winget install Gyan.FFmpeg`).
- **Windows `xiaohongshu-mcp`:** Without Docker Desktop, download the prebuilt Windows binaries from `xpzouying/xiaohongshu-mcp` Releases (`xiaohongshu-mcp-windows-amd64.exe` + `xiaohongshu-login-windows-amd64.exe`) — or skip MCP initially and paste 3–5 top links directly into WorkBuddy.

> Getting stuck is completely normal — most people never revisit their saved links at all, and you're already building an AI knowledge workflow. Hit a new snag? Open an [Issue](https://github.com/woshiniudunisaac/FavBrain/issues) so we can keep improving this guide.

---

## Why FavBrain?

Most bookmark managers are write-only graveyards. **FavBrain** is a **100% local, zero-dependency Python workbench** that:

1. **Ingests compliantly** from public URLs (SSRF-guarded), Chrome/Safari/Edge bookmark HTML, X offline bookmark JSON (`note_tweet`, `quoted_tweet`, X Articles), official GitHub CLI (`gh api user/starred`), official `douyin-open-cli` JSON, and Markdown inbox folders.
2. **Transcribes locally at 0 API cost** (subtitle-first; anti-OOM 5-minute chunked Whisper fallback with guaranteed `0 MB` temp media residue).
3. **Runs a Modular Pattern + Queue Pipeline (Fabric & Karakeep inspired)**: fast-capture URLs in milliseconds (`--queue`: `queued -> processing -> ready / failed` with retry), then execute pluggable Markdown **Patterns** (`default`, `extract_wisdom`, `viral_teardown`, `fact_check`, `skill_distill`, or custom `~/.favbrain/patterns/<name>.md`) with **1-click `SKILL.md` distillation**.
4. **Exposes everything three ways**: a modern local **Web Workbench** (`127.0.0.1:8765`), an AI-native **CLI**, and an **MCP Server** (`favbrain mcp`, read-only by default).

---

## Architecture

```mermaid
flowchart LR
    A["Public URLs & Offline Exports\n(Web, YouTube, Bilibili, Podcast,\nGitHub gh CLI, X JSON, Bookmarks HTML)"] --> B["favbrain.ingest\n(SSRF Guard + Fast-Capture --queue)"]
    B --> C["favbrain.transcribe\n(Subtitle-First + Chunked Whisper\n-> atomic .md.gz <= 4 MiB)"]
    B --> D[("SQLite WAL + FTS5\nQueue: queued->processing->ready|failed\n~/.favbrain/favbrain.sqlite3")]
    C --> D
    P["favbrain.patterns\n(Built-in + ~/.favbrain/patterns/*.md)"] --> E["favbrain.ai_engine (BYOK)\n1. Auto-Categorize (folder_locked=1)\n2. Pattern Pipeline / Fact-Check / Breakdown\n3. SKILL.md Distiller"]
    D --> E
    E --> D
    E --> F["Exported Agent Skills\n~/.favbrain/skills/<slug>/SKILL.md"]
    D --> G["Local Web Workbench\nhttp://127.0.0.1:8765"]
    D --> H["CLI\nfavbrain add --queue / analyze / process"]
    D --> I["MCP Server\nJSON-RPC 2.0 over stdio"]
```

---

## Modular Patterns & Fast-Capture Queue (Fabric + Karakeep Architecture)

### 1. Fabric-Inspired Pluggable Patterns
Every item can run through a built-in Pattern or any custom Markdown file dropped into `~/.favbrain/patterns/<name>.md`:

| Pattern | Purpose | Key Output |
|---|---|---|
| `default` | Full 5-step pipeline | Smart-routed summary + fact-check + breakdown + auto `SKILL.md` |
| `extract_wisdom` | Deep knowledge extraction | Core Insights, Counter-Intuitive Ideas, Verbatim Quotes, Actionable Items |
| `viral_teardown` | Content & growth mechanics | Opening Hook, Pacing & Structure Rhythm, Emotional Triggers, Reusable Template |
| `fact_check` | Skeptical verification | Trust Verdict, Facts vs. Opinions, Reasoning Gaps, Verification & Promo Flags |
| `skill_distill` | Direct Skill synthesis | Skill Blueprint + forced standalone `SKILL.md` export |

```bash
favbrain patterns                               # List built-in & ~/.favbrain/patterns/*.md
favbrain analyze 1 --pattern extract_wisdom     # Re-analyze an item with any Pattern
```

### 2. Karakeep-Inspired Fast-Capture Queue
Capture links in milliseconds without waiting for scraping or LLM inference, then process serially with automatic failure isolation and retry:

```text
favbrain add <url> --queue  ──▶  [queued] ──▶ [processing] ──▶ [ready]
                                                   │
                                                   └──(error recorded in last_error)──▶ [failed]
                                                                                          │
                                    favbrain process --retry-failed ──────────────────────┘
```

- `favbrain add https://example.org/post --queue --pattern extract_wisdom`: SSRF-check & enqueue immediately (`status=queued`).
- `favbrain queue`: inspect counts across `queued`, `processing`, `ready`, `partial`, `failed` + error details.
- `favbrain process --limit 20 --retry-failed`: lazily hydrate queued URLs, run AI serially, and retry failed/partial items.
- **Web API & UI**: `GET /api/patterns`, `GET /api/queue`, `POST /api/queue/process`, plus pattern dropdowns and **Process Queue / Retry Failed** controls in the Web Workbench.

---

## 5-Minute Quickstart

Zero native build tools required — core runtime uses Python 3.11+ standard library only.

### 1. Clone & Install

```bash
git clone https://github.com/woshiniudunisaac/FavBrain.git
cd FavBrain
pip install -e .
```

*(You can also run directly without installing: `python3 -m favbrain --help`)*

### 2. Initialize with Demo Data (Works with 0 API Keys!)

```bash
favbrain init --demo
# Or seed Chinese synthetic demo stashes (Xiaohongshu / Douyin / GitHub):
# favbrain init --demo --lang zh
```

This creates `~/.favbrain/`, seeds 3 realistic stashes (an AI workflow guide, a 55-minute systems podcast, and a GitHub repository), runs the deterministic offline pipeline, and exports a standalone `SKILL.md`. The Web UI supports automatic `EN / 中文` bilingual switching (with a top-right toggle and `?lang=zh|en`) plus native **Xiaohongshu** & **Douyin** filter tabs.

### 3. Launch the Local Web Workbench

```bash
favbrain serve
# Open http://127.0.0.1:8765
```

Try searching from the CLI too:

```bash
favbrain search "SQLite"
```

### How to Update
- **Full Workbench**: `git pull && pip install -e .` (existing `~/.favbrain/` data is preserved).
- **Lite Pure-Skill**: Run `npx skills update` or re-copy [`skills/favbrain/SKILL.md`](./skills/favbrain/SKILL.md).

---

## Optional Ecosystem Integrations: Sync Bookmarks Across Platforms

> **Security Boundary**: The FavBrain core repo maintains **0 scrapers, 0 private cookies, and zero login/CAPTCHA bypasses**. Installing any external ecosystem tool below is completely optional and controlled by you.

If you already have these popular community tools or official CLIs installed locally, both the Lite `SKILL.md` (auto-invoked on demand by your Agent) and the full CLI can ingest their output straight into FavBrain's 5-step loop:

| Platform / Source | Optional External Tool | How to Feed into FavBrain |
|---|---|---|
| **Cross-Platform Web / Social / Podcasts** | [`Agent-Reach`](https://github.com/Panniantong/Agent-Reach) | Invoke the `favbrain` Skill in your Agent to pull public content via `Agent-Reach` and archive directly |
| **Xiaohongshu Collections** | [`xiaohongshu-mcp`](https://github.com/xpzouying/xiaohongshu-mcp) | Read saved notes over MCP and pass straight to `favbrain` Skill for fact-checking & skill distillation |
| **Douyin Open Platform** | Official `douyin-open-cli` | Export JSON and run `favbrain import-douyin-json ~/Downloads/douyin-open.json` (or pipe via Agent) |
| **GitHub Stars** | Official `gh` CLI (`gh api user/starred`) | Run `favbrain import-github --limit 100` for automatic repo architecture breakdowns |

---

## Bulk Processing at Zero / Ultra-Low API Cost (WorkBuddy & Local Batch)

1. **WorkBuddy / Chat Window Rhythm**: Process **5–10 bookmarks per batch** in chat to keep context sharp and prevent token bloat.
2. **Clear 100+ Backlog at $0 API Cost (Local Ollama + Offline Whisper)**: Transcribe long audio locally with `mlx-whisper` / `faster-whisper` (0 cloud cost) and batch-process notes with free local Ollama (0 idle tokens):
   ```bash
   # Start Ollama locally and pull a model: ollama pull qwen2.5:14b
   favbrain import-inbox ~/FavBrain-Vault/topics/
   FAVBRAIN_PROVIDER=ollama FAVBRAIN_MODEL=qwen2.5:14b favbrain process
   ```
3. **Ultra-Low-Cost Cloud Option (DeepSeek / OpenAI-Compatible)**:
   ```bash
   FAVBRAIN_PROVIDER=openai \
   FAVBRAIN_BASE_URL=https://api.deepseek.com/v1 \
   FAVBRAIN_API_KEY="<YOUR_DEEPSEEK_API_KEY>" \
   FAVBRAIN_MODEL=deepseek-chat \
   favbrain process
   ```
4. **Incremental Rollout**: Start with your top 20–50 high-signal bookmarks first, tune your folder taxonomy and `SKILL.md` output style, then batch-import older archives incrementally.

---

## Bring Your Own Model (BYOK)

Copy `.env.example` to `.env` and configure any provider you prefer. When no key is set, FavBrain automatically falls back to its deterministic offline `mock` provider so you can explore the full UI immediately.

| Provider | Environment Variables | Notes |
|---|---|---|
| **Ollama (Local, Free)** | `FAVBRAIN_PROVIDER=ollama`, `FAVBRAIN_MODEL=qwen2.5:14b` | 100% offline local inference (`http://localhost:11434/v1`) |
| **OpenAI / DeepSeek / OpenRouter / Moonshot / Qwen** | `FAVBRAIN_API_KEY`, `FAVBRAIN_BASE_URL`, `FAVBRAIN_MODEL` | Any OpenAI-compatible `/v1/chat/completions` endpoint |
| **Anthropic Claude** | `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | Native Anthropic Messages API |
| **Google Gemini** | `GEMINI_API_KEY`, `GEMINI_MODEL` | Native Gemini REST API |
| **Custom Local CLI** | `FAVBRAIN_CLI_CMD` | Pipes prompt to stdin, reads stdout |
| **Offline Mock (Default Fallback)** | `FAVBRAIN_PROVIDER=mock` | Zero API key, deterministic local heuristics |

---

## Connect to AI Coding Agents (MCP Server)

`favbrain mcp` runs **read-only by default** over JSON-RPC 2.0 stdio (pass `--allow-write` to enable `process_queue`):
- `search_stashes(query, platform?, folder?, limit?)`
- `get_stash_detail(item_id)`
- `list_folders()`
- `list_skills(query?)`
- `get_skill_markdown(slug)`
- `list_patterns()`
- `process_queue(item_id?, pattern?, limit?, retry_failed?, provider?)` *(requires `favbrain mcp --allow-write`)*

### Cursor (`.cursor/mcp.json`)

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

### Codex (`~/.codex/config.toml`)

```toml
[mcp_servers.favbrain]
command = "favbrain"
args = ["mcp"]
```

---

## CLI Cheat Sheet

```bash
# Fast-capture into queue (millisecond return) or add & process immediately
favbrain add https://example.org/article --queue --pattern extract_wisdom
favbrain add https://example.org/article --process --pattern viral_teardown

# Inspect Patterns & Queue
favbrain patterns
favbrain queue

# Offline / Official Importers
favbrain import-bookmarks ~/Downloads/bookmarks.html
favbrain import-x ~/Downloads/x-bookmarks.json
favbrain import-github --limit 100
favbrain import-douyin-json ~/Downloads/douyin-open.json
favbrain import-markdown ~/Notes/reading-list.md
favbrain import-inbox ~/Notes/Inbox/

# Process queue (with failed retry), analyze with a pattern, & distill SKILL.md
favbrain process --provider auto --retry-failed
favbrain analyze 1 --pattern fact_check
favbrain distill 1 --export-dir ~/.cursor/skills
```

- **Note on `--pattern skill_distill` & CLI Exit Codes**: `--pattern skill_distill` always exports a `SKILL.md` even if `--no-auto-distill` is passed. Exit codes: `0` = all succeeded; `1` = runtime/pattern error or batch finished with `partial`/`failed` items; `2` = invalid CLI flags or out-of-range `--limit` (`1..200`).

---

## Compliance & Privacy

- **100% Local Storage**: Your bookmarks, compressed `.md.gz` transcripts, and exported `SKILL.md` files live exclusively in `~/.favbrain` (or `$FAVBRAIN_HOME`). Zero cloud sync, zero telemetry.
- **Zero Scraping Hacks**: No browser cookie theft, no CAPTCHA bypass, no unofficial private API scraping. Only SSRF-guarded public HTTP fetches, optional `yt-dlp` public subtitles, official `gh` CLI, and user-exported files.
- **Defense-in-Depth**: SSRF guard blocks private/loopback/link-local IPs across all redirect hops; `.md.gz` transcripts enforce path-traversal containment and a 4 MiB decompression cap; Web UI binds strictly to `127.0.0.1` with XSS-safe rendering and Origin checks.

---

## ⭐ Public Roadmap (Unlocked by Community Demand)

Features are prioritized by real user demand — vote or share your workflow bottlenecks in [GitHub Issues](https://github.com/woshiniudunisaac/FavBrain/issues):

- **`⭐ 50 Stars`**: Step-by-step guide for forwarding links from mobile WeChat to a home computer running WorkBuddy + `FavBrain` for automatic organizing and reply-back.
- **`⭐ 100 Stars`**: Double-click one-click launcher bundles for Windows & macOS (zero terminal required).
- **`⭐ 200 Stars`**: Official compliant integration for the #1 most-voted platform in GitHub Issues / community polls.

### Longer-Term Exploration (v0.2+)

- **Browser Extension**: 1-click stash from Chrome/Arc/Safari directly to `127.0.0.1:8765`.
- **Chat Bot Capture**: Drop links from Telegram / Slack / mobile Shortcuts into your local inbox.
- **Creator Radar**: Track RSS / YouTube / GitHub release feeds and auto-distill recurring patterns into versioned Skills.

---

## 👋 Author & More AI Workflows

- Built by an author sharing plain-language breakdowns of local AI workflows and practical open-source tools.
- **Chinese demos, updates & workflow breakdowns**: Search **`Isaac 睡不着`** on Xiaohongshu / Douyin / Bilibili.
- **Bugs & platform requests**: Open a [GitHub Issue](https://github.com/woshiniudunisaac/FavBrain/issues) anytime.

---

## License

MIT — see [LICENSE](./LICENSE). Contributions welcome via [CONTRIBUTING.md](./CONTRIBUTING.md).
