"""Demo dataset seeder for `favbrain init --demo` (100% synthetic, zero private data).

Domain: Onboarding / Demo
IO: Seeds sample stashes and a distilled SKILL.md into the user's local Storage.
"""

from __future__ import annotations

from typing import Any

from favbrain.ai_engine import distill_skill, process_item
from favbrain.providers import MockHeuristicProvider
from favbrain.storage import Storage

DEMO_ITEMS: list[dict[str, Any]] = [
    {
        "url": "https://example.org/guides/context-hygiene-for-ai-agents",
        "platform": "web",
        "title": "Context Hygiene Playbook: Keeping Long-Running AI Agents Reliable",
        "author": "Maya Lin",
        "summary": "A practical 5-step workflow for preventing context rot in multi-turn coding and research agents using local SQLite checkpoints and atomic SKILL.md modules.",
        "raw_text": (
            "Most AI agent failures after 20 turns are not model intelligence failures—they are context hygiene failures. "
            "In benchmarks across 120 real debugging sessions, splitting tasks into atomic, file-backed checkpoints cut hallucinated edits by 64%. "
            "Step 1: Define explicit scope boundaries and a 'do-not-touch' list before the agent writes a single line of code. "
            "Step 2: Store durable state in local SQLite or Markdown files instead of relying on chat scrollback. "
            "Step 3: Distill repeated procedures into compact SKILL.md files with clear trigger conditions and verification checklists. "
            "Step 4: Run objective verification commands before claiming completion; never trust self-reported success. "
            "I think teams that treat context as an engineered artifact will outperform larger models with messy prompts."
        ),
        "duration_sec": 0,
    },
    {
        "url": "https://example.org/podcast/local-first-knowledge-systems-ep42",
        "platform": "podcast_rss",
        "title": "Episode 42: Local-First Knowledge Systems & Zero-Token Standby",
        "author": "Systems Craft Podcast",
        "summary": "A 55-minute deep dive into SQLite FTS5, compressed transcript archives, and why personal knowledge bases should stay fast offline.",
        "raw_text": (
            "- `[00:00]` Welcome back to Systems Craft. Today we unpack why cloud bookmark managers fail power users once they cross 700 saved links.\n"
            "- `[12:30]` SQLite in WAL mode with FTS5 handles 100,000 full-text documents in under 15ms on a laptop with zero background RAM overhead.\n"
            "- `[28:15]` For long podcasts over 30 minutes, never compress a 1-hour interview into 5 generic bullets; preserve timestamped highlights and verbatim segments.\n"
            "- `[44:00]` Expose your local knowledge base to coding agents via a read-only Model Context Protocol server over stdio so your tools stay composable."
        ),
        "duration_sec": 3300,
    },
    {
        "url": "https://github.com/example-org/sqlite-fts5-toolkit",
        "platform": "github",
        "title": "example-org/sqlite-fts5-toolkit",
        "author": "example-org",
        "summary": "Lightweight Python utilities for WAL-mode SQLite databases, FTS5 unicode61 indexing, and atomic gzip archive storage.",
        "raw_text": (
            "# example-org/sqlite-fts5-toolkit\n\n"
            "A zero-dependency Python 3.11+ toolkit for building fast local-first CLI and web apps on SQLite FTS5.\n\n"
            "Features:\n"
            "- Automatic external-content FTS5 sync triggers for INSERT, UPDATE, and DELETE.\n"
            "- Safe parameterized query builder preventing FTS5 syntax errors on user input.\n"
            "- Atomic gzip archival with decompression bomb protection capped at 4 MiB."
        ),
        "duration_sec": 0,
    },
]


def seed_demo_data(storage: Storage) -> dict[str, Any]:
    """Seed 3 realistic demo stashes, run the offline AI pipeline, and ensure at least 1 SKILL.md."""
    provider = MockHeuristicProvider()
    created_ids: list[int] = []
    for spec in DEMO_ITEMS:
        item, _ = storage.upsert_item(
            url=spec["url"],
            canonical_url=spec["url"],
            platform=spec["platform"],
            title=spec["title"],
            author=spec["author"],
            summary=spec["summary"],
            raw_text=spec["raw_text"],
            duration_sec=spec["duration_sec"],
            source_meta={"demo": True},
        )
        created_ids.append(item["id"])
        # Only auto-distill the first item by default so demo shows both distilled and distillable items
        process_item(
            storage,
            item["id"],
            provider=provider,
            auto_distill=(item["id"] == created_ids[0]),
        )

    # Guarantee the first demo item has an exported SKILL.md
    skill = storage.get_skill_by_item(created_ids[0])
    if not skill:
        skill = distill_skill(storage, created_ids[0], provider=provider)

    return {
        "seeded_items": len(created_ids),
        "item_ids": created_ids,
        "demo_skill_slug": skill["slug"],
        "demo_skill_path": skill["export_path"],
    }
