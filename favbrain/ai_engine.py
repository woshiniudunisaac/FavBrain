"""4-in-1 AI Processing Pipeline: smart routing, categorization, fact-check, breakdown, and SKILL.md distiller.

Domain: AI Knowledge Processing
IO: Invokes configured LLMProvider (or deterministic offline mock) and persists results via Storage.
"""

from __future__ import annotations

import re
import threading
import urllib.parse
from pathlib import Path
from typing import Any

from favbrain.config import validate_limit
from favbrain.ingest import hydrate_queued_item
from favbrain.patterns import PatternSpec, load_pattern
from favbrain.providers import LLMProvider, MockHeuristicProvider, resolve_provider
from favbrain.storage import DEFAULT_PROCESSING_LEASE_SEC, StaleClaimError, Storage, slugify
from favbrain.transcribe import detect_local_asr_backend, transcribe_media_to_archive

FOLDER_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    ("ai-workflows", ("agent", "llm", "prompt", "mcp", "skill", "rag", "workflow", "claude", "gpt", "ollama", "whisper", "ai", "工作流", "提示词", "智能体", "大模型", "语音转写", "蒸馏")),
    ("dev-open-source", ("github", "python", "rust", "typescript", "sqlite", "cli", "docker", "api", "repo", "open-source", "git", "code", "开源", "代码", "工具链", "数据库")),
    ("content-growth", ("hook", "viral", "youtube", "newsletter", "creator", "audience", "retention", "thumbnail", "storytelling", "seo", "爆款", "选题", "钩子", "小红书", "抖音", "自媒体", "留存", "口播")),
    ("business-product", ("pricing", "saas", "startup", "product", "growth", "revenue", "market", "strategy", "founder", "positioning", "商业", "产品", "定价", "增长", "变现", "定位")),
    ("research-learning", ("paper", "study", "podcast", "interview", "book", "mental model", "research", "history", "science", "framework", "播客", "方法论", "研究", "访谈", "论文", "书单")),
]

PROMO_MARKERS = (
    "sponsor", "sponsored", "discount code", "promo code", "affiliate", "use code",
    "sign up today", "limited offer", "buy now", "link in bio", "paid partnership",
    "赞助", "优惠码", "返佣", "推广", "限时优惠", "点击购买",
)

OPINION_MARKERS = (
    "i think", "in my opinion", "believe", "probably", "should", "best", "worst",
    "feels like", "underrated", "overrated", "我认为", "我觉得", "可能", "应该",
)

WORKFLOW_KEYWORDS = (
    "workflow", "how to", "guide", "checklist", "step", "architecture", "framework",
    "playbook", "tutorial", "pattern", "pipeline", "agent", "skill", "prompt", "cli",
    "指南", "教程", "工作流", "步骤", "清单", "框架",
)


def classify_route(item: dict[str, Any]) -> str:
    """Smart content router: podcast_long | repo | standard."""
    platform = str(item.get("platform") or "web").lower()
    duration_sec = int(item.get("duration_sec") or 0)
    if platform in ("xiaoyuzhou", "podcast_rss") or duration_sec >= 1800:
        return "podcast_long"
    if platform == "github":
        return "repo"
    return "standard"


def suggest_folder_slug(title: str, text: str, platform: str) -> str:
    """Heuristic folder classifier across the 6 default folders."""
    if platform == "github":
        haystack = f"{title} {text[:1500]}".lower()
        if any(k in haystack for k in ("agent", "llm", "mcp", "prompt", "ai")):
            return "ai-workflows"
        return "dev-open-source"
    haystack = f"{title} {text[:3000]}".lower()
    best_slug = "inbox-misc"
    best_score = 0
    for slug, keywords in FOLDER_KEYWORDS:
        score = sum(1 for kw in keywords if kw in haystack)
        if score > best_score:
            best_score = score
            best_slug = slug
    return best_slug


def _split_sentences(text: str) -> list[str]:
    clean = re.sub(r"\s+", " ", (text or "").strip())
    if not clean:
        return []
    parts = re.split(r"(?<=[.!?。！？])\s+|\n+", clean)
    return [p.strip() for p in parts if len(p.strip()) >= 12]


def _extract_source_text(storage: Storage, item: dict[str, Any]) -> str:
    parts: list[str] = []
    if item.get("transcript_path"):
        try:
            parts.append(storage.read_transcript(item["transcript_path"]))
        except Exception:
            pass
    if item.get("raw_text"):
        parts.append(str(item["raw_text"]))
    elif item.get("summary"):
        parts.append(str(item["summary"]))
    return "\n\n".join(p for p in parts if p).strip()


# --- Deterministic Mock Generators (Zero API Key) ---


