"""SQLite WAL + FTS5 storage layer, atomic .md.gz transcript archive, and SKILL.md exporter.

Domain: Persistence & Search
IO: Reads/writes local SQLite database, gzipped transcript files, and exported SKILL.md files.
"""

from __future__ import annotations

import contextlib
import gzip
import io
import json
import os
import re
import sqlite3
import tempfile
import threading
import time
import uuid
from collections.abc import Iterator, Sequence
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from favbrain.config import (
    AppConfig,
    DEFAULT_FOLDERS,
    MAX_TRANSCRIPT_BYTES,
    validate_limit,
    validate_offset,
)

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
README_SECTION_MARKER = "\n\n## README\n\n"
DEFAULT_PROCESSING_LEASE_SEC = 600.0
LEGACY_STATUS_MAP: dict[str, str] = {
    "pending": "queued",
    "processed": "ready",
    "error": "failed",
}
VALID_QUEUE_STATUSES: frozenset[str] = frozenset({"queued", "processing", "ready", "partial", "failed"})


class StaleClaimError(RuntimeError):
    """Raised when a worker attempts to mutate an item with an expired or superseded claim_token."""


_UTC_PRECISE_LOCK = threading.Lock()
_LAST_UTC_PRECISE_DT: datetime | None = None


def normalize_item_status(status: str | None) -> str:
    """Normalize legacy or current item status names into the Karakeep queue state machine."""
    clean = (status or "queued").strip().lower()
    if not clean:
        return "queued"
    return LEGACY_STATUS_MAP.get(clean, clean)


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def utc_now_precise() -> str:
    """Return a fixed-width, process-monotonic UTC timestamp with 6-digit microseconds."""
    global _LAST_UTC_PRECISE_DT
    with _UTC_PRECISE_LOCK:
        dt = datetime.now(timezone.utc)
        if _LAST_UTC_PRECISE_DT is not None and dt <= _LAST_UTC_PRECISE_DT:
            dt = _LAST_UTC_PRECISE_DT + timedelta(microseconds=1)
        _LAST_UTC_PRECISE_DT = dt
        return dt.strftime("%Y-%m-%dT%H:%M:%S.%f+00:00")


def _parse_iso_utc(raw: str) -> datetime | None:
    text = (raw or "").strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _is_processing_stale(
    processing_started_at: str,
    updated_at: str,
    *,
    now_dt: datetime,
    stale_after_sec: float,
) -> bool:
    started_dt = _parse_iso_utc(processing_started_at) or _parse_iso_utc(updated_at)
    if started_dt is None:
        return True
    return (now_dt - started_dt).total_seconds() >= float(stale_after_sec)


def slugify(text: str, fallback: str = "skill") -> str:
    """Convert arbitrary text into a safe lowercase kebab-case slug."""
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", (text or "").strip().lower()).strip("-")
    cleaned = re.sub(r"-{2,}", "-", cleaned)
    if not cleaned:
        cleaned = fallback
    cleaned = cleaned[:64].strip("-") or fallback
    if not cleaned[0].isalnum():
        cleaned = f"s-{cleaned}"[:64]
    return cleaned


def _fts_query(raw_query: str) -> str:
    """Turn a user query into a safe FTS5 MATCH expression without syntax crashes."""
    tokens = re.findall(r"[\w\u4e00-\u9fff]+", raw_query.strip())
    if not tokens:
        return ""
    return " ".join(f'"{t}"*' for t in tokens[:12])


