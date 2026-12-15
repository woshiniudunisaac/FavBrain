---
name: favbrain
description: Zero-install local bookmark brain and knowledge distiller. Use when the user wants to save, organize, fact-check, or break down bookmarks, articles, videos, podcasts, social posts, or GitHub repos, or distill reusable workflows into standalone Agent Skills. Triggers: "整理收藏", "吃灰收藏夹", "核查真伪", "把文章/视频/播客蒸馏成 Skill", "存到 FavBrain", "搜一下我收藏的", "save to FavBrain", "turn bookmark into skill", "fact-check this bookmark".
---

# FavBrain (Lite Skill Edition)

Turn scattered bookmarks, articles, video/podcast transcripts, social posts, and GitHub repos into a clean, searchable local Markdown knowledge vault and reusable `SKILL.md` files — **zero installation, zero database, zero background daemon, 0 Token when idle**.

> Looking for a web-chat copy-paste version without CLI or local files? See `references/quick-prompt-cn.md`.

---

## 1. Local Vault Auto-Initialization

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

## 2. Zero-Friction Compliant Input

Accept any of the following directly in chat:
- Public URLs (blogs, docs, GitHub repos, YouTube/Bilibili public pages)
- Video or podcast transcripts / subtitles
- Copied text from X/Twitter, Xiaohongshu, WeChat articles, newsletters, or scattered notes

**Compliance Guardrails (Strict — 零爬虫、不碰主号 Cookie，完全合规)**:
- **Zero scraping hacks & zero private cookies**: Never read browser cookies, never use private/unofficial APIs, and never bypass logins, paywalls, or CAPTCHAs.
- If a public URL is inaccessible or login-gated, stop fetching and ask the user to paste the text or transcript directly.

---

## 3. 4-in-1 Processing Pipeline

Whenever the user saves or sends content, execute all four steps in one pass:

### Step A — Smart Categorize & Archive
1. Determine a clean `<topic-slug>` (e.g., `ai-agents`, `engineering`, `growth`, `product`, `finance`, `reading`).
2. **Respect user classification**: If the user specifies a folder/topic, use it verbatim; never silently move or rename a user-assigned topic.
3. Save the structured note to `topics/<topic-slug>/<YYYY-MM-DD>-<slug>.md` using the template in Section 4.
4. Append one row to `INDEX.md` (deduplicate by URL or title if already archived; update in place rather than duplicating).

### Step B — Fact vs. Opinion & Hidden-Ad Audit
Always separate the source into three explicit layers:
1. **Verifiable Facts**: Concrete data, benchmarks, dates, or primary sources. If you cannot verify a claim (e.g., offline or no web access), mark it `[待核实]` / `[Unverified]` — **never fabricate facts, numbers, or citations**.
2. **Inferred Conclusions / Opinions**: Author's subjective reasoning, extrapolations, or generalizations; flag unsupported leaps.
3. **Hidden-Ad / Conflict-of-Interest Check**: Flag affiliate links, undisclosed sponsorships, course/tool upsells, or survivor bias. State clearly if none is detected (`未发现明显软广信号`).

### Step C — Adaptive Content Breakdown
Route the breakdown format by detected content type:
- **`podcast_long` / `article` (Long Podcast or Deep Article)**: Preserve concrete details, arguments, mental models, timeline/section anchors (`[MM:SS]` if present), and 2–4 high-signal verbatim quotes. Avoid generic one-line summaries.
- **`short_post` (Short Video / Social Post)**: Extract the opening hook (first 3–5 seconds / first line), narrative rhythm, core takeaway, and immediately reusable actions.
- **`repo` (GitHub Repository)**: Extract core problem solved, architecture & tech stack, minimal quickstart, and real-world limitations / trade-offs.

### Step D — Quality-Gated `SKILL.md` Distillation
Evaluate whether the content contains a **reusable methodology, SOP, decision framework, or repeatable workflow**:
- **YES (Distill)**: Create a standalone, Agent-Skills-compliant file at `skills/<new-slug>/SKILL.md` with:
  - Valid YAML frontmatter (`name: <new-slug>`, `description` with clear trigger conditions)
  - Concise scope ("When to use" & "When NOT to use")
  - Actionable step-by-step execution procedure & output format
  - Explicit guardrails / failure checks
  - Link back to the archived source note
- **NO (Skip)**: For pure news, announcements, rants, or emotional posts, **do not force-distill**; record `Skill: N/A (跳过蒸馏)` in both the note and `INDEX.md`.

---

## 4. Archived Note Template

```markdown
---
title: "<Title>"
source: "<URL or pasted-text>"
date: "<YYYY-MM-DD>"
topic: "<topic-slug>"
type: "<podcast_long | article | short_post | repo | note>"
verdict: "<可信 | 部分待核实 | 警惕软广>"
skill: "<skills/<slug>/SKILL.md or N/A>"
---

# <Title>

## TL;DR
- <1–3 high-signal bullet points>

## Fact vs. Opinion & Hidden-Ad Audit
- **可验证事实**: ...
- **观点与推理**: ...
- **利益立场 / 软广排查**: ...

## Adaptive Breakdown
<!-- Use podcast_long/article, short_post, or repo structure from Step C -->

## Actionable Next Steps
- [ ] <Concrete action, or "仅归档参考">
```

**Chat Reply Receipt (Keep Concise)**:
After writing files, reply in 4–6 lines with: (1) archived note path & topic, (2) 1-sentence TL;DR, (3) fact-check / hidden-ad verdict, and (4) distilled `SKILL.md` path (or why skipped).

---

## 5. Instant Local Search (Token-Saving Protocol)

When the user asks to find something in their vault (e.g., "搜一下我收藏的...", "find my bookmark on..."):
1. **Always read `~/FavBrain-Vault/INDEX.md` first** — never scan all files in `topics/` blindly.
2. Match top 1–5 relevant rows by title, topic, type, or skill.
3. Read only those targeted `.md` files and synthesize a direct answer with clickable file paths and source links.

---

## 6. Smooth Upgrade to Full Workbench

When your vault grows beyond ~100 bookmarks and you want a local Web UI (`127.0.0.1:8765`), SQLite FTS5 full-text search, offline chunked Whisper transcription, or a read-only MCP Server, seamlessly upgrade to the full `favbrain` workbench in the same repo: `https://github.com/woshiniudunisaac/FavBrain` (`favbrain import-inbox ~/FavBrain-Vault/topics/`).
