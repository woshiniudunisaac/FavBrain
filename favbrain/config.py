"""Configuration, default folders, and local directory resolution for favbrain.

Domain: Core configuration
IO: Reads environment variables and optional .env files; creates local data directories.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULT_FOLDERS: tuple[tuple[str, str, str], ...] = (
    ("ai-workflows", "AI & Workflows", "🤖"),
    ("dev-open-source", "Dev & Open Source", "🛠️"),
    ("content-growth", "Content & Growth", "📈"),
    ("business-product", "Business & Product", "🧭"),
    ("research-learning", "Research & Learning", "📚"),
    ("inbox-misc", "Inbox & Misc", "📥"),
)

MAX_TRANSCRIPT_BYTES = 4 * 1024 * 1024  # 4 MiB decompression bomb guard
MAX_MEDIA_DOWNLOAD_BYTES = 200 * 1024 * 1024  # 200 MiB media cap
MAX_MEDIA_DURATION_SEC = 3 * 3600  # 3 hours cap
AUDIO_CHUNK_SECONDS = 300  # 5-minute anti-OOM chunking


def _parse_strict_int(value: Any, *, field_name: str, constraint_desc: str) -> int:
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be {constraint_desc}")
    if isinstance(value, float):
        if not value.is_integer():
            raise ValueError(f"{field_name} must be {constraint_desc}")
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            return int(value.strip())
        except ValueError as exc:
            raise ValueError(f"{field_name} must be {constraint_desc}") from exc
    raise ValueError(f"{field_name} must be {constraint_desc}")


def validate_limit(
    value: Any,
    *,
    default: int = 20,
    minimum: int = 1,
    maximum: int = 200,
    field_name: str = "limit",
) -> int:
    """Validate integer limit in [minimum, maximum]; None/blank returns default, invalid raises ValueError."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return default
    parsed = _parse_strict_int(
        value,
        field_name=field_name,
        constraint_desc=f"an integer between {minimum} and {maximum}",
    )
    if parsed < minimum or parsed > maximum:
        raise ValueError(f"{field_name} must be between {minimum} and {maximum} (got {parsed})")
    return parsed


def validate_offset(value: Any, *, default: int = 0, field_name: str = "offset") -> int:
    """Validate non-negative integer pagination offset; invalid raises ValueError."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return default
    parsed = _parse_strict_int(
        value,
        field_name=field_name,
        constraint_desc="a non-negative integer",
    )
    if parsed < 0:
        raise ValueError(f"{field_name} must be >= 0 (got {parsed})")
    return parsed


def load_dotenv(env_path: Path | None = None) -> None:
    """Minimal stdlib .env loader (never overwrites already-set env vars)."""
    candidates = [env_path] if env_path else [Path.cwd() / ".env"]
    for path in candidates:
        if not path or not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8-sig")
        except OSError:
            continue
        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
                value = value[1:-1]
            if key and key not in os.environ:
                os.environ[key] = value


def configure_utf8_stdio() -> None:
    """Best-effort UTF-8 stdio reconfiguration for Windows GBK/cp936 consoles and MCP pipes."""
    for stream_name, kwargs in (
        ("stdout", {"encoding": "utf-8", "errors": "replace"}),
        ("stderr", {"encoding": "utf-8", "errors": "replace"}),
        ("stdin", {"encoding": "utf-8", "errors": "replace"}),
    ):
        stream = getattr(sys, stream_name, None)
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(**kwargs)
            except (AttributeError, ValueError, OSError):
                pass


@dataclass(frozen=True)
class AppConfig:
    """Resolved local paths for a favbrain workspace."""

    data_dir: Path

    @property
    def db_path(self) -> Path:
        return self.data_dir / "favbrain.sqlite3"

    @property
    def transcripts_dir(self) -> Path:
        return self.data_dir / "archive" / "transcripts"

    @property
    def skills_dir(self) -> Path:
        return self.data_dir / "skills"

    @property
    def patterns_dir(self) -> Path:
        return self.data_dir / "patterns"

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.transcripts_dir.mkdir(parents=True, exist_ok=True)
        self.skills_dir.mkdir(parents=True, exist_ok=True)
        self.patterns_dir.mkdir(parents=True, exist_ok=True)

    @classmethod
    def from_env(cls, data_dir: str | Path | None = None) -> "AppConfig":
        load_dotenv()
        if data_dir is not None:
            resolved = Path(data_dir).expanduser().resolve()
        else:
            env_home = (
                os.environ.get("FAVBRAIN_DATA_DIR", "").strip()
                or os.environ.get("FAVBRAIN_HOME", "").strip()
            )
            if env_home:
                resolved = Path(env_home).expanduser().resolve()
            else:
                resolved = (Path.home() / ".favbrain").resolve()
        return cls(data_dir=resolved)