def _mock_structured_md(item: dict[str, Any], route: str, source_text: str) -> tuple[str, str]:
    title = item.get("title") or "Untitled Stash"
    author = item.get("author") or "Unknown"
    sentences = _split_sentences(source_text)
    lead = sentences[0] if sentences else f"Saved from {item.get('platform', 'web')}: {title}."

    if route == "podcast_long":
        dur_min = max(1, int(item.get("duration_sec") or 0) // 60)
        ts_lines = [ln.strip() for ln in source_text.splitlines() if re.search(r"\[\d{2}:\d{2}", ln)]
        highlights = ts_lines[:5] if ts_lines else [
            f"- `[00:00]` Opening context: {lead[:160]}",
            f"- `[10:00]` Core framework discussion and practical trade-offs.",
            f"- `[25:00]` Actionable recommendations and lessons learned.",
        ]
        verbatim_chunks = [p.strip() for p in source_text.split("\n\n") if p.strip()][:6]
        if not verbatim_chunks:
            verbatim_chunks = [lead]
        toc_lines = [f"- [Section {i}: Key Segment {i}](#section-{i})" for i in range(1, len(verbatim_chunks) + 1)]
        sec_blocks = "\n\n".join(
            f"### Section {i}\n\n{chunk}" for i, chunk in enumerate(verbatim_chunks, start=1)
        )
        md = (
            f"## Top Summary\n\n"
            f"- **Episode**: {title}\n"
            f"- **Host / Guest**: {author}\n"
            f"- **Duration**: ~{dur_min} min (`podcast_long` verbatim preservation mode)\n"
            f"- **Core Thesis**: {lead}\n\n"
            f"## Timestamped Highlights\n\n"
            + "\n".join(highlights)
            + "\n\n## Table of Contents\n\n"
            + "\n".join(toc_lines)
            + "\n\n## Verbatim Preserved Sections\n\n"
            + sec_blocks
            + "\n"
        )
        return lead[:240], md

    if route == "repo":
        bullets = sentences[:5] or [lead]
        md = (
            f"## README Digest\n\n"
            f"- **Repository**: `{title}`\n"
            f"- **Author**: {author}\n"
            f"- **Overview**: {lead}\n\n"
            f"## Quickstart\n\n"
            f"```bash\n"
            f"git clone {_safe_source_ref(str(item.get('url') or ''))}\n"
            f"# Inspect README and run the local entrypoint\n"
            f"```\n\n"
            f"## Engineering Highlights\n\n"
            + "\n".join(f"- {b[:200]}" for b in bullets)
            + "\n"
        )
        return lead[:240], md

    # standard route
    key_points = sentences[:5] or [lead]
    md = (
        f"## Executive Summary\n\n"
        f"{lead}\n\n"
        f"## Key Takeaways\n\n"
        + "\n".join(f"- {pt[:220]}" for pt in key_points)
        + "\n\n## Source Context\n\n"
        f"- **Author**: {author}\n"
        f"- **Platform**: {item.get('platform', 'web')}\n"
    )
    return lead[:240], md


def _mock_fact_check_md(item: dict[str, Any], source_text: str) -> str:
    sentences = _split_sentences(source_text)
    verifiable: list[str] = []
    opinions: list[str] = []
    promos: list[str] = []

    for s in sentences[:25]:
        low = s.lower()
        if any(m in low for m in PROMO_MARKERS):
            promos.append(s[:220])
        elif re.search(r"\b\d+(?:\.\d+)?%|\b\d{4}\b|\$\d+|\b\d+\s*(?:ms|sec|min|hours|gb|mb|x)\b", low):
            verifiable.append(s[:220])
        elif any(m in low for m in OPINION_MARKERS):
            opinions.append(s[:220])

    if not verifiable and sentences:
        verifiable.append(f"Primary stated fact: {sentences[0][:200]}")
    if not opinions and len(sentences) > 1:
        opinions.append(f"Author framing / judgment: {sentences[1][:200]}")

    trust_level = "Caution — Promotional Signals Detected" if promos else "Clean — No Obvious Hidden-Ad Signals"
    promo_block = (
        "\n".join(f"- ⚠️ {p}" for p in promos)
        if promos
        else "- None detected in the captured text."
    )
    return (
        f"## Trust Summary\n\n"
        f"- **Assessment**: {trust_level}\n"
        f"- **Signals Checked**: Quantitative claims, subjective framing, and affiliate/sponsor markers.\n\n"
        f"## Verifiable Claims\n\n"
        + ("\n".join(f"- {v}" for v in verifiable[:5]) or "- No specific quantitative claims extracted.")
        + "\n\n## Subjective Opinions\n\n"
        + ("\n".join(f"- {o}" for o in opinions[:5]) or "- Minimal opinionated language detected.")
        + "\n\n## Promo / Hidden-Ad Signals\n\n"
        + promo_block
        + "\n"
    )


def _mock_deconstruct_md(item: dict[str, Any], route: str, source_text: str) -> tuple[str, str]:
    if route == "podcast_long":
        return (
            "skipped",
            "## Structure Breakdown Skipped\n\n"
            "- **Reason**: Long-form podcast (`podcast_long` route). Short-video hook deconstruction is intentionally skipped in favor of verbatim preservation and timestamped highlights.\n",
        )
    if route == "repo":
        return (
            "skipped",
            "## Structure Breakdown Skipped\n\n"
            "- **Reason**: Open-source repository (`repo` route). Viral/hook deconstruction is intentionally skipped in favor of README digest and engineering highlights.\n",
        )

    sentences = _split_sentences(source_text)
    hook = sentences[0] if sentences else (item.get("title") or "Direct headline hook")
    beats = sentences[1:5] or ["Context setup and problem framing.", "Core method or insight.", "Actionable takeaway."]
    md = (
        f"## Opening Hook Mechanics\n\n"
        f"- **Hook Line**: {hook[:220]}\n"
        f"- **Mechanism**: Problem-first / clarity framing designed to anchor reader attention immediately.\n\n"
        f"## Beat-by-Beat Structure Map\n\n"
        + "\n".join(f"{idx}. {b[:200]}" for idx, b in enumerate(beats, start=1))
        + "\n\n## Reusable Takeaways\n\n"
        f"- Lead with the concrete outcome or tension before explaining background.\n"
        f"- Group steps into scannable, verifiable milestones.\n"
    )
    return "done", md


_WIN_DRIVE_RE = re.compile(r"^[A-Za-z]:[\\/]")
_UNC_PATH_RE = re.compile(r"^(?:\\\\|//)[^\\/]+[\\/][^\\/]+")


def _extract_leaf_name(raw_path: str) -> str:
    """Extract a safe filename leaf across POSIX, Windows drive, and UNC paths."""
    no_frag = raw_path.split("#", 1)[0].split("?", 1)[0]
    is_unc = bool(_UNC_PATH_RE.match(no_frag))
    cleaned = re.sub(r"^(?:file|local|local-note)://", "", no_frag, flags=re.IGNORECASE)
    cleaned = urllib.parse.unquote(cleaned)
    parts = [
        seg
        for seg in re.split(r"[\\/]+", cleaned)
        if seg and not re.fullmatch(r"[A-Za-z]:", seg)
    ]
    if is_unc and len(parts) <= 2:
        return "note"
    return parts[-1] if parts else "note"


def _safe_source_ref(url: str) -> str:
    """Return a privacy-safe source reference for LLM prompts and SKILL.md (never expose local absolute paths)."""
    raw = (url or "").strip()
    if not raw:
        return "local-note"
    if raw.startswith(("http://", "https://")):
        return raw
    if raw.startswith("local-note://"):
        body = raw[len("local-note://"):].split("#", 1)[0]
        if "/" not in body and "\\" not in body and not _WIN_DRIVE_RE.match(body):
            return raw
        return f"local-note://{_extract_leaf_name(raw)}"
    if (
        raw.startswith(("file://", "local://", "/"))
        or _WIN_DRIVE_RE.match(raw)
        or _UNC_PATH_RE.match(raw)
        or "\\" in raw
    ):
        return f"local-note://{_extract_leaf_name(raw)}"
    return raw


def _mock_distill_skill_md(item: dict[str, Any], source_text: str) -> tuple[str, str, str, str]:
    title = (item.get("title") or "Reusable Workflow").strip()
    slug = slugify(title, fallback=f"stash-skill-{item.get('id', 1)}")
    name = slug
    sentences = _split_sentences(source_text)
    desc_core = sentences[0][:140] if sentences else f"Apply the workflow and best practices distilled from {title}."
    description = f"Use when executing or reviewing workflows related to {title}. {desc_core}".replace("\n", " ").strip()
    steps = sentences[:5] or [
        "Define the target scope and inputs clearly before acting.",
        "Follow the core structured steps distilled from the source material.",
        "Verify outputs against objective checks before marking complete.",
    ]
    source_ref = _safe_source_ref(str(item.get("url") or ""))
    md = (
        f"---\n"
        f"name: {name}\n"
        f'description: "{description.replace(chr(34), chr(39))}"\n'
        f"---\n\n"
        f"# {title}\n\n"
        f"> Distilled by `FavBrain` from `{item.get('platform', 'web')}` source: {source_ref}\n\n"
        f"## When to Use (Trigger Scenarios)\n\n"
        f"- When a user asks for a structured, repeatable process covering **{title}**.\n"
        f"- When auditing or refactoring an existing workflow against the principles captured in this stash.\n\n"
        f"## Step-by-Step Workflow\n\n"
        + "\n".join(f"{i}. {s[:220]}" for i, s in enumerate(steps, start=1))
        + "\n\n## Verification Checklist\n\n"
        f"- [ ] Inputs and constraints are explicitly validated before execution.\n"
        f"- [ ] Each step produces a concrete, inspectable artifact or command output.\n"
        f"- [ ] Edge cases and failure modes have been checked.\n\n"
        f"## Anti-Patterns\n\n"
        f"- Skipping verification or relying on unverified assumptions.\n"
        f"- Copying surface tactics without matching the underlying constraints.\n"
    )
    return slug, name, description, md


def _first_summary_line(md: str, fallback: str = "") -> str:
    for ln in md.splitlines():
        clean = ln.strip()
        if not clean or clean.startswith("#") or clean.startswith("```"):
            continue
        clean = clean.lstrip("-*• ").strip()
        if clean:
            return clean[:240]
    return (fallback or "")[:240]


def _mock_extract_wisdom_md(item: dict[str, Any], source_text: str) -> tuple[str, str]:
    title = item.get("title") or "Untitled Stash"
    sentences = _split_sentences(source_text)
    lead = sentences[0] if sentences else f"Key distilled wisdom from {title}."
    insights = sentences[:4] or [lead]
    counter = [s for s in sentences if any(w in s.lower() for w in ("not ", "never ", "beat", "instead", "most ", "rather", "反", "不要", "其实"))][:3]
    if not counter:
        counter = [f"Prioritize durable local-first signal over passive bookmark hoarding in {title}."]
    quotes = [f"> \"{s[:200]}\"" for s in sentences[:3]] or [f"> \"{lead[:200]}\""]
    actions = [
        f"- [ ] Turn `{title}` into one repeatable check or template this week.",
        "- [ ] Archive supporting facts separately from author framing.",
    ]
    md = (
        f"## Core Insights\n\n"
        + "\n".join(f"- {s[:220]}" for s in insights)
        + "\n\n## Counter-Intuitive Ideas\n\n"
        + "\n".join(f"- {c[:220]}" for c in counter)
        + "\n\n## Verbatim Quotes\n\n"
        + "\n".join(quotes)
        + "\n\n## Actionable Items\n\n"
        + "\n".join(actions)
        + "\n"
    )
    return lead[:240], md


def _mock_viral_teardown_md(item: dict[str, Any], source_text: str) -> tuple[str, str]:
    title = item.get("title") or "Untitled Stash"
    sentences = _split_sentences(source_text)
    hook = sentences[0] if sentences else title
    beats = sentences[1:4] or [
        "Set up a relatable friction point or common failure mode.",
        "Deliver the concrete shift or mechanism with proof.",
        "Close with an immediately executable checklist.",
    ]
    md = (
        f"## Opening Hook Mechanics\n\n"
        f"- **First-Line / 3-Second Hook**: {hook[:220]}\n"
        f"- **Why It Stops Scroll**: Opens with clear tension or concrete contrast rather than warm-up fluff.\n\n"
        f"## Pacing & Structure Rhythm\n\n"
        + "\n".join(f"{idx}. **Beat {idx}**: {b[:200]}" for idx, b in enumerate(beats, start=1))
        + "\n\n## Emotional Triggers\n\n"
        f"- **Curiosity Gap + Relief**: Names the exact cost of inaction and offers a low-friction fix.\n"
        f"- **Authority via Specificity**: Grounds claims in concrete steps, numbers, or artifacts.\n\n"
        f"## Reusable Template\n\n"
        f"1. `[Hook]` State the counter-intuitive failure mode or 10x leverage outcome in sentence 1.\n"
        f"2. `[Proof]` Anchor with 1 concrete number, failure example, or benchmark.\n"
        f"3. `[Steps]` Deliver 3 numbered actions the reader can copy in under 5 minutes.\n"
    )
    return hook[:240], md


def _mock_fact_check_pattern_md(item: dict[str, Any], source_text: str) -> tuple[str, str]:
    sentences = _split_sentences(source_text)
    verifiable: list[str] = []
    opinions: list[str] = []
    promos: list[str] = []
    for s in sentences[:25]:
        low = s.lower()
        if any(m in low for m in PROMO_MARKERS):
            promos.append(s[:220])
        elif re.search(r"\b\d+(?:\.\d+)?%|\b\d{4}\b|\$\d+|\b\d+\s*(?:ms|sec|min|hours|gb|mb|x)\b", low):
            verifiable.append(s[:220])
        elif any(m in low for m in OPINION_MARKERS):
            opinions.append(s[:220])
    if not verifiable and sentences:
        verifiable.append(f"[Unverified claim] {sentences[0][:200]}")
    if not opinions and len(sentences) > 1:
        opinions.append(f"[Subjective framing] {sentences[1][:200]}")

    verdict = "Caution — Promotional / Unverified Signals" if promos else "Clean — Separate Facts & Opinions Checked"
    md = (
        f"## Trust Verdict\n\n"
        f"- **Verdict**: {verdict}\n"
        f"- **Pattern**: `fact_check`\n\n"
        f"## Verifiable Facts vs. Opinions\n\n"
        + ("\n".join(f"- **Fact / Claim**: {v}" for v in verifiable[:4]) or "- No quantitative facts detected.")
        + "\n"
        + ("\n".join(f"- **Opinion / Inference**: {o}" for o in opinions[:4]) or "- No explicit opinion markers detected.")
        + "\n\n## Reasoning Gaps & Biases\n\n"
        f"- Check sample size, baseline comparisons, and survivorship bias behind headline claims.\n\n"
        f"## Items Requiring Verification\n\n"
        + ("\n".join(f"- [Unverified] {v}" for v in verifiable[:3]) or "- [Unverified] Primary source citation not included in snippet.")
        + "\n\n## Promo / Hidden-Ad Signals\n\n"
        + ("\n".join(f"- ⚠️ {p}" for p in promos) if promos else "- None detected in the captured text.")
        + "\n"
    )
    return verdict, md


def _mock_skill_distill_structured_md(item: dict[str, Any], source_text: str) -> tuple[str, str]:
    title = item.get("title") or "Reusable Workflow"
    sentences = _split_sentences(source_text)
    lead = sentences[0] if sentences else f"Distill {title} into an executable Agent SKILL.md."
    steps = sentences[:5] or [
        "Validate inputs and constraints upfront.",
        "Execute the core workflow step-by-step.",
        "Verify concrete outputs before reporting completion.",
    ]
    md = (
        f"## Skill Blueprint\n\n"
        f"- **Target Skill**: `{slugify(title, fallback='distilled-skill')}`\n"
        f"- **Purpose**: {lead[:220]}\n\n"
        f"## Trigger Scenarios\n\n"
        f"- When executing or auditing repeatable workflows for **{title}**.\n\n"
        f"## Core Steps\n\n"
        + "\n".join(f"{i}. {s[:220]}" for i, s in enumerate(steps, start=1))
        + "\n\n## Guardrails\n\n"
        f"- Verify outputs objectively; never skip edge-case checks.\n"
    )
    return lead[:240], md


def _mock_custom_pattern_md(
    item: dict[str, Any],
    pattern_spec: PatternSpec,
    source_text: str,
) -> tuple[str, str]:
    title = item.get("title") or "Untitled Stash"
    sentences = _split_sentences(source_text)
    lead = sentences[0] if sentences else f"Processed '{title}' with custom pattern '{pattern_spec.name}'."
    directive_lines = [
        ln.strip()
        for ln in pattern_spec.system_prompt.splitlines()
        if ln.strip() and not ln.strip().startswith("#")
    ][:3]
    directive_summary = " ".join(directive_lines)[:240] or pattern_spec.description
    bullets = sentences[:5] or [lead]
    md = (
        f"## Pattern: {pattern_spec.title}\n\n"
        f"- **Pattern Name**: `{pattern_spec.name}` (`{pattern_spec.source}`)\n"
        f"- **Item**: {title}\n\n"
        f"## Pattern Directive Summary\n\n"
        f"{directive_summary}\n\n"
        f"## Extracted Output\n\n"
        + "\n".join(f"- {b[:220]}" for b in bullets)
        + "\n\n## Actionable Takeaways\n\n"
        f"- Review extracted points against `{pattern_spec.name}` criteria before archiving.\n"
    )
    return lead[:240], md


# --- Live LLM Helpers ---


def _ensure_skill_frontmatter(md: str, fallback_slug: str, fallback_desc: str) -> tuple[str, str, str, str]:
    text = md.strip()
    # Strip outer markdown code fence if the model wrapped the whole SKILL.md
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\n", "", text)
        text = re.sub(r"\n```$", "", text).strip()
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.DOTALL)
    slug = fallback_slug
    name = fallback_slug
    description = fallback_desc
    if m:
        fm = m.group(1)
        nm = re.search(r"^name:\s*(.+)$", fm, re.MULTILINE)
        dm = re.search(r"^description:\s*(.+)$", fm, re.MULTILINE)
        if nm:
            name = nm.group(1).strip().strip("\"'")
            slug = slugify(name, fallback=fallback_slug)
        if dm:
            description = dm.group(1).strip().strip("\"'")
    else:
        header = (
            f"---\n"
            f"name: {fallback_slug}\n"
            f'description: "{fallback_desc.replace(chr(34), chr(39))}"\n'
            f"---\n\n"
        )
        text = header + text
    return slug, name, description, text + "\n"


