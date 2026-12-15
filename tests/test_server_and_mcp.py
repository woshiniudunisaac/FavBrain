"""Integration tests for the live HTTP Workbench server and Read-Only MCP stdio server."""

from __future__ import annotations

import io
import json
import sqlite3
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from favbrain.config import AppConfig
from favbrain.demo import seed_demo_data
from favbrain.mcp_server import MCPServer
from favbrain.server import create_server
from favbrain.storage import Storage


class TestServerAndMCP(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)
        self.storage = Storage(AppConfig(data_dir=self.tmp_path / "data"))
        self.demo_info = seed_demo_data(self.storage)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_live_http_server_endpoints_and_security(self) -> None:
        # Insert an item containing an XSS payload to verify safe JSON/UI handling
        xss_item, _ = self.storage.upsert_item(
            url="https://example.org/xss-test",
            title='<script>alert("xss")</script> Safe Title',
            raw_text='<img src=x onerror=alert(1)> Normal text',
        )

        server = create_server(self.storage, host="127.0.0.1", port=0, provider_name="mock")
        port = server.server_address[1]
        base = f"http://127.0.0.1:{port}"
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            # 1. Root HTML
            with urllib.request.urlopen(f"{base}/") as resp:
                self.assertEqual(resp.status, 200)
                html = resp.read().decode("utf-8")
                self.assertIn("FavBrain", html)
                self.assertIn("Content-Security-Policy", resp.headers)

            # 2. Static JS contains strict HTML escaping and explicit UTF-8 JS MIME type
            with urllib.request.urlopen(f"{base}/static/app.js") as resp:
                self.assertEqual(resp.status, 200)
                self.assertTrue(resp.headers.get("Content-Type", "").startswith("application/javascript"))
                js = resp.read().decode("utf-8")
                self.assertIn("escapeHtml", js)

            # 3. API GET endpoints
            for ep in (
                "/api/overview",
                "/api/items",
                f"/api/items/{xss_item['id']}",
                "/api/folders",
                "/api/skills",
                "/api/search?q=SQLite",
            ):
                with urllib.request.urlopen(f"{base}{ep}") as resp:
                    self.assertEqual(resp.status, 200, f"Failed GET {ep}")
                    data = json.loads(resp.read().decode("utf-8"))
                    self.assertIsInstance(data, dict)

            # 4. Cross-origin CSRF mutation blocked
            bad_req = urllib.request.Request(
                f"{base}/api/folders",
                data=json.dumps({"name": "Evil"}).encode("utf-8"),
                headers={"Content-Type": "application/json", "Origin": "https://evil.example.com"},
                method="POST",
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(bad_req)
            self.assertEqual(ctx.exception.code, 403)
            ctx.exception.close()

            # 5. SSRF URL blocked via POST /api/items
            ssrf_req = urllib.request.Request(
                f"{base}/api/items",
                data=json.dumps({"url": "http://169.254.169.254/latest/meta-data/"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx2:
                urllib.request.urlopen(ssrf_req)
            self.assertEqual(ctx2.exception.code, 400)
            ctx2.exception.close()

            # 6. Pagination on /api/items (total, limit, offset, has_more)
            with urllib.request.urlopen(f"{base}/api/items?limit=2&offset=0") as resp:
                page1 = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(page1["count"], 2)
                self.assertEqual(page1["total"], 4)
                self.assertTrue(page1["has_more"])
            with urllib.request.urlopen(f"{base}/api/items?limit=2&offset=2") as resp:
                page2 = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(page2["count"], 2)
                self.assertEqual(page2["offset"], 2)
                self.assertFalse(page2["has_more"])
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)

    def test_mcp_stdio_jsonrpc_roundtrip(self) -> None:
        slug = self.demo_info["demo_skill_slug"]
        first_item_id = self.demo_info["item_ids"][0]
        requests = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "search_stashes", "arguments": {"query": "SQLite"}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "list_folders", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "list_skills", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "get_skill_markdown", "arguments": {"slug": slug}}},
            {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "get_stash_detail", "arguments": {"item_id": first_item_id}}},
        ]
        stdin_buf = io.BytesIO(("\n".join(json.dumps(r) for r in requests) + "\n").encode("utf-8"))
        stdout_buf = io.BytesIO()

        MCPServer(self.storage).serve_stdio(stdin=stdin_buf, stdout=stdout_buf)
        responses = [json.loads(line) for line in stdout_buf.getvalue().decode("utf-8").splitlines() if line.strip()]
        self.assertEqual(len(responses), 7)  # notification produces no response

        # initialize
        self.assertEqual(responses[0]["id"], 1)
        self.assertEqual(responses[0]["result"]["serverInfo"]["name"], "favbrain")

        # tools/list
        tool_names = {t["name"] for t in responses[1]["result"]["tools"]}
        self.assertEqual(
            tool_names,
            {
                "search_stashes",
                "get_stash_detail",
                "list_folders",
                "list_skills",
                "get_skill_markdown",
                "list_patterns",
                "process_queue",
            },
        )

        # search_stashes
        search_payload = json.loads(responses[2]["result"]["content"][0]["text"])
        self.assertGreaterEqual(search_payload["count"], 1)

        # list_folders
        folders_payload = json.loads(responses[3]["result"]["content"][0]["text"])
        self.assertGreaterEqual(len(folders_payload["folders"]), 6)

        # list_skills
        skills_payload = json.loads(responses[4]["result"]["content"][0]["text"])
        self.assertGreaterEqual(len(skills_payload["skills"]), 1)

        # get_skill_markdown
        skill_md = responses[5]["result"]["content"][0]["text"]
        self.assertTrue(skill_md.startswith("---\nname: "))

        # get_stash_detail
        detail_payload = json.loads(responses[6]["result"]["content"][0]["text"])
        self.assertEqual(detail_payload["id"], first_item_id)

    def test_mcp_read_only_storage_and_non_object_jsonrpc_guard(self) -> None:
        ro_storage = Storage(self.storage.config, read_only=True)
        # Reads work cleanly in read-only mode
        self.assertGreaterEqual(len(ro_storage.list_folders()), 6)
        # Any accidental write attempt is blocked by SQLite mode=ro / query_only=ON
        with self.assertRaises(sqlite3.OperationalError):
            ro_storage.create_folder("Should Fail")

        # Non-object JSON-RPC payloads return -32600 Invalid Request without crashing
        bad_stream = io.BytesIO(b"[1, 2, 3]\n\"not-an-object\"\n42\n")
        out_stream = io.BytesIO()
        MCPServer(ro_storage).serve_stdio(stdin=bad_stream, stdout=out_stream)
        responses = [json.loads(ln) for ln in out_stream.getvalue().decode("utf-8").splitlines() if ln.strip()]
        self.assertEqual(len(responses), 3)
        for resp in responses:
            self.assertEqual(resp["error"]["code"], -32600)

    def test_skills_pagination_over_100_records_and_api_process_counts(self) -> None:
        from unittest import mock

        # Seed 105 skills to verify pagination breaks the old 100-item ceiling
        for i in range(105):
            self.storage.save_skill(
                item_id=None,
                slug=f"bulk-skill-{i:03d}",
                name=f"bulk-skill-{i:03d}",
                description=f"Bulk skill {i}",
                markdown=f"---\nname: bulk-skill-{i:03d}\ndescription: Bulk {i}\n---\n# Bulk {i}\n",
            )
        total_expected = self.storage.count_skills()
        self.assertGreaterEqual(total_expected, 105)
        tail = self.storage.list_skills(limit=50, offset=100)
        self.assertEqual(len(tail), total_expected - 100)

        # Add 1 pending item that will fall into partial when distillation fails
        self.storage.upsert_item(
            url="https://example.org/api-partial",
            platform="web",
            title="AI Agent Workflow Guide",
            raw_text=("Step-by-step workflow checklist for reliable agents. " * 10),
        )

        server = create_server(self.storage, host="127.0.0.1", port=0, provider_name="mock")
        port = server.server_address[1]
        base = f"http://127.0.0.1:{port}"
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with urllib.request.urlopen(f"{base}/api/skills?limit=40&offset=80") as resp:
                page = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(page["total"], total_expected)
                self.assertEqual(page["limit"], 40)
                self.assertEqual(page["offset"], 80)
                self.assertEqual(page["count"], total_expected - 80)
                self.assertFalse(page["has_more"])

            req = urllib.request.Request(
                f"{base}/api/process",
                data=json.dumps({}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with mock.patch("favbrain.ai_engine.distill_skill", side_effect=RuntimeError("boom")):
                with urllib.request.urlopen(req) as resp:
                    proc_data = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(proc_data["succeeded"], 0)
                    self.assertEqual(proc_data["partial"], 1)
                    self.assertEqual(proc_data["failed"], 0)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)

    def test_xiaohongshu_douyin_api_filter_and_bilingual_static_ui(self) -> None:
        self.storage.upsert_item(
            url="https://www.xiaohongshu.com/explore/xhs001",
            platform="xiaohongshu",
            title="XHS Test Note",
            raw_text="Sample content",
        )
        self.storage.upsert_item(
            url="https://www.douyin.com/video/dy001",
            platform="douyin",
            title="Douyin Test Video",
            raw_text="Sample video transcript",
        )

        server = create_server(self.storage, host="127.0.0.1", port=0, provider_name="mock")
        port = server.server_address[1]
        base = f"http://127.0.0.1:{port}"
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with urllib.request.urlopen(f"{base}/api/items?platform=xiaohongshu") as resp:
                xhs_data = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(xhs_data["total"], 1)
                self.assertEqual(xhs_data["items"][0]["platform"], "xiaohongshu")
                self.assertEqual(xhs_data["items"][0]["title"], "XHS Test Note")

            with urllib.request.urlopen(f"{base}/api/items?platform=douyin") as resp:
                dy_data = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(dy_data["total"], 1)
                self.assertEqual(dy_data["items"][0]["platform"], "douyin")
                self.assertEqual(dy_data["items"][0]["title"], "Douyin Test Video")

            with urllib.request.urlopen(f"{base}/") as resp:
                html = resp.read().decode("utf-8")
                self.assertIn('data-platform="xiaohongshu"', html)
                self.assertIn('data-platform="douyin"', html)
                self.assertIn('id="lang-toggle-btn"', html)

            with urllib.request.urlopen(f"{base}/static/app.js") as resp:
                js = resp.read().decode("utf-8")
                for marker in ("favbrain_lang", "小红书", "抖音", "原文结构", "真伪核查", "蒸馏技能"):
                    self.assertIn(marker, js)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)

    def test_init_demo_lang_zh_cli_and_seeder(self) -> None:
        import contextlib
        from favbrain.cli import main as cli_main

        zh_dir = self.tmp_path / "zh_demo"
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = cli_main(["--data-dir", str(zh_dir), "init", "--demo", "--lang", "zh"])
        self.assertEqual(rc, 0)
        self.assertIn("(zh)", out.getvalue())

        zh_storage = Storage(AppConfig(data_dir=zh_dir))
        items = zh_storage.list_items()
        self.assertEqual(len(items), 3)
        platforms = {it["platform"] for it in items}
        self.assertEqual(platforms, {"xiaohongshu", "douyin", "github"})

        xhs_items = zh_storage.list_items(platform="xiaohongshu")
        self.assertEqual(len(xhs_items), 1)
        self.assertTrue(xhs_items[0]["has_skill"])
        full_xhs = zh_storage.get_item(xhs_items[0]["id"])
        assert full_xhs is not None
        self.assertTrue(full_xhs["structured_md"].strip())
        self.assertTrue(full_xhs["fact_check_md"].strip())
        self.assertTrue(full_xhs["deconstruct_md"].strip())

        skills = zh_storage.list_skills()
        self.assertGreaterEqual(len(skills), 1)
        skill_path = Path(skills[0]["export_path"])
        self.assertTrue(skill_path.is_file())
        self.assertTrue(skill_path.read_text(encoding="utf-8").startswith("---\nname: "))


if __name__ == "__main__":
    unittest.main()
