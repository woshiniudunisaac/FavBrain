"""Local HTTP Workbench Server (stdlib ThreadingHTTPServer, bound to 127.0.0.1 by default).

Domain: Local Web API & Static UI Server
IO: Serves static web assets and JSON REST endpoints backed by local SQLite Storage.
"""

from __future__ import annotations

import importlib.resources
import json
import mimetypes
import re
import sys
import threading
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable

from favbrain import __version__
from favbrain.ai_engine import (
    distill_skill,
    process_item,
    process_queue,
    summarize_batch_results,
)
from favbrain.config import validate_limit, validate_offset
from favbrain.ingest import ingest_url
from favbrain.patterns import list_patterns, load_pattern
from favbrain.security import SSRFError
from favbrain.storage import Storage

MAX_BODY_BYTES = 1 * 1024 * 1024  # 1 MiB JSON payload cap
LOCAL_ORIGINS = {"127.0.0.1", "localhost", "::1"}
LOOPBACK_CLIENTS = {"127.0.0.1", "::1"}
STATIC_CONTENT_TYPES: dict[str, str] = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
}


def resolve_web_dir() -> Path:
    """Resolve the bundled `web/` static assets directory (supports PyInstaller `_MEIPASS` and wheel installs)."""
    candidates: list[Path] = []
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            base = Path(meipass)
            candidates.extend([base / "favbrain" / "web", base / "web"])
        exe_dir = Path(sys.executable).resolve().parent
        candidates.extend([exe_dir / "favbrain" / "web", exe_dir / "_internal" / "favbrain" / "web"])

    candidates.append(Path(__file__).resolve().parent / "web")

    for candidate in candidates:
        if (candidate / "index.html").is_file():
            return candidate.resolve()

    try:
        res_dir = importlib.resources.files("favbrain").joinpath("web")
        res_path = Path(str(res_dir))
        if (res_path / "index.html").is_file():
            return res_path.resolve()
    except Exception:
        pass

    return (Path(__file__).resolve().parent / "web").resolve()


WEB_DIR = resolve_web_dir()


def _is_allowed_origin(origin: str, server_host: str) -> bool:
    if not origin:
        return True
    parsed = urllib.parse.urlparse(origin)
    host = (parsed.hostname or "").lower()
    return parsed.scheme in ("http", "https") and (host in LOCAL_ORIGINS or host == server_host.lower())