def _is_auto_distill_eligible(item: dict[str, Any], route: str, source_text: str) -> bool:
    if route == "podcast_long":
        return True
    haystack = f"{item.get('title', '')} {source_text[:1500]}".lower()
    if len(source_text) >= 240 and any(k in haystack for k in WORKFLOW_KEYWORDS):
        return True
    return False


# --- Public Pipeline Entrypoints ---


def distill_skill(
    storage: Storage,
    item_id: int,
    *,
    provider: LLMProvider | None = None,
    provider_name: str | None = None,
    export_dir: Path | None = None,
    expected_claim_token: str | None = None,
) -> dict[str, Any]:
    """Distill a single stashed item into a standalone Agent SKILL.md and export it."""
    item = storage.get_item(item_id, include_transcript=True)
    if not item:
        raise KeyError(f"Item {item_id} not found")
    if expected_claim_token is not None and not storage.verify_claim_token(item_id, expected_claim_token):
        raise StaleClaimError(
            f"Stale claim token for item {item_id}; refusing to distill SKILL.md"
        )
    llm = provider or resolve_provider(provider_name)
    source_text = _extract_source_text(storage, item)

    if isinstance(llm, MockHeuristicProvider):
        slug, name, description, md = _mock_distill_skill_md(item, source_text)
    else:
        fallback_slug = slugify(item.get("title") or f"skill-{item_id}")
        fallback_desc = f"Reusable workflow distilled from {item.get('title', '')}."
        sys_prompt = (
            "You are an expert AI Agent Skill architect. Convert the provided source material into a "
            "standalone, executable SKILL.md with YAML frontmatter (`name` in kebab-case, `description`), "
            "followed by: Trigger Scenarios, Step-by-Step Workflow, Verification Checklist, and Anti-Patterns. "
            "Output ONLY valid Markdown starting with `---`."
        )
        user_prompt = (
            f"Title: {item.get('title')}\n"
            f"Platform: {item.get('platform')}\n"
            f"Source: {_safe_source_ref(str(item.get('url') or ''))}\n\n"
            f"Content:\n{source_text[:24000]}"
        )
        raw_md = llm.generate(sys_prompt, user_prompt, temperature=0.2)
        slug, name, description, md = _ensure_skill_frontmatter(raw_md, fallback_slug, fallback_desc)

    return storage.save_skill(
        item_id=item_id,
        slug=slug,
        name=name,
        description=description,
        markdown=md,
        export_dir=export_dir,
        expected_claim_token=expected_claim_token,
    )


