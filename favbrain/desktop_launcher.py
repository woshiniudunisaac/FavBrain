"""Zero-dependency desktop double-click launcher for FavBrain (macOS + Windows).

Domain: Desktop Runtime Entrypoint
IO: Initializes local SQLite workspace (auto-seeding demo data when empty), probes/binds
    loopback HTTP server, opens system browser, and handles graceful shutdown & smoke checks.
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, Sequence

from favbrain import __version__
from favbrain.config import AppConfig, configure_utf8_stdio
from favbrain.demo import seed_demo_data
from favbrain.server import create_server, resolve_web_dir
from favbrain.storage import Storage

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
MAX_PORT = 8799


def _safe_log(message: str, *, log_file: Path | None = None, stderr: bool = False) -> None:
    """Write launcher output safely even in PyInstaller --windowed mode where stdio may be None."""
    stream = sys.stderr if stderr else sys.stdout
    if stream is not None:
        try:
            print(message, file=stream, flush=True)
        except OSError:
            pass
    if log_file is not None:
        try:
            log_file.parent.mkdir(parents=True, exist_ok=True)
            timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
            with log_file.open("a", encoding="utf-8") as fh:
                fh.write(f"[{timestamp}] {message}\n")
        except OSError:
            pass


def resolve_bundled_resource(rel_path: str) -> Path:
    """Resolve a bundled resource path (e.g. 'skills/favbrain/SKILL.md') across source & PyInstaller."""
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            candidate = Path(meipass) / rel_path
            if candidate.exists():
                return candidate.resolve()
        exe_dir = Path(sys.executable).resolve().parent
        for base in (exe_dir, exe_dir / "_internal"):
            candidate = base / rel_path
            if candidate.exists():
                return candidate.resolve()

    repo_candidate = Path(__file__).resolve().parent.parent / rel_path
    if repo_candidate.exists():
        return repo_candidate.resolve()
    return (Path(__file__).resolve().parent / rel_path).resolve()


def _http_get_json(url: str, *, timeout: float = 0.6) -> tuple[int, dict[str, Any]] | None:
    """Fetch a local JSON endpoint without proxy interference; returns (status, payload) or None."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    req = urllib.request.Request(url, method="GET")
    try:
        with opener.open(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            data = json.loads(raw)
            if isinstance(data, dict):
                return resp.status, data
            return None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return None


def _http_post_json(url: str, payload: dict[str, Any] | None = None, *, timeout: float = 2.0) -> tuple[int, dict[str, Any]]:
    """POST JSON to a local endpoint without proxy interference."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    body = json.dumps(payload or {}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with opener.open(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
        return resp.status, json.loads(raw)


def probe_favbrain_instance(host: str, port: int, *, timeout: float = 0.5) -> dict[str, Any] | None:
    """Return health payload if an existing FavBrain instance is listening on host:port, else None."""
    for endpoint in ("/api/health", "/api/status"):
        result = _http_get_json(f"http://{host}:{port}{endpoint}", timeout=timeout)
        if result is not None:
            status, payload = result
            if status == 200 and payload.get("app") == "favbrain":
                return payload
    return None


def _is_port_listening(host: str, port: int, *, timeout: float = 0.15) -> bool:
    """Return True if a TCP listener is already accepting connections on host:port.

    Required on Windows because SO_REUSEADDR can otherwise allow a second bind on an active port.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(timeout)
        return sock.connect_ex((host, port)) == 0


def ensure_initialized_workspace(config: AppConfig, *, demo_lang: str = "zh") -> tuple[Storage, bool]:
    """Ensure SQLite workspace exists and auto-seed demo items if empty.

    Returns (storage, seeded_demo).
    """
    db_existed = config.db_path.is_file()
    storage = Storage(config)
    if (not db_existed) or storage.count_items() == 0:
        seed_demo_data(storage, lang=demo_lang)
        return storage, True
    return storage, False


def bind_available_server(
    storage: Storage,
    *,
    host: str = DEFAULT_HOST,
    start_port: int = DEFAULT_PORT,
    max_port: int = MAX_PORT,
    provider_name: str | None = None,
    desktop_mode: bool = True,
    on_shutdown: Callable[[], None] | None = None,
) -> tuple[ThreadingHTTPServer, int]:
    """Bind ThreadingHTTPServer to the first free port in [start_port, max_port]."""
    last_error: OSError | None = None
    for port in range(start_port, max_port + 1):
        if _is_port_listening(host, port):
            continue
        try:
            server = create_server(
                storage,
                host=host,
                port=port,
                provider_name=provider_name,
                desktop_mode=desktop_mode,
                allow_shutdown=desktop_mode,
                on_shutdown=on_shutdown,
            )
            return server, int(server.server_address[1])
        except OSError as exc:
            last_error = exc
            continue
    raise RuntimeError(
        f"No free local port available on {host} in range {start_port}..{max_port}"
        + (f" ({last_error})" if last_error else "")
    )


def wait_for_server_ready(host: str, port: int, *, timeout: float = 10.0) -> dict[str, Any]:
    """Poll /api/health until the local server responds with FavBrain health metadata."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        info = probe_favbrain_instance(host, port, timeout=0.5)
        if info is not None:
            return info
        time.sleep(0.05)
    raise RuntimeError(f"Timed out waiting for FavBrain server on http://{host}:{port}")


def run_headless_smoke(host: str, port: int) -> None:
    """Verify live HTTP UI, health, demo items, and graceful /api/shutdown without opening a browser."""
    base = f"http://{host}:{port}"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    # 1. Root HTML UI
    with opener.open(f"{base}/", timeout=3.0) as resp:
        if resp.status != 200:
            raise RuntimeError(f"GET / returned HTTP {resp.status}")
        html = resp.read().decode("utf-8", errors="replace")
        if "FavBrain" not in html:
            raise RuntimeError("GET / response missing FavBrain marker")

    # 2. Health endpoint
    health = _http_get_json(f"{base}/api/health", timeout=3.0)
    if health is None or health[0] != 200 or health[1].get("app") != "favbrain":
        raise RuntimeError(f"Unexpected /api/health response: {health!r}")

    # 3. Demo items seeded
    items_res = _http_get_json(f"{base}/api/items", timeout=3.0)
    if items_res is None or items_res[0] != 200:
        raise RuntimeError(f"Unexpected /api/items response: {items_res!r}")
    items_payload = items_res[1]
    if int(items_payload.get("total", 0)) < 1 or not items_payload.get("items"):
        raise RuntimeError(f"Expected seeded demo items in /api/items, got: {items_payload!r}")

    # 4. Graceful shutdown endpoint
    shutdown_status, shutdown_payload = _http_post_json(f"{base}/api/shutdown", {}, timeout=3.0)
    if shutdown_status != 200 or not shutdown_payload.get("shutting_down"):
        raise RuntimeError(f"Unexpected /api/shutdown response: {shutdown_status} {shutdown_payload!r}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="favbrain-desktop",
        description="FavBrain Desktop Launcher — double-click local workbench with zero setup.",
    )
    parser.add_argument("--version", action="version", version=f"favbrain-desktop {__version__}")
    parser.add_argument(
        "--data-dir",
        type=str,
        default=None,
        help="Override local data directory (default: $FAVBRAIN_DATA_DIR, $FAVBRAIN_HOME, or ~/.favbrain)",
    )
    parser.add_argument(
        "--host",
        type=str,
        default=DEFAULT_HOST,
        help=f"Loopback host to bind (default: {DEFAULT_HOST})",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_PORT,
        help=f"Preferred starting port (default: {DEFAULT_PORT}, auto-increments up to {MAX_PORT})",
    )
    parser.add_argument(
        "--lang",
        choices=("zh", "en"),
        default=os.environ.get("FAVBRAIN_DEMO_LANG", "zh").strip().lower() or "zh",
        help="Demo seed language when workspace is empty (default: zh)",
    )
    parser.add_argument(
        "--provider",
        type=str,
        default=None,
        help="Optional default AI provider override",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Do not automatically open the system web browser",
    )
    parser.add_argument(
        "--headless-smoke",
        action="store_true",
        help="Start server, run HTTP self-check against / and /api/items, shut down cleanly, and exit 0",
    )
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    browser_opener: Callable[[str], Any] = webbrowser.open,
) -> int:
    configure_utf8_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)

    config = AppConfig.from_env(args.data_dir)
    log_file = config.data_dir / "desktop.log"
    host = args.host or DEFAULT_HOST
    preferred_port = int(args.port)

    # Single-instance check: if FavBrain is already running on preferred_port, focus browser and exit
    if not args.headless_smoke:
        existing = probe_favbrain_instance(host, preferred_port, timeout=0.5)
        if existing is not None:
            url = f"http://{host}:{preferred_port}"
            _safe_log(f"FavBrain is already running at {url}; focusing browser.", log_file=log_file)
            if not args.no_browser:
                browser_opener(url)
            return 0

    web_dir = resolve_web_dir()
    if not (web_dir / "index.html").is_file():
        _safe_log(f"Error: bundled web assets missing at {web_dir}", log_file=log_file, stderr=True)
        return 1

    storage, seeded = ensure_initialized_workspace(config, demo_lang=args.lang)
    if seeded:
        _safe_log(
            f"Initialized FavBrain workspace at {config.data_dir} with demo dataset ({args.lang}).",
            log_file=log_file,
        )

    shutdown_event = threading.Event()
    server, bound_port = bind_available_server(
        storage,
        host=host,
        start_port=preferred_port,
        max_port=max(preferred_port + 34, MAX_PORT),
        provider_name=args.provider,
        desktop_mode=True,
        on_shutdown=shutdown_event.set,
    )

    server_thread = threading.Thread(
        target=server.serve_forever,
        kwargs={"poll_interval": 0.2},
        daemon=True,
        name="favbrain-desktop-http",
    )
    server_thread.start()

    try:
        wait_for_server_ready(host, bound_port, timeout=10.0)
        url = f"http://{host}:{bound_port}"
        _safe_log(f"FavBrain desktop workbench ready at {url}", log_file=log_file)

        if args.headless_smoke:
            run_headless_smoke(host, bound_port)
            shutdown_event.wait(timeout=5.0)
            _safe_log(f"Headless smoke test passed on {url}", log_file=log_file)
            return 0

        if not args.no_browser:
            browser_opener(url)

        # Install signal handlers when running on the main thread
        if threading.current_thread() is threading.main_thread():
            def _handle_signal(_signum: int, _frame: Any) -> None:
                shutdown_event.set()

            for sig_name in ("SIGINT", "SIGTERM"):
                sig = getattr(signal, sig_name, None)
                if sig is not None:
                    try:
                        signal.signal(sig, _handle_signal)
                    except (ValueError, OSError):
                        pass

        while not shutdown_event.is_set() and server_thread.is_alive():
            shutdown_event.wait(timeout=0.3)
        return 0
    except KeyboardInterrupt:
        return 0
    except Exception as exc:
        _safe_log(f"FavBrain desktop launcher error: {exc}", log_file=log_file, stderr=True)
        return 1
    finally:
        try:
            server.shutdown()
        except Exception:
            pass
        try:
            server.server_close()
        except Exception:
            pass
        server_thread.join(timeout=5.0)


if __name__ == "__main__":
    raise SystemExit(main())