SCHEMA_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS folders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        slug TEXT NOT NULL UNIQUE,
        name TEXT NOT NULL,
        icon TEXT NOT NULL DEFAULT '📁',
        is_default INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        url TEXT NOT NULL,
        canonical_url TEXT NOT NULL UNIQUE,
        platform TEXT NOT NULL DEFAULT 'web',
        title TEXT NOT NULL,
        author TEXT NOT NULL DEFAULT '',
        summary TEXT NOT NULL DEFAULT '',
        raw_text TEXT NOT NULL DEFAULT '',
        transcript_path TEXT NOT NULL DEFAULT '',
        cover_url TEXT NOT NULL DEFAULT '',
        audio_url TEXT NOT NULL DEFAULT '',
        duration_sec INTEGER NOT NULL DEFAULT 0,
        folder_id INTEGER REFERENCES folders(id) ON DELETE SET NULL,
        folder_locked INTEGER NOT NULL DEFAULT 0,
        is_read INTEGER NOT NULL DEFAULT 0,
        status TEXT NOT NULL DEFAULT 'queued',
        pattern TEXT NOT NULL DEFAULT 'default',
        last_error TEXT NOT NULL DEFAULT '',
        processing_started_at TEXT NOT NULL DEFAULT '',
        claim_token TEXT NOT NULL DEFAULT '',
        content_route TEXT NOT NULL DEFAULT 'standard',
        structured_md TEXT NOT NULL DEFAULT '',
        fact_check_md TEXT NOT NULL DEFAULT '',
        deconstruct_md TEXT NOT NULL DEFAULT '',
        deconstruct_status TEXT NOT NULL DEFAULT 'pending',
        source_meta_json TEXT NOT NULL DEFAULT '{}',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_items_platform ON items(platform)",
    "CREATE INDEX IF NOT EXISTS idx_items_folder ON items(folder_id)",
    "CREATE INDEX IF NOT EXISTS idx_items_status ON items(status)",
    "CREATE INDEX IF NOT EXISTS idx_items_updated ON items(updated_at DESC)",
    """
    CREATE VIRTUAL TABLE IF NOT EXISTS items_fts USING fts5(
        title,
        author,
        summary,
        raw_text,
        structured_md,
        fact_check_md,
        deconstruct_md,
        content='items',
        content_rowid='id',
        tokenize='unicode61'
    )
    """,
    """
    CREATE TRIGGER IF NOT EXISTS items_ai AFTER INSERT ON items BEGIN
        INSERT INTO items_fts(rowid, title, author, summary, raw_text, structured_md, fact_check_md, deconstruct_md)
        VALUES (new.id, new.title, new.author, new.summary, new.raw_text, new.structured_md, new.fact_check_md, new.deconstruct_md);
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS items_ad AFTER DELETE ON items BEGIN
        INSERT INTO items_fts(items_fts, rowid, title, author, summary, raw_text, structured_md, fact_check_md, deconstruct_md)
        VALUES ('delete', old.id, old.title, old.author, old.summary, old.raw_text, old.structured_md, old.fact_check_md, old.deconstruct_md);
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS items_au AFTER UPDATE ON items BEGIN
        INSERT INTO items_fts(items_fts, rowid, title, author, summary, raw_text, structured_md, fact_check_md, deconstruct_md)
        VALUES ('delete', old.id, old.title, old.author, old.summary, old.raw_text, old.structured_md, old.fact_check_md, old.deconstruct_md);
        INSERT INTO items_fts(rowid, title, author, summary, raw_text, structured_md, fact_check_md, deconstruct_md)
        VALUES (new.id, new.title, new.author, new.summary, new.raw_text, new.structured_md, new.fact_check_md, new.deconstruct_md);
    END
    """,
    """
    CREATE TABLE IF NOT EXISTS skills (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        item_id INTEGER REFERENCES items(id) ON DELETE SET NULL,
        slug TEXT NOT NULL UNIQUE,
        name TEXT NOT NULL,
        description TEXT NOT NULL DEFAULT '',
        markdown TEXT NOT NULL,
        export_path TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_skills_item ON skills(item_id)",
    """
    CREATE TABLE IF NOT EXISTS sync_runs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'running',
        added_count INTEGER NOT NULL DEFAULT 0,
        updated_count INTEGER NOT NULL DEFAULT 0,
        error_message TEXT NOT NULL DEFAULT '',
        started_at TEXT NOT NULL,
        finished_at TEXT NOT NULL DEFAULT ''
    )
    """,
)

SCHEMA_SQL = ";\n".join(stmt.strip() for stmt in SCHEMA_STATEMENTS) + ";\n"


class Storage:
    """Local SQLite WAL + FTS5 + compressed transcript & SKILL.md store."""

    def __init__(self, config: AppConfig, *, read_only: bool = False) -> None:
        self.config = config
        self.read_only = read_only
        if not self.read_only:
            self.config.ensure_dirs()
            self._init_db()

    @contextlib.contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        if self.read_only:
            db_uri = f"{self.config.db_path.resolve().as_uri()}?mode=ro"
            conn = sqlite3.connect(db_uri, uri=True, timeout=30.0)
            conn.row_factory = sqlite3.Row
            try:
                conn.execute("PRAGMA query_only=ON;")
                conn.execute("PRAGMA busy_timeout=15000;")
                yield conn
            finally:
                conn.close()
            return

        conn = sqlite3.connect(str(self.config.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA busy_timeout=15000;")
            for attempt in range(10):
                try:
                    conn.execute("PRAGMA journal_mode=WAL;")
                    break
                except sqlite3.OperationalError as exc:
                    msg = str(exc).lower()
                    if ("locked" in msg or "busy" in msg) and attempt < 9:
                        time.sleep(0.02 * (attempt + 1))
                        continue
                    raise
            conn.execute("PRAGMA foreign_keys=ON;")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_db(self) -> None:
        now = utc_now()
        for attempt in range(15):
            conn = sqlite3.connect(str(self.config.db_path), timeout=30.0, isolation_level=None)
            conn.row_factory = sqlite3.Row
            try:
                conn.execute("PRAGMA busy_timeout=15000;")
                conn.execute("PRAGMA foreign_keys=ON;")
                conn.execute("PRAGMA journal_mode=WAL;")
                conn.execute("BEGIN IMMEDIATE")
                for stmt in SCHEMA_STATEMENTS:
                    conn.execute(stmt)
                self._migrate_db(conn)
                for slug, name, icon in DEFAULT_FOLDERS:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO folders (slug, name, icon, is_default, created_at)
                        VALUES (?, ?, ?, 1, ?)
                        """,
                        (slug, name, icon, now),
                    )
                conn.execute("COMMIT")
                return
            except sqlite3.OperationalError as exc:
                if conn.in_transaction:
                    try:
                        conn.execute("ROLLBACK")
                    except sqlite3.Error:
                        pass
                msg = str(exc).lower()
                if ("locked" in msg or "busy" in msg) and attempt < 14:
                    time.sleep(0.02 * (attempt + 1))
                    continue
                raise
            except Exception:
                if conn.in_transaction:
                    try:
                        conn.execute("ROLLBACK")
                    except sqlite3.Error:
                        pass
                raise
            finally:
                conn.close()

    def _migrate_db(self, conn: sqlite3.Connection) -> None:
        """Idempotently upgrade legacy v0.1.x databases inside an active BEGIN IMMEDIATE transaction."""
        cols = {str(r["name"]) for r in conn.execute("PRAGMA table_info(items)").fetchall()}
        if "pattern" not in cols:
            conn.execute("ALTER TABLE items ADD COLUMN pattern TEXT NOT NULL DEFAULT 'default'")
        if "last_error" not in cols:
            conn.execute("ALTER TABLE items ADD COLUMN last_error TEXT NOT NULL DEFAULT ''")
            rows = conn.execute(
                "SELECT id, source_meta_json FROM items WHERE source_meta_json LIKE '%last_error%'"
            ).fetchall()
            for r in rows:
                try:
                    meta = json.loads(r["source_meta_json"] or "{}")
                except json.JSONDecodeError:
                    meta = {}
                if isinstance(meta, dict) and meta.get("last_error"):
                    conn.execute(
                        "UPDATE items SET last_error = ? WHERE id = ?",
                        (str(meta["last_error"]), r["id"]),
                    )
        if "processing_started_at" not in cols:
            conn.execute("ALTER TABLE items ADD COLUMN processing_started_at TEXT NOT NULL DEFAULT ''")
            conn.execute(
                "UPDATE items SET processing_started_at = updated_at WHERE status = 'processing' AND processing_started_at = ''"
            )
        if "claim_token" not in cols:
            conn.execute("ALTER TABLE items ADD COLUMN claim_token TEXT NOT NULL DEFAULT ''")

        conn.execute("CREATE INDEX IF NOT EXISTS idx_items_pattern ON items(pattern)")
        conn.execute("UPDATE items SET status = 'queued' WHERE status = 'pending'")
        conn.execute("UPDATE items SET status = 'ready' WHERE status = 'processed'")
        conn.execute("UPDATE items SET status = 'failed' WHERE status = 'error'")
        conn.execute("UPDATE items SET pattern = 'default' WHERE pattern IS NULL OR pattern = ''")

    @staticmethod
    def _items_columns(conn: sqlite3.Connection) -> set[str]:
        return {str(r["name"]) for r in conn.execute("PRAGMA table_info(items)").fetchall()}

    # --- Folders ---

    def list_folders(self) -> list[dict[str, Any]]:
        query = """
        SELECT
            f.id, f.slug, f.name, f.icon, f.is_default, f.created_at,
            COUNT(DISTINCT i.id) AS item_count,
            SUM(CASE WHEN i.id IS NOT NULL AND i.is_read = 0 THEN 1 ELSE 0 END) AS unread_count,
            COUNT(DISTINCT s.id) AS skill_count
        FROM folders f
        LEFT JOIN items i ON i.folder_id = f.id
        LEFT JOIN skills s ON s.item_id = i.id
        GROUP BY f.id
        ORDER BY f.is_default DESC, f.id ASC
        """
        with self.connect() as conn:
            rows = conn.execute(query).fetchall()
        return [dict(r) for r in rows]

    def get_folder_by_slug(self, slug: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM folders WHERE slug = ?", (slug,)).fetchone()
        return dict(row) if row else None

    def get_folder_by_id(self, folder_id: int) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM folders WHERE id = ?", (folder_id,)).fetchone()
        return dict(row) if row else None

    def create_folder(self, name: str, icon: str = "📁", slug: str | None = None) -> dict[str, Any]:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Folder name cannot be empty")
        base_slug = slugify(slug or clean_name, fallback="folder")
        candidate = base_slug
        now = utc_now()
        with self.connect() as conn:
            idx = 2
            while conn.execute("SELECT 1 FROM folders WHERE slug = ?", (candidate,)).fetchone():
                candidate = f"{base_slug[:58]}-{idx}"
                idx += 1
            cur = conn.execute(
                "INSERT INTO folders (slug, name, icon, is_default, created_at) VALUES (?, ?, ?, 0, ?)",
                (candidate, clean_name, (icon or "📁")[:8], now),
            )
            folder_id = cur.lastrowid
            row = conn.execute("SELECT * FROM folders WHERE id = ?", (folder_id,)).fetchone()
        return dict(row)

    # --- Items ---

    def upsert_item(
        self,
        *,
        url: str,
        canonical_url: str | None = None,
        platform: str = "web",
        title: str = "",
        author: str = "",
        summary: str = "",
        raw_text: str = "",
        cover_url: str = "",
        audio_url: str = "",
        duration_sec: int = 0,
        folder_slug: str | None = None,
        source_meta: dict[str, Any] | None = None,
        replace_raw_text: bool = False,
        status: str = "queued",
        pattern: str | None = None,
        reset_status: bool = False,
        expected_claim_token: str | None = None,
    ) -> tuple[dict[str, Any], bool]:
        """Atomically insert or update an item by canonical_url. Returns (item_dict, created_bool)."""
        canon = (canonical_url or url).strip()
        clean_url = url.strip()
        clean_platform = platform.strip() or "web"
        clean_title = title.strip()
        clean_author = author.strip()
        clean_summary = summary.strip()
        clean_raw = raw_text.strip()
        clean_cover = cover_url.strip()
        clean_audio = audio_url.strip()
        clean_dur = max(0, int(duration_sec or 0))
        norm_status = normalize_item_status(status)
        has_pattern = 1 if (pattern is not None and pattern.strip()) else 0
        clean_pattern = pattern.strip().lower() if has_pattern else "default"
        has_meta = 1 if source_meta else 0
        meta_json = json.dumps(source_meta or {}, ensure_ascii=False)
        folder = self.get_folder_by_slug(folder_slug or "inbox-misc")
        default_folder_id = folder["id"] if folder else None

        # Retry briefly on transient SQLite lock contention under heavy concurrency
        for attempt in range(6):
            now = utc_now_precise()
            try:
                with self.connect() as conn:
                    conn.execute("BEGIN IMMEDIATE")
                    pre = conn.execute(
                        "SELECT id, status, claim_token, raw_text, source_meta_json FROM items WHERE canonical_url = ?",
                        (canon,),
                    ).fetchone()
                    existed = pre is not None

                    if expected_claim_token is not None:
                        if (
                            pre is None
                            or str(pre["status"] or "") != "processing"
                            or str(pre["claim_token"] or "") != expected_claim_token
                        ):
                            raise StaleClaimError(
                                f"Stale claim token for canonical URL {canon}; refusing to overwrite newer worker state"
                            )

                    # Never allow re-enqueueing to clobber an item currently in active 'processing'
                    if reset_status and pre is not None and str(pre["status"] or "") == "processing":
                        current_row = conn.execute(
                            "SELECT * FROM items WHERE id = ?",
                            (pre["id"],),
                        ).fetchone()
                        return dict(current_row), False

                    effective_raw = clean_raw
                    effective_replace = replace_raw_text
                    effective_meta = dict(source_meta) if source_meta else None

                    # Preserve existing README when a metadata-only re-import (has_readme=False) arrives
                    if pre is not None and effective_meta is not None and effective_meta.get("has_readme") is False:
                        try:
                            prev_meta = json.loads(pre["source_meta_json"] or "{}")
                            if not isinstance(prev_meta, dict):
                                prev_meta = {}
                        except json.JSONDecodeError:
                            prev_meta = {}
                        if prev_meta.get("has_readme") is True and pre["raw_text"]:
                            prev_raw = str(pre["raw_text"])
                            if README_SECTION_MARKER in prev_raw:
                                _, _, old_readme_body = prev_raw.partition(README_SECTION_MARKER)
                                effective_raw = f"{clean_raw}{README_SECTION_MARKER}{old_readme_body}".strip()
                            else:
                                effective_raw = prev_raw
                            effective_replace = True
                            effective_meta["has_readme"] = True

                    effective_meta_json = json.dumps(effective_meta or {}, ensure_ascii=False)
                    conflict_where = (
                        "WHERE items.status = 'processing' AND items.claim_token = ?"
                        if expected_claim_token is not None
                        else ""
                    )
                    sql_params: list[Any] = [
                        clean_url,
                        canon,
                        clean_platform,
                        clean_title or clean_url,
                        clean_author,
                        clean_summary,
                        effective_raw,
                        clean_cover,
                        clean_audio,
                        clean_dur,
                        default_folder_id,
                        norm_status,
                        clean_pattern,
                        effective_meta_json,
                        now,
                        now,
                        1 if effective_replace else 0,
                        has_pattern,
                        1 if reset_status else 0,
                        1 if reset_status else 0,
                        1 if reset_status else 0,
                        1 if reset_status else 0,
                        has_meta,
                    ]
                    if expected_claim_token is not None:
                        sql_params.append(expected_claim_token)
                    row = conn.execute(
                        f"""
                        INSERT INTO items (
                            url, canonical_url, platform, title, author, summary, raw_text,
                            cover_url, audio_url, duration_sec, folder_id, folder_locked,
                            is_read, status, pattern, last_error, source_meta_json, created_at, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, ?, ?, '', ?, ?, ?)
                        ON CONFLICT(canonical_url) DO UPDATE SET
                            title = CASE WHEN excluded.title != '' THEN excluded.title ELSE items.title END,
                            author = CASE WHEN excluded.author != '' THEN excluded.author ELSE items.author END,
                            summary = CASE WHEN excluded.summary != '' THEN excluded.summary ELSE items.summary END,
                            raw_text = CASE
                                WHEN ? = 1 THEN excluded.raw_text
                                WHEN LENGTH(excluded.raw_text) > LENGTH(items.raw_text) THEN excluded.raw_text
                                ELSE items.raw_text
                            END,
                            cover_url = CASE WHEN excluded.cover_url != '' THEN excluded.cover_url ELSE items.cover_url END,
                            audio_url = CASE WHEN excluded.audio_url != '' THEN excluded.audio_url ELSE items.audio_url END,
                            duration_sec = MAX(excluded.duration_sec, items.duration_sec),
                            pattern = CASE WHEN ? = 1 AND items.status != 'processing' THEN excluded.pattern ELSE items.pattern END,
                            status = CASE WHEN ? = 1 AND items.status != 'processing' THEN excluded.status ELSE items.status END,
                            last_error = CASE WHEN ? = 1 AND items.status != 'processing' THEN '' ELSE items.last_error END,
                            processing_started_at = CASE WHEN ? = 1 AND items.status != 'processing' THEN '' ELSE items.processing_started_at END,
                            claim_token = CASE WHEN ? = 1 AND items.status != 'processing' THEN '' ELSE items.claim_token END,
                            source_meta_json = CASE WHEN ? = 1 THEN excluded.source_meta_json ELSE items.source_meta_json END,
                            updated_at = excluded.updated_at
                        {conflict_where}
                        RETURNING *
                        """,
                        sql_params,
                    ).fetchone()
                    if row is None:
                        raise StaleClaimError(
                            f"Stale claim token for canonical URL {canon}; refusing to overwrite newer worker state"
                        )
                    return dict(row), (not existed)
            except sqlite3.OperationalError as exc:
                msg = str(exc).lower()
                if ("locked" in msg or "busy" in msg) and attempt < 5:
                    time.sleep(0.02 * (attempt + 1))
                    continue
                raise
        raise RuntimeError("Failed to upsert item after retries")

    def get_item(self, item_id: int, include_transcript: bool = False) -> dict[str, Any] | None:
        with self.connect() as conn:
            cols = (
                self._items_columns(conn)
                if self.read_only
                else {"pattern", "last_error", "processing_started_at", "claim_token"}
            )
            extra_cols = ""
            if "pattern" not in cols:
                extra_cols += ", 'default' AS pattern"
            if "last_error" not in cols:
                extra_cols += ", '' AS last_error"
            if "processing_started_at" not in cols:
                extra_cols += ", '' AS processing_started_at"
            if "claim_token" not in cols:
                extra_cols += ", '' AS claim_token"
            query = f"""
            SELECT
                i.*{extra_cols},
                f.slug AS folder_slug,
                f.name AS folder_name,
                f.icon AS folder_icon,
                s.slug AS skill_slug,
                s.name AS skill_name,
                s.export_path AS skill_export_path
            FROM items i
            LEFT JOIN folders f ON f.id = i.folder_id
            LEFT JOIN skills s ON s.item_id = i.id
            WHERE i.id = ?
            """
            row = conn.execute(query, (item_id,)).fetchone()
        if not row:
            return None
        data = dict(row)
        data["pattern"] = data.get("pattern") or "default"
        data["last_error"] = data.get("last_error") or ""
        data["processing_started_at"] = data.get("processing_started_at") or ""
        data["claim_token"] = data.get("claim_token") or ""
        data["has_skill"] = bool(data.get("skill_slug"))
        if include_transcript and data.get("transcript_path"):
            try:
                data["transcript_md"] = self.read_transcript(data["transcript_path"])
            except Exception:
                data["transcript_md"] = ""
        return data

    def _build_item_filters(
        self,
        *,
        platform: str | None = None,
        folder_id: int | None = None,
        folder_slug: str | None = None,
        unread_only: bool = False,
        has_skill: bool = False,
        status: str | None = None,
        query: str | None = None,
    ) -> tuple[list[str], str, list[Any]]:
        conditions: list[str] = []
        params: list[Any] = []
        joins = [
            "LEFT JOIN folders f ON f.id = i.folder_id",
            "LEFT JOIN skills s ON s.item_id = i.id",
        ]

        if query and query.strip():
            fts_expr = _fts_query(query)
            if fts_expr:
                joins.insert(0, "JOIN items_fts fts ON fts.rowid = i.id")
                conditions.append("items_fts MATCH ?")
                params.append(fts_expr)
            else:
                like = f"%{query.strip()}%"
                conditions.append("(i.title LIKE ? OR i.summary LIKE ? OR i.raw_text LIKE ?)")
                params.extend([like, like, like])

        if platform and platform != "all":
            if platform == "podcast":
                conditions.append("i.platform IN ('xiaoyuzhou', 'podcast_rss')")
            else:
                conditions.append("i.platform = ?")
                params.append(platform)
        if folder_id is not None:
            conditions.append("i.folder_id = ?")
            params.append(int(folder_id))
        if folder_slug:
            conditions.append("f.slug = ?")
            params.append(folder_slug)
        if unread_only:
            conditions.append("i.is_read = 0")
        if has_skill:
            conditions.append("s.id IS NOT NULL")
        if status:
            norm = normalize_item_status(status)
            if norm == "queued":
                conditions.append("i.status IN ('queued', 'pending')")
            elif norm == "ready":
                conditions.append("i.status IN ('ready', 'processed')")
            elif norm == "failed":
                conditions.append("i.status IN ('failed', 'error')")
            else:
                conditions.append("i.status = ?")
                params.append(norm)

        where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        return joins, where_sql, params

    def count_items(
        self,
        *,
        platform: str | None = None,
        folder_id: int | None = None,
        folder_slug: str | None = None,
        unread_only: bool = False,
        has_skill: bool = False,
        status: str | None = None,
        query: str | None = None,
    ) -> int:
        joins, where_sql, params = self._build_item_filters(
            platform=platform,
            folder_id=folder_id,
            folder_slug=folder_slug,
            unread_only=unread_only,
            has_skill=has_skill,
            status=status,
            query=query,
        )
        sql = f"SELECT COUNT(DISTINCT i.id) FROM items i {' '.join(joins)} {where_sql}"
        with self.connect() as conn:
            return int(conn.execute(sql, params).fetchone()[0])

    def list_items(
        self,
        *,
        platform: str | None = None,
        folder_id: int | None = None,
        folder_slug: str | None = None,
        unread_only: bool = False,
        has_skill: bool = False,
        status: str | None = None,
        query: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        limit = validate_limit(limit, default=50, minimum=1, maximum=200)
        offset = validate_offset(offset, default=0)
        joins, where_sql, params = self._build_item_filters(
            platform=platform,
            folder_id=folder_id,
            folder_slug=folder_slug,
            unread_only=unread_only,
            has_skill=has_skill,
            status=status,
            query=query,
        )
        with self.connect() as conn:
            cols = self._items_columns(conn) if self.read_only else {"pattern", "last_error", "processing_started_at"}
            pattern_expr = "i.pattern" if "pattern" in cols else "'default' AS pattern"
            error_expr = "i.last_error" if "last_error" in cols else "'' AS last_error"
            started_expr = "i.processing_started_at" if "processing_started_at" in cols else "'' AS processing_started_at"
            sql = f"""
            SELECT
                i.id, i.url, i.canonical_url, i.platform, i.title, i.author, i.summary,
                i.cover_url, i.audio_url, i.duration_sec, i.folder_id, i.folder_locked,
                i.is_read, i.status, {pattern_expr}, {error_expr}, {started_expr},
                i.content_route, i.deconstruct_status,
                i.created_at, i.updated_at,
                (i.structured_md != '') AS has_structured,
                (i.fact_check_md != '') AS has_fact_check,
                f.slug AS folder_slug, f.name AS folder_name, f.icon AS folder_icon,
                s.slug AS skill_slug, s.name AS skill_name
            FROM items i
            {' '.join(joins)}
            {where_sql}
            ORDER BY i.updated_at DESC, i.id DESC
            LIMIT ? OFFSET ?
            """
            params.extend([limit, offset])
            rows = conn.execute(sql, params).fetchall()
        results: list[dict[str, Any]] = []
        for r in rows:
            d = dict(r)
            d["pattern"] = d.get("pattern") or "default"
            d["last_error"] = d.get("last_error") or ""
            d["has_skill"] = bool(d.get("skill_slug"))
            d["has_structured"] = bool(d.get("has_structured"))
            d["has_fact_check"] = bool(d.get("has_fact_check"))
            results.append(d)
        return results

    def update_item_user_fields(
        self,
        item_id: int,
        *,
        is_read: bool | None = None,
        folder_id: int | None = None,
        lock_folder: bool = True,
    ) -> dict[str, Any] | None:
        sets: list[str] = []
        params: list[Any] = []
        if is_read is not None:
            sets.append("is_read = ?")
            params.append(1 if is_read else 0)
        if folder_id is not None:
            if not self.get_folder_by_id(folder_id):
                raise ValueError(f"Folder {folder_id} does not exist")
            sets.append("folder_id = ?")
            params.append(int(folder_id))
            if lock_folder:
                sets.append("folder_locked = 1")
        if not sets:
            return self.get_item(item_id)
        sets.append("updated_at = ?")
        params.append(utc_now())
        params.append(item_id)
        with self.connect() as conn:
            conn.execute(f"UPDATE items SET {', '.join(sets)} WHERE id = ?", params)
        return self.get_item(item_id)

    def save_ai_results(
        self,
        item_id: int,
        *,
        content_route: str,
        summary: str,
        structured_md: str,
        fact_check_md: str,
        deconstruct_md: str,
        deconstruct_status: str,
        suggested_folder_slug: str | None = None,
        status: str = "ready",
        pattern: str | None = None,
        error_message: str | None = None,
        expected_claim_token: str | None = None,
    ) -> dict[str, Any] | None:
        """Persist AI pipeline output while strictly respecting folder_locked=1 and claim_token fencing."""
        norm_status = normalize_item_status(status)
        err_text = str(error_message or "").strip()
        for attempt in range(6):
            now = utc_now_precise()
            try:
                with self.connect() as conn:
                    conn.execute("BEGIN IMMEDIATE")
                    current = conn.execute(
                        "SELECT folder_id, folder_locked, pattern, status, processing_started_at, claim_token, source_meta_json FROM items WHERE id = ?",
                        (item_id,),
                    ).fetchone()
                    if not current:
                        if expected_claim_token is not None:
                            raise StaleClaimError(
                                f"Stale claim token for missing item {item_id}; refusing to save results"
                            )
                        return None
                    if expected_claim_token is not None and (
                        str(current["status"] or "") != "processing"
                        or str(current["claim_token"] or "") != expected_claim_token
                    ):
                        raise StaleClaimError(
                            f"Stale claim token for item {item_id}; refusing to overwrite newer worker state"
                        )
                    new_folder_id = current["folder_id"]
                    if not current["folder_locked"] and suggested_folder_slug:
                        folder_row = conn.execute(
                            "SELECT id FROM folders WHERE slug = ?",
                            (suggested_folder_slug,),
                        ).fetchone()
                        if folder_row:
                            new_folder_id = folder_row["id"]

                    meta_json = current["source_meta_json"] or "{}"
                    try:
                        meta = json.loads(meta_json)
                        if not isinstance(meta, dict):
                            meta = {}
                    except json.JSONDecodeError:
                        meta = {}
                    if err_text:
                        meta["last_error"] = err_text
                    else:
                        meta.pop("last_error", None)

                    next_pattern = (
                        pattern.strip().lower()
                        if pattern and pattern.strip()
                        else (current["pattern"] or "default")
                    )
                    next_started = (
                        (str(current["processing_started_at"] or "") or now)
                        if norm_status == "processing"
                        else ""
                    )
                    next_claim_token = (
                        (expected_claim_token or str(current["claim_token"] or ""))
                        if norm_status == "processing"
                        else ""
                    )
                    where_sql = (
                        "WHERE id = ? AND status = 'processing' AND claim_token = ?"
                        if expected_claim_token is not None
                        else "WHERE id = ?"
                    )
                    params: list[Any] = [
                        content_route,
                        summary,
                        structured_md,
                        fact_check_md,
                        deconstruct_md,
                        deconstruct_status,
                        new_folder_id,
                        norm_status,
                        next_pattern,
                        err_text,
                        next_started,
                        next_claim_token,
                        json.dumps(meta, ensure_ascii=False),
                        now,
                        item_id,
                    ]
                    if expected_claim_token is not None:
                        params.append(expected_claim_token)

                    cur = conn.execute(
                        f"""
                        UPDATE items
                        SET content_route = ?,
                            summary = ?,
                            structured_md = ?,
                            fact_check_md = ?,
                            deconstruct_md = ?,
                            deconstruct_status = ?,
                            folder_id = ?,
                            status = ?,
                            pattern = ?,
                            last_error = ?,
                            processing_started_at = ?,
                            claim_token = ?,
                            source_meta_json = ?,
                            updated_at = ?
                        {where_sql}
                        """,
                        params,
                    )
                    if expected_claim_token is not None and int(cur.rowcount or 0) == 0:
                        raise StaleClaimError(
                            f"Stale claim token for item {item_id}; refusing to overwrite newer worker state"
                        )
                return self.get_item(item_id)
            except sqlite3.OperationalError as exc:
                msg = str(exc).lower()
                if ("locked" in msg or "busy" in msg) and attempt < 5:
                    time.sleep(0.02 * (attempt + 1))
                    continue
                raise
        raise RuntimeError("Failed to save AI results after retries")

    def mark_item_status(
        self,
        item_id: int,
        *,
        status: str,
        error_message: str = "",
        pattern: str | None = None,
        expected_claim_token: str | None = None,
    ) -> dict[str, Any] | None:
        """Update item processing status, last_error, optional pattern, and lease timestamp."""
        norm_status = normalize_item_status(status)
        err_text = str(error_message or "").strip()
        for attempt in range(6):
            now = utc_now_precise()
            try:
                with self.connect() as conn:
                    conn.execute("BEGIN IMMEDIATE")
                    current = conn.execute(
                        "SELECT status, pattern, processing_started_at, claim_token, source_meta_json FROM items WHERE id = ?",
                        (item_id,),
                    ).fetchone()
                    if not current:
                        if expected_claim_token is not None:
                            raise StaleClaimError(
                                f"Stale claim token for missing item {item_id}; refusing status update"
                            )
                        return None
                    if expected_claim_token is not None and (
                        str(current["status"] or "") != "processing"
                        or str(current["claim_token"] or "") != expected_claim_token
                    ):
                        raise StaleClaimError(
                            f"Stale claim token for item {item_id}; refusing to overwrite newer worker status"
                        )
                    try:
                        meta = json.loads(current["source_meta_json"] or "{}")
                        if not isinstance(meta, dict):
                            meta = {}
                    except json.JSONDecodeError:
                        meta = {}
                    if err_text:
                        meta["last_error"] = err_text
                    else:
                        meta.pop("last_error", None)
                    next_pattern = (
                        pattern.strip().lower()
                        if pattern and pattern.strip()
                        else (current["pattern"] or "default")
                    )
                    next_started = (
                        (str(current["processing_started_at"] or "") or now)
                        if norm_status == "processing"
                        else ""
                    )
                    next_claim_token = (
                        (expected_claim_token or str(current["claim_token"] or ""))
                        if norm_status == "processing"
                        else ""
                    )
                    where_sql = (
                        "WHERE id = ? AND status = 'processing' AND claim_token = ?"
                        if expected_claim_token is not None
                        else "WHERE id = ?"
                    )
                    params: list[Any] = [
                        norm_status,
                        next_pattern,
                        err_text,
                        next_started,
                        next_claim_token,
                        json.dumps(meta, ensure_ascii=False),
                        now,
                        item_id,
                    ]
                    if expected_claim_token is not None:
                        params.append(expected_claim_token)
                    cur = conn.execute(
                        f"""
                        UPDATE items
                        SET status = ?, pattern = ?, last_error = ?, processing_started_at = ?, claim_token = ?, source_meta_json = ?, updated_at = ?
                        {where_sql}
                        """,
                        params,
                    )
                    if expected_claim_token is not None and int(cur.rowcount or 0) == 0:
                        raise StaleClaimError(
                            f"Stale claim token for item {item_id}; refusing to overwrite newer worker status"
                        )
                return self.get_item(item_id)
            except sqlite3.OperationalError as exc:
                msg = str(exc).lower()
                if ("locked" in msg or "busy" in msg) and attempt < 5:
                    time.sleep(0.02 * (attempt + 1))
                    continue
                raise
        raise RuntimeError("Failed to mark item status after retries")

    def reclaim_stale_processing(
        self,
        *,
        stale_after_sec: float = DEFAULT_PROCESSING_LEASE_SEC,
        error_message: str = "Processing lease expired (reclaimed stale worker lock)",
    ) -> int:
        """Transition expired 'processing' rows back to 'failed' so they never stay stuck as zombies."""
        for attempt in range(6):
            now_dt = datetime.now(timezone.utc)
            now = utc_now_precise()
            reclaimed = 0
            try:
                with self.connect() as conn:
                    conn.execute("BEGIN IMMEDIATE")
                    rows = conn.execute(
                        "SELECT id, processing_started_at, claim_token, updated_at, source_meta_json FROM items WHERE status = 'processing'"
                    ).fetchall()
                    for row in rows:
                        if not _is_processing_stale(
                            str(row["processing_started_at"] or ""),
                            str(row["updated_at"] or ""),
                            now_dt=now_dt,
                            stale_after_sec=stale_after_sec,
                        ):
                            continue
                        try:
                            meta = json.loads(row["source_meta_json"] or "{}")
                            if not isinstance(meta, dict):
                                meta = {}
                        except json.JSONDecodeError:
                            meta = {}
                        meta["last_error"] = error_message
                        cur = conn.execute(
                            """
                            UPDATE items
                            SET status = 'failed', last_error = ?, processing_started_at = '', claim_token = '', source_meta_json = ?, updated_at = ?
                            WHERE id = ? AND status = 'processing' AND processing_started_at = ? AND claim_token = ?
                            """,
                            (
                                error_message,
                                json.dumps(meta, ensure_ascii=False),
                                now,
                                row["id"],
                                str(row["processing_started_at"] or ""),
                                str(row["claim_token"] or ""),
                            ),
                        )
                        reclaimed += int(cur.rowcount or 0)
                return reclaimed
            except sqlite3.OperationalError as exc:
                msg = str(exc).lower()
                if ("locked" in msg or "busy" in msg) and attempt < 5:
                    time.sleep(0.02 * (attempt + 1))
                    continue
                raise
        raise RuntimeError("Failed to reclaim stale processing items after retries")

    def renew_processing_lease(self, item_id: int, *, claim_token: str) -> bool:
        """Extend an active worker's processing lease when its claim_token still owns the item."""
        if not claim_token:
            return False
        for attempt in range(6):
            now = utc_now_precise()
            try:
                with self.connect() as conn:
                    conn.execute("BEGIN IMMEDIATE")
                    cur = conn.execute(
                        """
                        UPDATE items
                        SET processing_started_at = ?, updated_at = ?
                        WHERE id = ? AND status = 'processing' AND claim_token = ?
                        """,
                        (now, now, item_id, claim_token),
                    )
                    return int(cur.rowcount or 0) > 0
            except sqlite3.OperationalError as exc:
                msg = str(exc).lower()
                if ("locked" in msg or "busy" in msg) and attempt < 5:
                    time.sleep(0.02 * (attempt + 1))
                    continue
                raise
        return False

    def verify_claim_token(self, item_id: int, claim_token: str) -> bool:
        """Check whether item_id is currently processing under the given claim_token."""
        if not claim_token:
            return False
        with self.connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM items WHERE id = ? AND status = 'processing' AND claim_token = ?",
                (item_id, claim_token),
            ).fetchone()
        return row is not None

    def claim_item_for_processing(
        self,
        item_id: int,
        *,
        allowed_statuses: Sequence[str] | None = None,
        allow_any_status: bool = False,
        pattern: str | None = None,
        stale_after_sec: float = DEFAULT_PROCESSING_LEASE_SEC,
    ) -> dict[str, Any] | None:
        """Atomically claim an item (or reclaim an expired processing lease) by setting status='processing' and a fresh claim_token."""
        allowed = tuple(allowed_statuses or ("queued", "pending"))
        for attempt in range(6):
            now_dt = datetime.now(timezone.utc)
            now = utc_now_precise()
            lease_started = now
            claim_token = uuid.uuid4().hex
            try:
                with self.connect() as conn:
                    conn.execute("BEGIN IMMEDIATE")
                    row = conn.execute(
                        "SELECT id, status, pattern, processing_started_at, claim_token, updated_at, source_meta_json FROM items WHERE id = ?",
                        (item_id,),
                    ).fetchone()
                    if not row:
                        return None
                    cur_status = str(row["status"] or "")
                    old_started = str(row["processing_started_at"] or "")
                    old_claim_token = str(row["claim_token"] or "")
                    reclaiming_stale = False
                    if cur_status == "processing":
                        if not _is_processing_stale(
                            old_started,
                            str(row["updated_at"] or ""),
                            now_dt=now_dt,
                            stale_after_sec=stale_after_sec,
                        ):
                            return None
                        reclaiming_stale = True
                    elif not allow_any_status and cur_status not in allowed:
                        return None

                    try:
                        meta = json.loads(row["source_meta_json"] or "{}")
                        if not isinstance(meta, dict):
                            meta = {}
                    except json.JSONDecodeError:
                        meta = {}
                    meta.pop("last_error", None)
                    next_pattern = (
                        pattern.strip().lower()
                        if pattern and pattern.strip()
                        else (row["pattern"] or "default")
                    )

                    if reclaiming_stale:
                        cur = conn.execute(
                            """
                            UPDATE items
                            SET status = 'processing', pattern = ?, last_error = '', processing_started_at = ?, claim_token = ?, source_meta_json = ?, updated_at = ?
                            WHERE id = ? AND status = 'processing' AND processing_started_at = ? AND claim_token = ?
                            """,
                            (next_pattern, lease_started, claim_token, json.dumps(meta, ensure_ascii=False), now, item_id, old_started, old_claim_token),
                        )
                    elif allow_any_status:
                        cur = conn.execute(
                            """
                            UPDATE items
                            SET status = 'processing', pattern = ?, last_error = '', processing_started_at = ?, claim_token = ?, source_meta_json = ?, updated_at = ?
                            WHERE id = ? AND status != 'processing'
                            """,
                            (next_pattern, lease_started, claim_token, json.dumps(meta, ensure_ascii=False), now, item_id),
                        )
                    else:
                        placeholders = ", ".join("?" for _ in allowed)
                        cur = conn.execute(
                            f"""
                            UPDATE items
                            SET status = 'processing', pattern = ?, last_error = '', processing_started_at = ?, claim_token = ?, source_meta_json = ?, updated_at = ?
                            WHERE id = ? AND status IN ({placeholders})
                            """,
                            (next_pattern, lease_started, claim_token, json.dumps(meta, ensure_ascii=False), now, item_id, *allowed),
                        )
                    if cur.rowcount == 0:
                        return None
                claimed_item = self.get_item(item_id, include_transcript=True)
                if not claimed_item or str(claimed_item.get("claim_token") or "") != claim_token:
                    return None
                return claimed_item
            except sqlite3.OperationalError as exc:
                msg = str(exc).lower()
                if ("locked" in msg or "busy" in msg) and attempt < 5:
                    time.sleep(0.02 * (attempt + 1))
                    continue
                raise
        raise RuntimeError("Failed to claim item for processing after retries")

    def list_queue_items(self, *, include_failed: bool = False, limit: int = 20) -> list[dict[str, Any]]:
        """List queued (and optionally failed/partial) items, strictly prioritizing queued over failed."""
        limit = validate_limit(limit, default=20, minimum=1, maximum=200)
        statuses = ("queued", "pending", "failed", "error", "partial") if include_failed else ("queued", "pending")
        placeholders = ", ".join("?" for _ in statuses)
        with self.connect() as conn:
            cols = self._items_columns(conn) if self.read_only else {"pattern", "last_error"}
            pattern_expr = "i.pattern" if "pattern" in cols else "'default' AS pattern"
            error_expr = "i.last_error" if "last_error" in cols else "'' AS last_error"
            rows = conn.execute(
                f"""
                SELECT
                    i.id, i.url, i.canonical_url, i.platform, i.title, i.author, i.summary,
                    i.status, {pattern_expr}, {error_expr}, i.content_route, i.created_at, i.updated_at
                FROM items i
                WHERE i.status IN ({placeholders})
                ORDER BY
                    CASE WHEN i.status IN ('queued', 'pending') THEN 0 ELSE 1 END ASC,
                    CASE WHEN i.status IN ('queued', 'pending') THEN i.created_at ELSE i.updated_at END ASC,
                    i.id ASC
                LIMIT ?
                """,
                (*statuses, limit),
            ).fetchall()
        out: list[dict[str, Any]] = []
        for r in rows:
            d = dict(r)
            d["pattern"] = d.get("pattern") or "default"
            d["last_error"] = d.get("last_error") or ""
            out.append(d)
        return out

    def get_queue_summary(self, *, limit: int = 50) -> dict[str, Any]:
        """Return queue counts across states plus lists of queued, processing, and failed items."""
        limit = validate_limit(limit, default=50, minimum=1, maximum=200)
        counts = {"queued": 0, "processing": 0, "ready": 0, "partial": 0, "failed": 0, "total": 0}
        with self.connect() as conn:
            cols = self._items_columns(conn) if self.read_only else {"pattern", "last_error"}
            pattern_expr = "pattern" if "pattern" in cols else "'default' AS pattern"
            error_expr = "last_error" if "last_error" in cols else "'' AS last_error"
            grouped = conn.execute("SELECT status, COUNT(*) AS cnt FROM items GROUP BY status").fetchall()
            for r in grouped:
                norm = normalize_item_status(r["status"])
                cnt = int(r["cnt"])
                counts["total"] += cnt
                if norm in counts:
                    counts[norm] += cnt

            def _fetch_group(statuses: tuple[str, ...]) -> list[dict[str, Any]]:
                ph = ", ".join("?" for _ in statuses)
                rows = conn.execute(
                    f"""
                    SELECT id, url, platform, title, status, {pattern_expr}, {error_expr}, created_at, updated_at
                    FROM items
                    WHERE status IN ({ph})
                    ORDER BY updated_at DESC, id DESC
                    LIMIT ?
                    """,
                    (*statuses, limit),
                ).fetchall()
                res: list[dict[str, Any]] = []
                for row in rows:
                    d = dict(row)
                    d["status"] = normalize_item_status(d.get("status"))
                    d["pattern"] = d.get("pattern") or "default"
                    d["last_error"] = d.get("last_error") or ""
                    res.append(d)
                return res

            queued_items = _fetch_group(("queued", "pending"))
            processing_items = _fetch_group(("processing",))
            failed_items = _fetch_group(("failed", "error"))
            partial_items = _fetch_group(("partial",))

        return {
            "counts": counts,
            "queued_items": queued_items,
            "processing_items": processing_items,
            "failed_items": failed_items,
            "partial_items": partial_items,
        }

    def delete_item(self, item_id: int) -> bool:
        with self.connect() as conn:
            cur = conn.execute("DELETE FROM items WHERE id = ?", (item_id,))
        return cur.rowcount > 0

    # --- Transcripts (.md.gz with path traversal & decompression bomb guards) ---

    def _safe_transcript_path(self, filename_or_path: str) -> Path:
        root = self.config.transcripts_dir.resolve()
        candidate_raw = Path(filename_or_path)
        if candidate_raw.is_absolute():
            resolved = candidate_raw.resolve()
        else:
            resolved = (root / candidate_raw).resolve()
        try:
            resolved.relative_to(root)
        except ValueError as exc:
            raise ValueError(f"Transcript path escapes archive directory: {filename_or_path}") from exc
        if resolved.suffix != ".gz":
            raise ValueError("Transcript file must end with .md.gz")
        return resolved

    def save_transcript(
        self,
        item_id: int,
        markdown_text: str,
        *,
        expected_claim_token: str | None = None,
    ) -> str:
        """Atomically write compressed .md.gz transcript and link it to the item, gated by claim_token."""
        raw_bytes = markdown_text.encode("utf-8")
        if len(raw_bytes) > MAX_TRANSCRIPT_BYTES:
            raise ValueError(f"Transcript exceeds {MAX_TRANSCRIPT_BYTES} byte safety cap")
        filename = f"{int(item_id)}.md.gz"
        target = self._safe_transcript_path(filename)
        if expected_claim_token is not None and not expected_claim_token:
            raise StaleClaimError(
                f"Stale empty claim token for item {item_id}; refusing to overwrite transcript"
            )

        # Compress in memory first so stale-claim rejections create zero temp files and lock time stays minimal
        buf = io.BytesIO()
        with gzip.GzipFile(filename=f"{item_id}.md", mode="wb", fileobj=buf) as gz:
            gz.write(raw_bytes)
        gz_bytes = buf.getvalue()

        for attempt in range(6):
            now = utc_now_precise()
            try:
                with self.connect() as conn:
                    conn.execute("BEGIN IMMEDIATE")
                    if expected_claim_token is not None:
                        cur = conn.execute(
                            """
                            UPDATE items
                            SET transcript_path = ?, updated_at = ?
                            WHERE id = ? AND status = 'processing' AND claim_token = ?
                            """,
                            (filename, now, item_id, expected_claim_token),
                        )
                        if int(cur.rowcount or 0) == 0:
                            raise StaleClaimError(
                                f"Stale claim token for item {item_id}; refusing to overwrite transcript"
                            )
                    else:
                        conn.execute(
                            "UPDATE items SET transcript_path = ?, updated_at = ? WHERE id = ?",
                            (filename, now, item_id),
                        )

                    target.parent.mkdir(parents=True, exist_ok=True)
                    fd, tmp_name = tempfile.mkstemp(
                        prefix=f".{item_id}_", suffix=".tmp", dir=str(target.parent)
                    )
                    try:
                        with os.fdopen(fd, "wb") as fh:
                            fh.write(gz_bytes)
                        os.replace(tmp_name, target)
                    except Exception:
                        if os.path.exists(tmp_name):
                            os.unlink(tmp_name)
                        raise
                return filename
            except sqlite3.OperationalError as exc:
                msg = str(exc).lower()
                if ("locked" in msg or "busy" in msg) and attempt < 5:
                    time.sleep(0.02 * (attempt + 1))
                    continue
                raise
        raise RuntimeError("Failed to save transcript after retries")

    def read_transcript(self, filename_or_path: str) -> str:
        """Safely decompress a .md.gz transcript with path traversal and 4 MiB bomb guard."""
        target = self._safe_transcript_path(filename_or_path)
        if not target.is_file():
            raise FileNotFoundError(f"Transcript not found: {target.name}")
        chunks: list[bytes] = []
        total = 0
        with gzip.open(target, "rb") as gz:
            while True:
                chunk = gz.read(65536)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_TRANSCRIPT_BYTES:
                    raise ValueError(
                        f"Transcript decompression exceeded {MAX_TRANSCRIPT_BYTES} byte safety cap"
                    )
                chunks.append(chunk)
        return b"".join(chunks).decode("utf-8")

    # --- Skills ---

    def save_skill(
        self,
        *,
        item_id: int | None,
        slug: str,
        name: str,
        description: str,
        markdown: str,
        export_dir: Path | None = None,
        expected_claim_token: str | None = None,
    ) -> dict[str, Any]:
        base_slug = slugify(slug, fallback="distilled-skill")
        if not SLUG_RE.match(base_slug):
            raise ValueError(f"Invalid skill slug: {base_slug}")

        base_dir = (export_dir.expanduser().resolve() if export_dir else self.config.skills_dir.resolve())

        for attempt in range(6):
            now = utc_now()
            try:
                with self.connect() as conn:
                    conn.execute("BEGIN IMMEDIATE")
                    if expected_claim_token is not None:
                        if item_id is None:
                            raise StaleClaimError("Cannot verify claim token without item_id")
                        owner = conn.execute(
                            "SELECT status, claim_token FROM items WHERE id = ?",
                            (item_id,),
                        ).fetchone()
                        if (
                            not owner
                            or str(owner["status"] or "") != "processing"
                            or str(owner["claim_token"] or "") != expected_claim_token
                        ):
                            raise StaleClaimError(
                                f"Stale claim token for item {item_id}; refusing to overwrite SKILL.md"
                            )
                    base_dir.mkdir(parents=True, exist_ok=True)
                    own_existing = (
                        conn.execute(
                            "SELECT id, slug, export_path FROM skills WHERE item_id = ? LIMIT 1",
                            (item_id,),
                        ).fetchone()
                        if item_id is not None
                        else None
                    )

                    own_id = own_existing["id"] if own_existing else None
                    own_export_path = (
                        Path(own_existing["export_path"]).resolve()
                        if own_existing and own_existing["export_path"]
                        else None
                    )

                    def _slug_taken_in_db(candidate: str) -> bool:
                        row = conn.execute("SELECT id FROM skills WHERE slug = ?", (candidate,)).fetchone()
                        return row is not None and row["id"] != own_id

                    def _disk_path_conflicts(candidate: str) -> bool:
                        disk_file = (base_dir / candidate / "SKILL.md").resolve()
                        if not disk_file.exists():
                            return False
                        # Only allow in-place overwrite when target equals this skill's own registered export_path
                        return own_export_path is None or disk_file != own_export_path

                    def _is_taken(candidate: str) -> bool:
                        return _slug_taken_in_db(candidate) or _disk_path_conflicts(candidate)

                    preferred_slug = own_existing["slug"] if own_existing else base_slug
                    chosen_slug = preferred_slug
                    if _is_taken(chosen_slug):
                        found = False
                        if item_id is not None:
                            item_candidate = slugify(
                                f"{preferred_slug[:50]}-item-{item_id}",
                                fallback=f"skill-item-{item_id}",
                            )
                            if not _is_taken(item_candidate):
                                chosen_slug = item_candidate
                                found = True
                        if not found:
                            idx = 2
                            while True:
                                cand = slugify(f"{preferred_slug[:50]}-{idx}", fallback=f"skill-{idx}")
                                if not _is_taken(cand):
                                    chosen_slug = cand
                                    break
                                idx += 1

                    skill_dir = (base_dir / chosen_slug).resolve()
                    try:
                        skill_dir.relative_to(base_dir)
                    except ValueError as exc:
                        raise ValueError("Skill export path escapes skills directory") from exc
                    skill_dir.mkdir(parents=True, exist_ok=True)
                    skill_file = skill_dir / "SKILL.md"

                    # Keep YAML frontmatter `name:` consistent if slug was disambiguated
                    final_md = markdown
                    if chosen_slug != base_slug and final_md.startswith("---\n"):
                        final_md = re.sub(r"(?m)^name:\s*.*$", f"name: {chosen_slug}", final_md, count=1)

                    fd, tmp_name = tempfile.mkstemp(prefix=".skill_", suffix=".tmp", dir=str(skill_dir))
                    try:
                        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
                            fh.write(final_md)
                        os.replace(tmp_name, skill_file)
                    except Exception:
                        if os.path.exists(tmp_name):
                            os.unlink(tmp_name)
                        raise

                    final_name = chosen_slug if chosen_slug != base_slug else name
                    if own_id is not None:
                        conn.execute(
                            """
                            UPDATE skills
                            SET item_id = ?, slug = ?, name = ?, description = ?, markdown = ?,
                                export_path = ?, updated_at = ?
                            WHERE id = ?
                            """,
                            (item_id, chosen_slug, final_name, description, final_md, str(skill_file), now, own_id),
                        )
                        skill_id = own_id
                    else:
                        cur = conn.execute(
                            """
                            INSERT INTO skills (item_id, slug, name, description, markdown, export_path, created_at, updated_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (item_id, chosen_slug, final_name, description, final_md, str(skill_file), now, now),
                        )
                        skill_id = cur.lastrowid
                    row = conn.execute("SELECT * FROM skills WHERE id = ?", (skill_id,)).fetchone()
                    return dict(row)
            except sqlite3.OperationalError as exc:
                msg = str(exc).lower()
                if ("locked" in msg or "busy" in msg) and attempt < 5:
                    time.sleep(0.02 * (attempt + 1))
                    continue
                raise
        raise RuntimeError("Failed to save skill after retries")

    def count_skills(self, query: str | None = None) -> int:
        with self.connect() as conn:
            if query and query.strip():
                like = f"%{query.strip()}%"
                return int(
                    conn.execute(
                        """
                        SELECT COUNT(*) FROM skills s
                        WHERE s.slug LIKE ? OR s.name LIKE ? OR s.description LIKE ? OR s.markdown LIKE ?
                        """,
                        (like, like, like, like),
                    ).fetchone()[0]
                )
            return int(conn.execute("SELECT COUNT(*) FROM skills").fetchone()[0])

    def list_skills(self, query: str | None = None, limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
        limit = validate_limit(limit, default=100, minimum=1, maximum=200)
        offset = validate_offset(offset, default=0)
        with self.connect() as conn:
            if query and query.strip():
                like = f"%{query.strip()}%"
                rows = conn.execute(
                    """
                    SELECT s.*, i.title AS item_title, i.platform AS item_platform, i.url AS item_url
                    FROM skills s
                    LEFT JOIN items i ON i.id = s.item_id
                    WHERE s.slug LIKE ? OR s.name LIKE ? OR s.description LIKE ? OR s.markdown LIKE ?
                    ORDER BY s.updated_at DESC, s.id DESC
                    LIMIT ? OFFSET ?
                    """,
                    (like, like, like, like, limit, offset),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT s.*, i.title AS item_title, i.platform AS item_platform, i.url AS item_url
                    FROM skills s
                    LEFT JOIN items i ON i.id = s.item_id
                    ORDER BY s.updated_at DESC, s.id DESC
                    LIMIT ? OFFSET ?
                    """,
                    (limit, offset),
                ).fetchall()
        return [dict(r) for r in rows]

    def get_skill_by_slug(self, slug: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT s.*, i.title AS item_title, i.platform AS item_platform, i.url AS item_url
                FROM skills s
                LEFT JOIN items i ON i.id = s.item_id
                WHERE s.slug = ?
                """,
                (slug,),
            ).fetchone()
        return dict(row) if row else None

    def get_skill_by_item(self, item_id: int) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM skills WHERE item_id = ? ORDER BY updated_at DESC LIMIT 1",
                (item_id,),
            ).fetchone()
        return dict(row) if row else None

    # --- Sync Runs & Overview ---

    def record_sync_run(
        self,
        *,
        source: str,
        status: str,
        added_count: int = 0,
        updated_count: int = 0,
        error_message: str = "",
    ) -> int:
        now = utc_now()
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO sync_runs (source, status, added_count, updated_count, error_message, started_at, finished_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (source, status, added_count, updated_count, error_message, now, now),
            )
            return int(cur.lastrowid)

    def get_overview(self) -> dict[str, Any]:
        counts = {"queued": 0, "processing": 0, "ready": 0, "partial": 0, "failed": 0, "total": 0}
        with self.connect() as conn:
            total_items = conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]
            unread_items = conn.execute("SELECT COUNT(*) FROM items WHERE is_read = 0").fetchone()[0]
            status_rows = conn.execute("SELECT status, COUNT(*) AS cnt FROM items GROUP BY status").fetchall()
            for r in status_rows:
                norm = normalize_item_status(r["status"])
                cnt = int(r["cnt"])
                counts["total"] += cnt
                if norm in counts:
                    counts[norm] += cnt
            total_skills = conn.execute("SELECT COUNT(*) FROM skills").fetchone()[0]
            platform_rows = conn.execute(
                "SELECT platform, COUNT(*) AS cnt FROM items GROUP BY platform"
            ).fetchall()
        platforms = {r["platform"]: r["cnt"] for r in platform_rows}
        platforms["podcast"] = platforms.get("xiaoyuzhou", 0) + platforms.get("podcast_rss", 0)
        return {
            "total_items": total_items,
            "unread_items": unread_items,
            "pending_items": counts["queued"],
            "queued_items": counts["queued"],
            "processing_items": counts["processing"],
            "ready_items": counts["ready"],
            "partial_items": counts["partial"],
            "failed_items": counts["failed"],
            "queue": counts,
            "total_skills": total_skills,
            "platforms": platforms,
            "folders": self.list_folders(),
        }