def _build_llm_context(item: dict[str, Any], route: str, source_text: str) -> str:
    return (
        f"Title: {item.get('title')}\n"
        f"Author: {item.get('author')}\n"
        f"Platform: {item.get('platform')}\n"
        f"Route: {route}\n"
        f"Source: {_safe_source_ref(str(item.get('url') or ''))}\n\n"
        f"Content:\n{source_text[:24000]}"
    )


def _run_pattern_pipeline(
    item: dict[str, Any],
    *,
    llm: LLMProvider,
    route: str,
    source_text: str,
    pattern_spec: PatternSpec,
) -> tuple[str, str, str, str, str]:
    """Execute either mock heuristics or live LLM calls according to the active PatternSpec.

    Returns (summary, structured_md, fact_check_md, deconstruct_md, deconstruct_status).
    """
    existing_fc = str(item.get("fact_check_md") or "")
    existing_dec = str(item.get("deconstruct_md") or "")
    existing_dec_status = str(item.get("deconstruct_status") or "pending")
    is_mock = isinstance(llm, MockHeuristicProvider)

    if pattern_spec.name == "default" and pattern_spec.source == "builtin":
        if is_mock:
            summary, structured_md = _mock_structured_md(item, route, source_text)
            fact_check_md = _mock_fact_check_md(item, source_text)
            deconstruct_status, deconstruct_md = _mock_deconstruct_md(item, route, source_text)
            return summary, structured_md, fact_check_md, deconstruct_md, deconstruct_status

        context = _build_llm_context(item, route, source_text)
        if route == "podcast_long":
            struct_sys = (
                "Produce verbatim-preserving podcast notes in Markdown with these exact H2 sections: "
                "## Top Summary, ## Timestamped Highlights, ## Table of Contents, ## Verbatim Preserved Sections."
            )
        elif route == "repo":
            struct_sys = (
                "Produce engineering repository notes in Markdown with these exact H2 sections: "
                "## README Digest, ## Quickstart, ## Engineering Highlights."
            )
        else:
            struct_sys = (
                "Produce concise structured notes in Markdown with these exact H2 sections: "
                "## Executive Summary, ## Key Takeaways, ## Actionable Insights."
            )
        structured_md = llm.generate(struct_sys, context)
        summary = _first_summary_line(structured_md, item.get("summary", ""))

        fc_sys = (
            "Audit the content for factual reliability and promotional bias. Output Markdown with H2 sections: "
            "## Trust Summary, ## Verifiable Claims, ## Subjective Opinions, ## Promo / Hidden-Ad Signals."
        )
        fact_check_md = llm.generate(fc_sys, context)

        if route in ("podcast_long", "repo"):
            deconstruct_status, deconstruct_md = _mock_deconstruct_md(item, route, source_text)
        else:
            dec_sys = (
                "Deconstruct the content's structure and hook mechanics. Output Markdown with H2 sections: "
                "## Opening Hook Mechanics, ## Beat-by-Beat Structure Map, ## Reusable Takeaways."
            )
            deconstruct_status = "done"
            deconstruct_md = llm.generate(dec_sys, context)
        return summary, structured_md, fact_check_md, deconstruct_md, deconstruct_status

    if pattern_spec.name == "extract_wisdom" and pattern_spec.source == "builtin":
        if is_mock:
            summary, structured_md = _mock_extract_wisdom_md(item, source_text)
            fact_check_md = existing_fc or _mock_fact_check_md(item, source_text)
            if existing_dec:
                deconstruct_status, deconstruct_md = existing_dec_status, existing_dec
            else:
                deconstruct_status, deconstruct_md = _mock_deconstruct_md(item, route, source_text)
        else:
            context = _build_llm_context(item, route, source_text)
            structured_md = llm.generate(pattern_spec.system_prompt, context)
            summary = _first_summary_line(structured_md, item.get("summary", ""))
            fact_check_md = existing_fc
            deconstruct_md = existing_dec
            deconstruct_status = existing_dec_status if existing_dec else "skipped"
        return summary, structured_md, fact_check_md, deconstruct_md, deconstruct_status

    if pattern_spec.name == "viral_teardown" and pattern_spec.source == "builtin":
        if is_mock:
            summary, teardown_md = _mock_viral_teardown_md(item, source_text)
            fact_check_md = existing_fc or _mock_fact_check_md(item, source_text)
        else:
            context = _build_llm_context(item, route, source_text)
            teardown_md = llm.generate(pattern_spec.system_prompt, context)
            summary = _first_summary_line(teardown_md, item.get("summary", ""))
            fact_check_md = existing_fc
        return summary, teardown_md, fact_check_md, teardown_md, "done"

    if pattern_spec.name == "fact_check" and pattern_spec.source == "builtin":
        if is_mock:
            summary, fc_md = _mock_fact_check_pattern_md(item, source_text)
            if existing_dec:
                deconstruct_status, deconstruct_md = existing_dec_status, existing_dec
            else:
                deconstruct_status, deconstruct_md = _mock_deconstruct_md(item, route, source_text)
        else:
            context = _build_llm_context(item, route, source_text)
            fc_md = llm.generate(pattern_spec.system_prompt, context)
            summary = _first_summary_line(fc_md, item.get("summary", ""))
            deconstruct_md = existing_dec
            deconstruct_status = existing_dec_status if existing_dec else "skipped"
        return summary, fc_md, fc_md, deconstruct_md, deconstruct_status

    if pattern_spec.name == "skill_distill" and pattern_spec.source == "builtin":
        if is_mock:
            summary, structured_md = _mock_skill_distill_structured_md(item, source_text)
            fact_check_md = existing_fc or _mock_fact_check_md(item, source_text)
            if existing_dec:
                deconstruct_status, deconstruct_md = existing_dec_status, existing_dec
            else:
                deconstruct_status, deconstruct_md = _mock_deconstruct_md(item, route, source_text)
        else:
            context = _build_llm_context(item, route, source_text)
            structured_md = llm.generate(pattern_spec.system_prompt, context)
            summary = _first_summary_line(structured_md, item.get("summary", ""))
            fact_check_md = existing_fc
            deconstruct_md = existing_dec
            deconstruct_status = existing_dec_status if existing_dec else "skipped"
        return summary, structured_md, fact_check_md, deconstruct_md, deconstruct_status

    # Custom user-defined Markdown pattern (~/.favbrain/patterns/<name>.md)
    if is_mock:
        summary, structured_md = _mock_custom_pattern_md(item, pattern_spec, source_text)
        fact_check_md = existing_fc or _mock_fact_check_md(item, source_text)
        if existing_dec:
            deconstruct_status, deconstruct_md = existing_dec_status, existing_dec
        else:
            deconstruct_status, deconstruct_md = _mock_deconstruct_md(item, route, source_text)
    else:
        context = _build_llm_context(item, route, source_text)
        structured_md = llm.generate(pattern_spec.system_prompt, context)
        summary = _first_summary_line(structured_md, item.get("summary", ""))
        fact_check_md = existing_fc
        deconstruct_md = existing_dec
        deconstruct_status = existing_dec_status if existing_dec else "skipped"
    return summary, structured_md, fact_check_md, deconstruct_md, deconstruct_status


