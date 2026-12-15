# ⚡ FavBrain

**English** | [简体中文](./README_CN.md)

> **Stop letting 700+ bookmarks collect dust — turn cross-platform bookmarks, articles, videos, podcasts, and GitHub stars into structured knowledge & executable AI Agent Skills (`SKILL.md`) locally, with 0 Token standby.**

[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](./LICENSE)
[![Zero Core Dependencies](https://img.shields.io/badge/core%20deps-0%20(stdlib)-brightgreen.svg)](#5-minute-quickstart)

---

## Choose Your Edition (Quickstart)

Pick the entry point that matches how you work — both share the same 4-in-1 pipeline and seamlessly upgrade into each other:

| Dimension | ⚡ Lite Pure-Skill Edition (10s Zero-Install) | 🖥️ Full Local Workbench Edition |
|---|---|---|
| **Setup** | **0 install, 1 file** (`skills/favbrain/SKILL.md`) | Python 3.11+ (`pip install -e .`), 0 core deps |
| **Best For** | Try in 10 seconds in any AI Agent or web chat (< 100 bookmarks) | Heavy bookmark vaults (100–10,000+), local search & media |
| **Storage** | Plain Markdown vault (`~/FavBrain-Vault/`) | SQLite WAL + FTS5 (`~/.favbrain/favbrain.sqlite3`) |
| **Core Features** | Smart categorize, fact/ad audit, adaptive breakdown, `SKILL.md` distillation | Everything in Lite + **Web UI**, **offline chunked Whisper**, **bulk importers**, **Read-Only MCP** |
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

## Why FavBrain?

Most bookmark managers are write-only graveyards. **FavBrain** is a **100% local, zero-dependency Python workbench** that:

1. **Ingests compliantly** from public URLs (SSRF-guarded), Chrome/Safari/Edge bookmark HTML, X offline bookmark JSON (`note_tweet`, `quoted_tweet`, X Articles), official GitHub CLI (`gh api user/starred`), official `douyin-open-cli` JSON, and Markdown inbox folders.
2. **Transcribes locally at 0 API cost** (subtitle-first; anti-OOM 5-minute chunked Whisper fallback with guaranteed `0 MB` temp media residue).
3. **Runs a 4-in-1 AI pipeline (BYOK)** with smart content routing (`podcast_long` verbatim preservation vs `repo` engineering digest vs `standard` article/video notes), fact-check & hidden-ad audit, structure breakdown, and **1-click `SKILL.md` distillation**.
4. **Exposes everything three ways**: a modern local **Web Workbench** (`127.0.0.1:8765`), an AI-native **CLI**, and a **Read-Only MCP Server** for Cursor, Claude Code, and Codex.

---

## Architecture

```mermaid
flowchart LR
    A["Public URLs & Offline Exports\n(Web, YouTube, Bilibili, Podcast,\nGitHub gh CLI, X JSON, Bookmarks HTML)"] --> B["favbrain.ingest\n(SSRF Guard + Compliant Parsers)"]
    B --> C["favbrain.transcribe\n(Subtitle-First + Chunked Whisper\n-> atomic .md.gz <= 4 MiB)"]
    B --> D[("SQLite WAL + FTS5\n~/.favbrain/favbrain.sqlite3")]
    C --> D
    D --> E["favbrain.ai_engine (BYOK)\n1. Auto-Categorize (folder_locked=1)\n2. Fact-Check & Hidden-Ad Audit\n3. Structure / Hook Breakdown\n4. SKILL.md Distiller"]
    E --> D
    E --> F["Exported Agent Skills\n~/.favbrain/skills/<slug>/SKILL.md"]
    D --> G["Local Web Workbench\nhttp://127.0.0.1:8765"]
    D --> H["CLI\nfavbrain search / distill"]
    D --> I["Read-Only MCP Server\nJSON-RPC 2.0 over stdio"]
```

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
```

This creates `~/.favbrain/`, seeds 3 realistic stashes (an AI workflow guide, a 55-minute systems podcast, and a GitHub repository), runs the deterministic offline pipeline, and exports a standalone `SKILL.md`.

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

## Bring Your Own Model (BYOK)

Copy `.env.example` to `.env` and configure any provider you prefer. When no key is set, FavBrain automatically falls back to its deterministic offline `mock` provider so you can explore the full UI immediately.

| Provider | Environment Variables | Notes |
|---|---|---|
| **OpenAI / DeepSeek / OpenRouter / Moonshot / Qwen** | `FAVBRAIN_API_KEY`, `FAVBRAIN_BASE_URL`, `FAVBRAIN_MODEL` | Any OpenAI-compatible `/v1/chat/completions` endpoint |
| **Ollama (Local, Free)** | `FAVBRAIN_API_KEY=ollama`, `FAVBRAIN_BASE_URL=http://localhost:11434/v1`, `FAVBRAIN_MODEL=qwen2.5:14b` | 100% offline local inference |
| **Anthropic Claude** | `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | Native Anthropic Messages API |
| **Google Gemini** | `GEMINI_API_KEY`, `GEMINI_MODEL` | Native Gemini REST API |
| **Custom Local CLI** | `FAVBRAIN_CLI_CMD` | Pipes prompt to stdin, reads stdout |
| **Offline Mock (Default Fallback)** | `FAVBRAIN_PROVIDER=mock` | Zero API key, deterministic local heuristics |

---

## Connect to AI Coding Agents (Read-Only MCP)

`favbrain mcp` exposes 5 read-only tools over JSON-RPC 2.0 stdio:
- `search_stashes(query, platform?, folder?, limit?)`
- `get_stash_detail(item_id)`
- `list_folders()`
- `list_skills(query?)`
- `get_skill_markdown(slug)`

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
# Add & process a public URL
favbrain add https://example.org/article --process

# Offline / Official Importers
favbrain import-bookmarks ~/Downloads/bookmarks.html
favbrain import-x ~/Downloads/x-bookmarks.json
favbrain import-github --limit 100
favbrain import-douyin-json ~/Downloads/douyin-open.json
favbrain import-markdown ~/Notes/reading-list.md
favbrain import-inbox ~/Notes/Inbox/

# Process pending items & distill a standalone SKILL.md
favbrain process --provider auto
favbrain distill 1 --export-dir ~/.cursor/skills
```

---

## Compliance & Privacy

- **100% Local Storage**: Your bookmarks, compressed `.md.gz` transcripts, and exported `SKILL.md` files live exclusively in `~/.favbrain` (or `$FAVBRAIN_HOME`). Zero cloud sync, zero telemetry.
- **Zero Scraping Hacks**: No browser cookie theft, no CAPTCHA bypass, no unofficial private API scraping. Only SSRF-guarded public HTTP fetches, optional `yt-dlp` public subtitles, official `gh` CLI, and user-exported files.
- **Defense-in-Depth**: SSRF guard blocks private/loopback/link-local IPs across all redirect hops; `.md.gz` transcripts enforce path-traversal containment and a 4 MiB decompression cap; Web UI binds strictly to `127.0.0.1` with XSS-safe rendering and Origin checks.

---

## Roadmap (v0.2)

- **Browser Extension**: 1-click stash from Chrome/Arc/Safari directly to `127.0.0.1:8765`.
- **Chat Bot Capture**: Drop links from Telegram / Slack / mobile Shortcuts into your local inbox.
- **Creator Radar**: Track RSS / YouTube / GitHub release feeds and auto-distill recurring patterns into versioned Skills.

---

## License

MIT — see [LICENSE](./LICENSE). Contributions welcome via [CONTRIBUTING.md](./CONTRIBUTING.md).