def create_server(
    storage: Storage,
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
    provider_name: str | None = None,
    desktop_mode: bool = False,
    allow_shutdown: bool = False,
    on_shutdown: Callable[[], None] | None = None,
) -> ThreadingHTTPServer:
    """Create a configured ThreadingHTTPServer instance without blocking."""
    shutdown_enabled = bool(allow_shutdown or desktop_mode)
    web_dir = resolve_web_dir()

    class WorkbenchHandler(BaseHTTPRequestHandler):
        server_version = f"favbrain/{__version__}"

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            # Keep server stdout quiet in tests; errors still surface via HTTP status
            return

        def _send_security_headers(self, *, is_html: bool = False) -> None:
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            if is_html:
                self.send_header(
                    "Content-Security-Policy",
                    "default-src 'self'; img-src 'self' https: data:; style-src 'self'; script-src 'self'; object-src 'none'; base-uri 'none'",
                )

        def _send_json(self, status: int, payload: Any) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self._send_security_headers()
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _send_static(self, rel_path: str) -> None:
            target = (web_dir / rel_path).resolve()
            try:
                target.relative_to(web_dir.resolve())
            except ValueError:
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "Forbidden path"})
                return
            if not target.is_file():
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
                return
            body = target.read_bytes()
            ctype = STATIC_CONTENT_TYPES.get(target.suffix.lower())
            if not ctype:
                guessed, _ = mimetypes.guess_type(str(target))
                ctype = guessed or "application/octet-stream"
                if ctype.startswith(("text/", "application/javascript")):
                    ctype = f"{ctype}; charset=utf-8"
            self.send_response(HTTPStatus.OK)
            self._send_security_headers(is_html=target.suffix == ".html")
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _read_json_body(self) -> dict[str, Any]:
            length_str = self.headers.get("Content-Length", "0")
            try:
                length = int(length_str)
            except ValueError:
                raise ValueError("Invalid Content-Length header")
            if length < 0 or length > MAX_BODY_BYTES:
                raise ValueError(f"Request body exceeds {MAX_BODY_BYTES} byte limit")
            if length == 0:
                return {}
            raw = self.rfile.read(length)
            data = json.loads(raw.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("JSON body must be an object")
            return data

        def _check_csrf(self) -> bool:
            origin = self.headers.get("Origin", "").strip()
            if origin and not _is_allowed_origin(origin, host):
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "Cross-origin mutation blocked"})
                return False
            return True

        def do_GET(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)

            if path == "/" or path == "/index.html":
                self._send_static("index.html")
                return
            if path.startswith("/static/"):
                self._send_static(path[len("/static/"):])
                return

            try:
                if path in ("/api/health", "/api/status"):
                    self._send_json(
                        HTTPStatus.OK,
                        {
                            "ok": True,
                            "app": "favbrain",
                            "version": __version__,
                            "desktop_mode": bool(desktop_mode),
                            "shutdown_enabled": shutdown_enabled,
                        },
                    )
                    return

                if path == "/api/overview":
                    self._send_json(HTTPStatus.OK, storage.get_overview())
                    return

                if path == "/api/folders":
                    self._send_json(HTTPStatus.OK, {"folders": storage.list_folders()})
                    return

                if path == "/api/patterns":
                    patterns = [p.to_dict() for p in list_patterns(storage.config.patterns_dir)]
                    self._send_json(HTTPStatus.OK, {"patterns": patterns})
                    return

                if path == "/api/queue":
                    limit = validate_limit((qs.get("limit") or [None])[0], default=50, minimum=1, maximum=200)
                    self._send_json(HTTPStatus.OK, storage.get_queue_summary(limit=limit))
                    return

                if path == "/api/shutdown":
                    if not shutdown_enabled:
                        self._send_json(HTTPStatus.FORBIDDEN, {"error": "Shutdown endpoint is disabled"})
                        return
                    client_ip = (self.client_address[0] or "").strip()
                    if client_ip not in LOOPBACK_CLIENTS:
                        self._send_json(HTTPStatus.FORBIDDEN, {"error": "Shutdown is restricted to 127.0.0.1"})
                        return
                    self._send_json(
                        HTTPStatus.OK,
                        {"ok": True, "shutting_down": True, "app": "favbrain"},
                    )
                    srv = self.server

                    def _trigger_shutdown() -> None:
                        if on_shutdown is not None:
                            try:
                                on_shutdown()
                            except Exception:
                                pass
                        srv.shutdown()

                    threading.Thread(target=_trigger_shutdown, daemon=True).start()
                    return

                if path == "/api/items":
                    platform = (qs.get("platform") or [""])[0] or None
                    folder_id_str = (qs.get("folder_id") or [""])[0].strip()
                    if folder_id_str and not folder_id_str.isdigit():
                        raise ValueError("folder_id must be a positive integer")
                    folder_id = int(folder_id_str) if folder_id_str else None
                    folder_slug = (qs.get("folder_slug") or [""])[0] or None
                    unread_only = (qs.get("unread") or ["0"])[0].lower() in ("1", "true", "yes")
                    has_skill = (qs.get("has_skill") or ["0"])[0].lower() in ("1", "true", "yes")
                    status = (qs.get("status") or [""])[0] or None
                    q = (qs.get("q") or [""])[0] or None
                    limit = validate_limit((qs.get("limit") or [None])[0], default=24, minimum=1, maximum=200)
                    offset = validate_offset((qs.get("offset") or [None])[0], default=0)
                    total = storage.count_items(
                        platform=platform,
                        folder_id=folder_id,
                        folder_slug=folder_slug,
                        unread_only=unread_only,
                        has_skill=has_skill,
                        status=status,
                        query=q,
                    )
                    items = storage.list_items(
                        platform=platform,
                        folder_id=folder_id,
                        folder_slug=folder_slug,
                        unread_only=unread_only,
                        has_skill=has_skill,
                        status=status,
                        query=q,
                        limit=limit,
                        offset=offset,
                    )
                    self._send_json(
                        HTTPStatus.OK,
                        {
                            "items": items,
                            "count": len(items),
                            "total": total,
                            "limit": limit,
                            "offset": offset,
                            "has_more": (offset + len(items)) < total,
                        },
                    )
                    return

                m_item = re.fullmatch(r"/api/items/(\d+)", path)
                if m_item:
                    item_id = int(m_item.group(1))
                    item = storage.get_item(item_id, include_transcript=True)
                    if not item:
                        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Item not found"})
                        return
                    skill = storage.get_skill_by_item(item_id)
                    item["skill"] = skill
                    self._send_json(HTTPStatus.OK, {"item": item})
                    return

                if path == "/api/skills":
                    q = (qs.get("q") or [""])[0] or None
                    limit = validate_limit((qs.get("limit") or [None])[0], default=24, minimum=1, maximum=200)
                    offset = validate_offset((qs.get("offset") or [None])[0], default=0)
                    total = storage.count_skills(query=q)
                    skills = storage.list_skills(query=q, limit=limit, offset=offset)
                    self._send_json(
                        HTTPStatus.OK,
                        {
                            "skills": skills,
                            "count": len(skills),
                            "total": total,
                            "limit": limit,
                            "offset": offset,
                            "has_more": (offset + len(skills)) < total,
                        },
                    )
                    return

                m_skill = re.fullmatch(r"/api/skills/([a-z0-9][a-z0-9-]{0,63})", path)
                if m_skill:
                    skill = storage.get_skill_by_slug(m_skill.group(1))
                    if not skill:
                        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Skill not found"})
                        return
                    self._send_json(HTTPStatus.OK, {"skill": skill})
                    return

                if path == "/api/search":
                    q = (qs.get("q") or [""])[0].strip()
                    platform = (qs.get("platform") or [""])[0] or None
                    limit = validate_limit((qs.get("limit") or [None])[0], default=30, minimum=1, maximum=200)
                    items = storage.list_items(query=q, platform=platform, limit=limit)
                    skills = storage.list_skills(query=q, limit=limit)
                    self._send_json(HTTPStatus.OK, {"query": q, "items": items, "skills": skills})
                    return

                self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown endpoint: {path}"})
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            except Exception as exc:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})

        def do_POST(self) -> None:  # noqa: N802
            if not self._check_csrf():
                return
            path = urllib.parse.urlparse(self.path).path
            try:
                body = self._read_json_body()

                if path == "/api/shutdown":
                    if not shutdown_enabled:
                        self._send_json(HTTPStatus.FORBIDDEN, {"error": "Shutdown endpoint is disabled"})
                        return
                    client_ip = (self.client_address[0] or "").strip()
                    if client_ip not in LOOPBACK_CLIENTS:
                        self._send_json(HTTPStatus.FORBIDDEN, {"error": "Shutdown is restricted to 127.0.0.1"})
                        return
                    self._send_json(
                        HTTPStatus.OK,
                        {"ok": True, "shutting_down": True, "app": "favbrain"},
                    )
                    srv = self.server

                    def _trigger_shutdown() -> None:
                        if on_shutdown is not None:
                            try:
                                on_shutdown()
                            except Exception:
                                pass
                        srv.shutdown()

                    threading.Thread(target=_trigger_shutdown, daemon=True).start()
                    return

                if path == "/api/items":
                    url = str(body.get("url") or "").strip()
                    if not url:
                        self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Field 'url' is required"})
                        return
                    fetch_network = bool(body.get("fetch_network", True))
                    title_override = str(body.get("title") or "").strip()
                    enqueue = bool(body.get("queue", False))
                    raw_pattern = str(body.get("pattern") or "").strip() or None
                    validated_pattern: str | None = None
                    if raw_pattern is not None:
                        validated_pattern = load_pattern(raw_pattern, patterns_dir=storage.config.patterns_dir).name
                    res = ingest_url(
                        storage,
                        url,
                        fetch_network=fetch_network,
                        title_override=title_override,
                        pattern=validated_pattern,
                        enqueue=enqueue,
                    )
                    item = res["item"]
                    if not enqueue and body.get("process"):
                        proc = process_item(
                            storage,
                            item["id"],
                            provider_name=provider_name,
                            pattern=validated_pattern,
                        )
                        item = proc["item"]
                    self._send_json(
                        HTTPStatus.CREATED if res["created"] else HTTPStatus.OK,
                        {
                            "item": item,
                            "created": res["created"],
                            "queued": res.get("queued", False),
                            "already_processing": res.get("already_processing", False),
                            "hint": res.get("hint", ""),
                        },
                    )
                    return

                if path == "/api/folders":
                    name = str(body.get("name") or "").strip()
                    icon = str(body.get("icon") or "📁").strip()
                    folder = storage.create_folder(name=name, icon=icon)
                    self._send_json(HTTPStatus.CREATED, {"folder": folder})
                    return

                if path in ("/api/process", "/api/queue/process"):
                    limit = validate_limit(body.get("limit"), default=20, minimum=1, maximum=200)
                    prov = body.get("provider") or provider_name
                    retry_failed = bool(body.get("retry_failed", False))
                    raw_pattern = str(body.get("pattern") or "").strip() or None
                    auto_distill = bool(body.get("auto_distill", True))
                    results = process_queue(
                        storage,
                        provider_name=prov,
                        limit=limit,
                        retry_failed=retry_failed,
                        pattern=raw_pattern,
                        auto_distill=auto_distill,
                    )
                    counts = summarize_batch_results(results)
                    self._send_json(
                        HTTPStatus.OK,
                        {
                            "processed": counts["succeeded"],
                            "total": counts["total"],
                            "succeeded": counts["succeeded"],
                            "partial": counts["partial"],
                            "failed": counts["failed"],
                            "queue": storage.get_queue_summary()["counts"],
                        },
                    )
                    return

                m_proc = re.fullmatch(r"/api/items/(\d+)/process", path)
                if m_proc:
                    item_id = int(m_proc.group(1))
                    prov = body.get("provider") or provider_name
                    raw_pattern = str(body.get("pattern") or "").strip() or None
                    res = process_item(storage, item_id, provider_name=prov, pattern=raw_pattern)
                    self._send_json(
                        HTTPStatus.OK,
                        {
                            "item": res["item"],
                            "route": res["route"],
                            "pattern": res["pattern"],
                            "skill": res["skill"],
                            "error": res.get("error"),
                        },
                    )
                    return

                m_distill = re.fullmatch(r"/api/items/(\d+)/distill", path)
                if m_distill:
                    item_id = int(m_distill.group(1))
                    prov = body.get("provider") or provider_name
                    skill = distill_skill(storage, item_id, provider_name=prov)
                    self._send_json(HTTPStatus.OK, {"skill": skill})
                    return

                self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown endpoint: {path}"})
            except SSRFError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": f"SSRF blocked: {exc}"})
            except KeyError as exc:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": str(exc)})
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            except Exception as exc:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})

        def do_PATCH(self) -> None:  # noqa: N802
            if not self._check_csrf():
                return
            path = urllib.parse.urlparse(self.path).path
            m_item = re.fullmatch(r"/api/items/(\d+)", path)
            if not m_item:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown endpoint: {path}"})
                return
            try:
                body = self._read_json_body()
                item_id = int(m_item.group(1))
                is_read = body.get("is_read")
                if is_read is not None:
                    is_read = bool(is_read)
                folder_id = body.get("folder_id")
                if folder_id is not None:
                    folder_id = int(folder_id)
                updated = storage.update_item_user_fields(
                    item_id,
                    is_read=is_read,
                    folder_id=folder_id,
                    lock_folder=True,
                )
                if not updated:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "Item not found"})
                    return
                self._send_json(HTTPStatus.OK, {"item": updated})
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            except Exception as exc:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})

        def do_DELETE(self) -> None:  # noqa: N802
            if not self._check_csrf():
                return
            path = urllib.parse.urlparse(self.path).path
            m_item = re.fullmatch(r"/api/items/(\d+)", path)
            if not m_item:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown endpoint: {path}"})
                return
            deleted = storage.delete_item(int(m_item.group(1)))
            if not deleted:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Item not found"})
                return
            self._send_json(HTTPStatus.OK, {"deleted": True})

    return ThreadingHTTPServer((host, port), WorkbenchHandler)