class _LeaseHeartbeat:
    """Background daemon heartbeat renewing processing_started_at while an active worker runs."""

    def __init__(
        self,
        storage: Storage,
        item_id: int,
        claim_token: str,
        *,
        interval_sec: float,
    ) -> None:
        self.storage = storage
        self.item_id = item_id
        self.claim_token = claim_token
        self.interval_sec = float(interval_sec)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.lost_lease = False

    def __enter__(self) -> "_LeaseHeartbeat":
        if self.claim_token and self.interval_sec > 0:
            self._thread = threading.Thread(
                target=self._run,
                name=f"favbrain-lease-{self.item_id}",
                daemon=True,
            )
            self._thread.start()
        return self

    def _run(self) -> None:
        while not self._stop.wait(self.interval_sec):
            try:
                renewed = self.storage.renew_processing_lease(
                    self.item_id,
                    claim_token=self.claim_token,
                )
            except Exception:
                continue
            if not renewed:
                self.lost_lease = True
                break

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)


def process_item(
    storage: Storage,
    item_id: int,
    *,
    provider: LLMProvider | None = None,
    provider_name: str | None = None,
    auto_distill: bool = True,
    pattern: str | None = None,
    from_queue: bool = False,
    retry_failed: bool = False,
    stale_after_sec: float = DEFAULT_PROCESSING_LEASE_SEC,
    heartbeat_interval_sec: float | None = None,
) -> dict[str, Any]:
    """Run the modular Pattern + Queue AI processing pipeline on a single item."""
    item = storage.get_item(item_id, include_transcript=True)
    if not item:
        raise KeyError(f"Item {item_id} not found")

    explicit_pattern = pattern.strip() if (pattern is not None and pattern.strip()) else None
    pattern_spec: PatternSpec | None = None
    claim_pattern: str | None = None
    if explicit_pattern is not None:
        pattern_spec = load_pattern(explicit_pattern, patterns_dir=storage.config.patterns_dir)
        claim_pattern = pattern_spec.name

    if from_queue:
        allowed = (
            ("queued", "pending", "failed", "error", "partial")
            if retry_failed
            else ("queued", "pending")
        )
        claimed = storage.claim_item_for_processing(
            item_id,
            allowed_statuses=allowed,
            pattern=claim_pattern,
            stale_after_sec=stale_after_sec,
        )
        if claimed is None:
            return {
                "item": storage.get_item(item_id) or item,
                "skipped": True,
                "route": classify_route(item),
                "provider": "none",
                "pattern": claim_pattern or str(item.get("pattern") or "default"),
                "skill": None,
                "error": None,
            }
    else:
        claimed = storage.claim_item_for_processing(
            item_id,
            allow_any_status=True,
            pattern=claim_pattern,
            stale_after_sec=stale_after_sec,
        )
        if claimed is None:
            raise RuntimeError(f"Item {item_id} is already processing")

    item = claimed
    claim_token = str(item.get("claim_token") or "")
    resolved_pattern_name = claim_pattern or str(item.get("pattern") or "default")
    if heartbeat_interval_sec is not None:
        hb_interval = max(0.0, float(heartbeat_interval_sec))
    elif stale_after_sec > 0:
        hb_interval = min(60.0, max(0.05, float(stale_after_sec) / 3.0))
    else:
        hb_interval = 0.0

    try:
        with _LeaseHeartbeat(storage, item_id, claim_token, interval_sec=hb_interval):
            if pattern_spec is None:
                pattern_spec = load_pattern(resolved_pattern_name, patterns_dir=storage.config.patterns_dir)
                resolved_pattern_name = pattern_spec.name

            item = hydrate_queued_item(storage, item, claim_token=claim_token)

            # Optional local Whisper fallback when audio_url is present without a transcript yet
            if item.get("audio_url") and not item.get("transcript_path") and detect_local_asr_backend():
                if claim_token and not storage.verify_claim_token(item_id, claim_token):
                    raise StaleClaimError(
                        f"Stale claim token for item {item_id}; refusing local audio transcription"
                    )
                try:
                    transcribe_media_to_archive(
                        storage,
                        item_id,
                        title=item.get("title", ""),
                        audio_url=item["audio_url"],
                        expected_claim_token=claim_token,
                    )
                    item = storage.get_item(item_id, include_transcript=True) or item
                except StaleClaimError:
                    raise
                except Exception:
                    pass

            if claim_token and not storage.verify_claim_token(item_id, claim_token):
                raise StaleClaimError(
                    f"Stale claim token for item {item_id}; aborting before AI generation"
                )

            llm = provider or resolve_provider(provider_name)
            route = classify_route(item)
            source_text = _extract_source_text(storage, item)
            folder_slug = suggest_folder_slug(item.get("title", ""), source_text, item.get("platform", "web"))

            summary, structured_md, fact_check_md, deconstruct_md, deconstruct_status = _run_pattern_pipeline(
                item,
                llm=llm,
                route=route,
                source_text=source_text,
                pattern_spec=pattern_spec,
            )

            if pattern_spec.auto_distill_override is True:
                will_distill = True
            elif pattern_spec.auto_distill_override is False:
                will_distill = False
            else:
                will_distill = auto_distill and _is_auto_distill_eligible(item, route, source_text)

            skill = None
            distill_error: str | None = None
            if will_distill:
                # Keep status='processing' until distillation completes so concurrent workers cannot claim/re-export
                updated = storage.save_ai_results(
                    item_id,
                    content_route=route,
                    summary=summary,
                    structured_md=structured_md,
                    fact_check_md=fact_check_md,
                    deconstruct_md=deconstruct_md,
                    deconstruct_status=deconstruct_status,
                    suggested_folder_slug=folder_slug,
                    status="processing",
                    pattern=pattern_spec.name,
                    expected_claim_token=claim_token,
                )
                try:
                    skill = distill_skill(
                        storage,
                        item_id,
                        provider=llm,
                        expected_claim_token=claim_token,
                    )
                except StaleClaimError:
                    raise
                except Exception as distill_exc:
                    distill_error = str(distill_exc)
                    storage.mark_item_status(
                        item_id,
                        status="partial",
                        error_message=f"Skill distillation failed: {distill_exc}",
                        pattern=pattern_spec.name,
                        expected_claim_token=claim_token,
                    )
                else:
                    storage.mark_item_status(
                        item_id,
                        status="ready",
                        error_message="",
                        pattern=pattern_spec.name,
                        expected_claim_token=claim_token,
                    )
            else:
                updated = storage.save_ai_results(
                    item_id,
                    content_route=route,
                    summary=summary,
                    structured_md=structured_md,
                    fact_check_md=fact_check_md,
                    deconstruct_md=deconstruct_md,
                    deconstruct_status=deconstruct_status,
                    suggested_folder_slug=folder_slug,
                    status="ready",
                    pattern=pattern_spec.name,
                    expected_claim_token=claim_token,
                )
    except StaleClaimError:
        raise
    except Exception as exc:
        try:
            storage.mark_item_status(
                item_id,
                status="failed",
                error_message=str(exc),
                pattern=resolved_pattern_name,
                expected_claim_token=claim_token,
            )
        except Exception:
            pass
        raise

    return {
        "item": storage.get_item(item_id) or updated,
        "route": route,
        "provider": llm.name,
        "pattern": pattern_spec.name,
        "skill": skill,
        "error": distill_error,
    }


