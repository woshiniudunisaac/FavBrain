"""Fabric-inspired modular Pattern registry (built-in + pluggable ~/.favbrain/patterns/<name>.md).

Domain: Modular Pattern Registry
IO: Reads optional user-defined Markdown pattern files from local patterns directory with path-traversal guards.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PATTERN_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
MAX_PATTERN_BYTES = 128 * 1024  # 128 KiB per custom pattern file
DEFAULT_PATTERN_NAME = "default"


def validate_pattern_name(name: str) -> str:
    """Validate and normalize a pattern identifier, blocking path traversal."""
    clean = (name or "").strip().lower()
    if not clean or not PATTERN_NAME_RE.match(clean):
        raise ValueError(
            f"Invalid pattern name {name!r}: must match ^[a-z0-9][a-z0-9_-]{{0,63}}$"
        )
    return clean


def normalize_pattern_name(name: str | None) -> str:
    """Normalize an optional pattern name, defaulting to 'default' when blank/None."""
    if name is None or not str(name).strip():
        return DEFAULT_PATTERN_NAME
    return validate_pattern_name(str(name))


@dataclass(frozen=True)
class PatternSpec:
    """Definition of an analysis Pattern (built-in or user-defined Markdown)."""

    name: str
    title: str
    description: str
    system_prompt: str
    source: str = "builtin"
    auto_distill_override: bool | None = None

    def to_dict(self, *, include_prompt: bool = False) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "name": self.name,
            "title": self.title,
            "description": self.description,
            "source": self.source,
        }
        if include_prompt:
            payload["system_prompt"] = self.system_prompt
        return payload


BUILTIN_PATTERNS: dict[str, PatternSpec] = {
    "default": PatternSpec(
        name="default",
        title="Default (5-Step Full Pipeline)",
        description=(
            "Full 5-step pipeline: smart routing, structured notes, fact/ad audit, "
            "breakdown, and conditional SKILL.md distillation."
        ),
        system_prompt=(
            "Execute FavBrain's full 5-step pipeline: smart-routed structured notes, "
            "3-layer fact/opinion/hidden-ad audit, structural hook breakdown, and "
            "conditional SKILL.md distillation."
        ),
        source="builtin",
    ),
    "extract_wisdom": PatternSpec(
        name="extract_wisdom",
        title="Extract Wisdom",
        description=(
            "Deep distillation into Core Insights, Counter-Intuitive Ideas, "
            "Verbatim Quotes, and Actionable Items."
        ),
        system_prompt=(
            "You are an expert knowledge distiller following the extract_wisdom pattern. "
            "Extract maximum signal without fluff. Output Markdown with these exact H2 sections:\n"
            "## Core Insights\n"
            "## Counter-Intuitive Ideas\n"
            "## Verbatim Quotes\n"
            "## Actionable Items"
        ),
        source="builtin",
    ),
    "viral_teardown": PatternSpec(
        name="viral_teardown",
        title="Viral Teardown",
        description=(
            "Content mechanics breakdown: Opening Hook, Pacing & Structure Rhythm, "
            "Emotional Triggers, and Reusable Template."
        ),
        system_prompt=(
            "You are a viral content strategist dissecting why this piece holds attention. "
            "Output Markdown with these exact H2 sections:\n"
            "## Opening Hook Mechanics\n"
            "## Pacing & Structure Rhythm\n"
            "## Emotional Triggers\n"
            "## Reusable Template"
        ),
        source="builtin",
    ),
    "fact_check": PatternSpec(
        name="fact_check",
        title="Fact-Check Audit",
        description=(
            "Critical verification audit: Facts vs. Opinions, Reasoning Gaps, "
            "Items Requiring Verification, and Hidden-Ad Signals."
        ),
        system_prompt=(
            "You are a rigorous fact-checker and conflict-of-interest auditor. "
            "Never fabricate citations or numbers; mark unverifiable claims clearly. "
            "Output Markdown with these exact H2 sections:\n"
            "## Trust Verdict\n"
            "## Verifiable Facts vs. Opinions\n"
            "## Reasoning Gaps & Biases\n"
            "## Items Requiring Verification\n"
            "## Promo / Hidden-Ad Signals"
        ),
        source="builtin",
    ),
    "skill_distill": PatternSpec(
        name="skill_distill",
        title="Skill Distill",
        description=(
            "Directly distill source material into an executable Agent SKILL.md draft "
            "and workflow blueprint."
        ),
        system_prompt=(
            "You are an Agent Skill architect. Distill the source into an executable "
            "workflow blueprint ready for SKILL.md export. "
            "Output Markdown with these exact H2 sections:\n"
            "## Skill Blueprint\n"
            "## Trigger Scenarios\n"
            "## Core Steps\n"
            "## Guardrails"
        ),
        source="builtin",
        auto_distill_override=True,
    ),
}


def _safe_pattern_file(name: str, patterns_dir: Path) -> Path:
    """Resolve <patterns_dir>/<name>.md safely, blocking traversal and escaping symlinks."""
    clean_name = validate_pattern_name(name)
    root = patterns_dir.resolve()
    raw_candidate = root / f"{clean_name}.md"
    resolved = raw_candidate.resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"Pattern path escapes patterns directory: {name}") from exc
    return resolved


def _parse_frontmatter_and_body(raw_text: str) -> tuple[dict[str, str], str]:
    text = raw_text.replace("\r\n", "\n")
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, flags=re.DOTALL)
    if not m:
        return {}, text.strip()
    meta: dict[str, str] = {}
    for raw_line in m.group(1).splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        k, v = line.split(":", 1)
        meta[k.strip().lower()] = v.strip().strip("\"'")
    return meta, m.group(2).strip()


def _parse_custom_pattern_file(name: str, path: Path) -> PatternSpec:
    size = path.stat().st_size
    if size > MAX_PATTERN_BYTES:
        raise ValueError(f"Custom pattern {name!r} exceeds {MAX_PATTERN_BYTES} byte limit")
    raw_text = path.read_text(encoding="utf-8-sig")
    meta, body = _parse_frontmatter_and_body(raw_text)
    if not body:
        raise ValueError(f"Custom pattern {name!r} has an empty prompt body")

    title = meta.get("title") or ""
    if not title:
        for line in body.splitlines():
            s = line.strip()
            if s.startswith("#"):
                title = s.lstrip("#").strip()
                break
    if not title:
        title = name.replace("_", " ").replace("-", " ").title()

    description = meta.get("description") or ""
    if not description:
        for line in body.splitlines():
            s = line.strip()
            if s and not s.startswith("#") and not s.startswith("---"):
                description = s.lstrip("-* ").strip()[:160]
                break
    if not description:
        description = "Custom user pattern."

    auto_override: bool | None = None
    if "auto_distill" in meta:
        val = meta["auto_distill"].strip().lower()
        if val in ("true", "1", "yes"):
            auto_override = True
        elif val in ("false", "0", "no"):
            auto_override = False

    return PatternSpec(
        name=name,
        title=title,
        description=description,
        system_prompt=body,
        source="custom",
        auto_distill_override=auto_override,
    )


def load_pattern(name: str | None, *, patterns_dir: Path | None = None) -> PatternSpec:
    """Load a PatternSpec by name, preferring custom <patterns_dir>/<name>.md over built-ins."""
    clean_name = normalize_pattern_name(name)
    if patterns_dir is not None and patterns_dir.is_dir():
        candidate = _safe_pattern_file(clean_name, patterns_dir)
        if candidate.is_file():
            return _parse_custom_pattern_file(clean_name, candidate)

    if clean_name in BUILTIN_PATTERNS:
        return BUILTIN_PATTERNS[clean_name]

    raise ValueError(
        f"Unknown pattern: {clean_name!r}. Run `favbrain patterns` to list available patterns."
    )


def list_patterns(patterns_dir: Path | None = None) -> list[PatternSpec]:
    """List all built-in patterns plus valid custom Markdown patterns from patterns_dir."""
    ordered: dict[str, PatternSpec] = dict(BUILTIN_PATTERNS)
    if patterns_dir is not None and patterns_dir.is_dir():
        root = patterns_dir.resolve()
        for entry in sorted(patterns_dir.iterdir(), key=lambda p: p.name.lower()):
            if entry.suffix.lower() != ".md":
                continue
            stem = entry.stem.strip().lower()
            if not PATTERN_NAME_RE.match(stem):
                continue
            try:
                resolved = entry.resolve()
                resolved.relative_to(root)
            except ValueError:
                continue
            if not resolved.is_file():
                continue
            try:
                spec = _parse_custom_pattern_file(stem, resolved)
            except (OSError, UnicodeDecodeError, ValueError):
                continue
            ordered[stem] = spec
    return list(ordered.values())
