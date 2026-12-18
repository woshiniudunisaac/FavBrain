"""Unit and integration tests for the FavBrain desktop double-click launcher and shutdown API."""

from __future__ import annotations

import json
import socket
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from favbrain.config import AppConfig
from favbrain.desktop_launcher import (
    bind_available_server,
    ensure_initialized_workspace,
    main as desktop_main,
    resolve_bundled_resource,
)
from favbrain.server import create_server, resolve_web_dir
from favbrain.storage import Storage


class TestDesktopLauncher(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_empty_workspace_auto_seeds_demo_zh_and_is_idempotent(self) -> None:
        data_dir = self.tmp_path / "fresh_workspace"
        config = AppConfig(data_dir=data_dir)
        self.assertFalse(config.db_path.exists())

        storage, seeded = ensure_initialized_workspace(config, demo_lang="zh")
        self.assertTrue(seeded)
        self.assertTrue(config.db_path.is_file())
        self.assertEqual(storage.count_items(), 3)
        self.assertGreaterEqual(storage.count_skills(), 1)

        # Second call sees existing items and does not re-seed
        storage2, seeded2 = ensure_initialized_workspace(config, demo_lang="zh")
        self.assertFalse(seeded2)
        self.assertEqual(storage2.count_items(), 3)

    def test_port_fallback_skips_occupied_non_favbrain_port(self) -> None:
        storage, _ = ensure_initialized_workspace(AppConfig(data_dir=self.tmp_path / "port_test"))

        # Occupy an ephemeral loopback port with an unrelated TCP listener
        blocker = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        blocker.bind(("127.0.0.1", 0))
        blocker.listen(1)
        occupied_port = blocker.getsockname()[1]
        try:
            server, bound_port = bind_available_server(
                storage,
                host="127.0.0.1",
                start_port=occupied_port,
                max_port=occupied_port + 20,
                desktop_mode=True,
            )
            try:
                self.assertGreater(bound_port, occupied_port)
                self.assertLessEqual(bound_port, occupied_port + 20)
            finally:
                server.server_close()
        finally:
            blocker.close()

    def test_single_instance_reuses_existing_favbrain_server(self) -> None:
        data_dir = self.tmp_path / "single_inst"
        storage, _ = ensure_initialized_workspace(AppConfig(data_dir=data_dir))
        server = create_server(storage, host="127.0.0.1", port=0, desktop_mode=True)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        opened_urls: list[str] = []
        try:
            rc = desktop_main(
                ["--data-dir", str(data_dir), "--port", str(port)],
                browser_opener=opened_urls.append,
            )
            self.assertEqual(rc, 0)
            self.assertEqual(opened_urls, [f"http://127.0.0.1:{port}"])
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)

    def test_shutdown_endpoint_graceful_exit_and_disabled_by_default(self) -> None:
        storage, _ = ensure_initialized_workspace(AppConfig(data_dir=self.tmp_path / "shutdown_test"))

        # 1. Disabled by default (standard `favbrain serve`)
        cli_server = create_server(storage, host="127.0.0.1", port=0)
        cli_port = cli_server.server_address[1]
        cli_thread = threading.Thread(target=cli_server.serve_forever, daemon=True)
        cli_thread.start()
        try:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with opener.open(f"http://127.0.0.1:{cli_port}/api/health", timeout=3) as resp:
                health = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(health["ok"])
                self.assertEqual(health["app"], "favbrain")
                self.assertFalse(health["shutdown_enabled"])

            req = urllib.request.Request(
                f"http://127.0.0.1:{cli_port}/api/shutdown",
                data=b"{}",
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                opener.open(req, timeout=3)
            self.assertEqual(ctx.exception.code, 403)
            ctx.exception.close()
        finally:
            cli_server.shutdown()
            cli_server.server_close()
            cli_thread.join(timeout=5)

        # 2. Enabled in desktop mode: triggers graceful shutdown and callback
        stopped = threading.Event()
        desk_server = create_server(
            storage,
            host="127.0.0.1",
            port=0,
            desktop_mode=True,
            on_shutdown=stopped.set,
        )
        desk_port = desk_server.server_address[1]
        desk_thread = threading.Thread(
            target=desk_server.serve_forever,
            kwargs={"poll_interval": 0.1},
            daemon=True,
        )
        desk_thread.start()
        try:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with opener.open(f"http://127.0.0.1:{desk_port}/api/health", timeout=3) as resp:
                health = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(health["desktop_mode"])
                self.assertTrue(health["shutdown_enabled"])

            req = urllib.request.Request(
                f"http://127.0.0.1:{desk_port}/api/shutdown",
                data=b"{}",
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with opener.open(req, timeout=3) as resp:
                self.assertEqual(resp.status, 200)
                payload = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(payload["shutting_down"])

            self.assertTrue(stopped.wait(timeout=3.0), "on_shutdown callback was not invoked")
            desk_thread.join(timeout=3.0)
            self.assertFalse(desk_thread.is_alive(), "Desktop server did not exit after /api/shutdown")
        finally:
            desk_server.server_close()

    def test_headless_smoke_mode_succeeds_without_opening_browser(self) -> None:
        data_dir = self.tmp_path / "smoke_workspace"
        opened_urls: list[str] = []
        rc = desktop_main(
            ["--data-dir", str(data_dir), "--headless-smoke"],
            browser_opener=opened_urls.append,
        )
        self.assertEqual(rc, 0)
        self.assertEqual(opened_urls, [])

        storage = Storage(AppConfig(data_dir=data_dir))
        self.assertEqual(storage.count_items(), 3)
        self.assertGreaterEqual(storage.count_skills(), 1)

    def test_meipass_resource_resolution_fallback(self) -> None:
        fake_meipass = self.tmp_path / "meipass_bundle"
        fake_web = fake_meipass / "favbrain" / "web"
        fake_web.mkdir(parents=True)
        (fake_web / "index.html").write_text("<html>FavBrain</html>", encoding="utf-8")

        fake_skill = fake_meipass / "skills" / "favbrain" / "SKILL.md"
        fake_skill.parent.mkdir(parents=True)
        fake_skill.write_text("---\nname: favbrain\n---\n", encoding="utf-8")

        with mock.patch.object(sys, "frozen", True, create=True), mock.patch.object(
            sys, "_MEIPASS", str(fake_meipass), create=True
        ):
            self.assertEqual(resolve_web_dir(), fake_web.resolve())
            self.assertEqual(resolve_bundled_resource("skills/favbrain/SKILL.md"), fake_skill.resolve())


if __name__ == "__main__":
    unittest.main()