def process_queue(
    storage: Storage,
    *,
    provider_name: str | None = None,
    limit: int = 20,
    retry_failed: bool = False,
    pattern: str | None = None,
    auto_distill: bool = True,
    stale_after_sec: float = DEFAULT_PROCESSING_LEASE_SEC,
    heartbeat_interval_sec: float | None = None,
) -> list[dict[str, Any]]:
    """Process queued items (and optionally failed/partial items) serially without aborting on per-item errors."""
    limit = validate_limit(limit, default=20, minimum=1, maximum=200)
    if pattern is not None and pattern.strip():
        load_pattern(pattern, patterns_dir=storage.config.patterns_dir)
    storage.reclaim_stale_processing(stale_after_sec=stale_after_sec)
    llm = resolve_provider(provider_name)
    candidates = storage.list_queue_items(include_failed=retry_failed, limit=limit)
    results: list[dict[str, Any]] = []
    for item in candidates:
        try:
            res = process_item(
                storage,
                item["id"],
                provider=llm,
                auto_distill=auto_distill,
                pattern=pattern,
                from_queue=True,
                retry_failed=retry_failed,
                stale_after_sec=stale_after_sec,
                heartbeat_interval_sec=heartbeat_interval_sec,
            )
            if not res.get("skipped"):
                results.append(res)
        except Exception as exc:
            results.append(
                {
                    "item": storage.get_item(item["id"]) or {**item, "status": "failed"},
                    "route": classify_route(item),
                    "provider": llm.name,
                    "pattern": pattern or item.get("pattern") or "default",
                    "skill": None,
                    "error": str(exc),
                }
            )
    return results


def process_pending(
    storage: Storage,
    *,
    provider_name: str | None = None,
    limit: int = 20,
    auto_distill: bool = True,
    retry_failed: bool = False,
    pattern: str | None = None,
    stale_after_sec: float = DEFAULT_PROCESSING_LEASE_SEC,
    heartbeat_interval_sec: float | None = None,
) -> list[dict[str, Any]]:
    """Backward-compatible alias for process_queue()."""
    return process_queue(
        storage,
        provider_name=provider_name,
        limit=limit,
        retry_failed=retry_failed,
        pattern=pattern,
        auto_distill=auto_distill,
        stale_after_sec=stale_after_sec,
        heartbeat_interval_sec=heartbeat_interval_sec,
    )


def summarize_batch_results(results: list[dict[str, Any]]) -> dict[str, int]:
    """Summarize batch processing results into succeeded, partial, and failed counts."""
    succeeded = 0
    partial = 0
    failed = 0
    for r in results:
        status = str((r.get("item") or {}).get("status") or "")
        if status in ("ready", "processed") and not r.get("error"):
            succeeded += 1
        elif status == "partial":
            partial += 1
        else:
            failed += 1
    return {
        "total": len(results),
        "succeeded": succeeded,
        "partial": partial,
        "failed": failed,
    }
