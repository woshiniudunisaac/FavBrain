"""Tests for Fabric-inspired modular Patterns and Karakeep-inspired async queue state machine."""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from favbrain.ai_engine import process_item, process_queue
from favbrain.cli import main as cli_main
from favbrain.config import AppConfig
from favbrain.ingest import hydrate_queued_item, ingest_url
from favbrain.mcp_server import MCPServer
from favbrain.patterns import MAX_PATTERN_BYTES, list_patterns, load_pattern
from favbrain.server import create_server
from favbrain.storage import StaleClaimError, Storage
from favbrain.transcribe import transcribe_media_to_archive

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestPatternsAndQueue(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)
        self.config = AppConfig(data_dir=self.tmp_path / "data")
        self.storage = Storage(self.config)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_builtin_and_custom_patterns_with_traversal_guards(self) -> None:
        builtin_names = [p.name for p in list_patterns(self.config.patterns_dir)]
        self.assertEqual(
            builtin_names,
            ["default", "extract_wisdom", "viral_teardown", "fact_check", "skill_distill"],
        )

        # Custom pattern with YAML frontmatter + another plain Markdown custom pattern
        (self.config.patterns_dir / "my_lens.md").write_text(
            "---\ntitle: My Custom Lens\ndescription: Custom synthesis lens\n---\n"
            "Analyze the source using first principles and output crisp bullet points.\n",
            encoding="utf-8",
        )
        (self.config.patterns_dir / "plain_lens.md").write_text(
            "# Plain Lens\nHighlight concrete engineering constraints.\n",
            encoding="utf-8",
        )
        # Custom pattern overriding built-in name
        (self.config.patterns_dir / "extract_wisdom.md").write_text(
            "# Custom Extract Wisdom\nOverride prompt for wisdom extraction.\n",
            encoding="utf-8",
        )

        all_patterns = {p.name: p for p in list_patterns(self.config.patterns_dir)}
        self.assertIn("my_lens", all_patterns)
        self.assertIn("plain_lens", all_patterns)
        self.assertEqual(all_patterns["my_lens"].source, "custom")
        self.assertEqual(all_patterns["my_lens"].title, "My Custom Lens")
        self.assertEqual(all_patterns["plain_lens"].title, "Plain Lens")
        self.assertEqual(all_patterns["extract_wisdom"].source, "custom")

        loaded = load_pattern("my_lens", patterns_dir=self.config.patterns_dir)
        self.assertEqual(loaded.description, "Custom synthesis lens")
        self.assertIn("first principles", loaded.system_prompt)

        # Path traversal & invalid names must be rejected
        for bad_name in ("../secret", "..\\secret", "sub/pattern", ".hidden", "bad name", ".."):
            with self.subTest(bad_name=bad_name):
                with self.assertRaises(ValueError):
                    load_pattern(bad_name, patterns_dir=self.config.patterns_dir)

        # Unknown pattern raises ValueError
        with self.assertRaises(ValueError):
            load_pattern("does_not_exist", patterns_dir=self.config.patterns_dir)

        # Oversized custom pattern rejected
        (self.config.patterns_dir / "huge_pattern.md").write_text(
            "A" * (MAX_PATTERN_BYTES + 128),
            encoding="utf-8",
        )
        with self.assertRaises(ValueError):
            load_pattern("huge_pattern", patterns_dir=self.config.patterns_dir)
        self.assertNotIn("huge_pattern", [p.name for p in list_patterns(self.config.patterns_dir)])

        # Escaping symlink rejected by load_pattern and skipped in list_patterns
        outside_file = self.tmp_path / "outside_secret.md"
        outside_file.write_text("# Secret\nDo not read outside patterns dir.\n", encoding="utf-8")
        symlink_path = self.config.patterns_dir / "evil_link.md"
        try:
            symlink_path.symlink_to(outside_file)
        except OSError:
            pass
        else:
            with self.assertRaises(ValueError):
                load_pattern("evil_link", patterns_dir=self.config.patterns_dir)
            self.assertNotIn("evil_link", [p.name for p in list_patterns(self.config.patterns_dir)])

    def test_all_patterns_execute_and_persist_pattern_field(self) -> None:
        item, _ = self.storage.upsert_item(
            url="https://example.org/deep-guide",
            platform="web",
            title="Local AI Systems Playbook",
            raw_text=(
                "Most cloud wrappers fail after 20 turns because state disappears. "
                "Benchmarks show SQLite FTS5 returns queries in 12 ms with 0 RAM idle overhead. "
                "I think modular workflows beat monolithic prompts."
            ),
        )

        # 1. extract_wisdom
        r_wis = process_item(self.storage, item["id"], provider_name="mock", pattern="extract_wisdom", auto_distill=False)
        self.assertEqual(r_wis["pattern"], "extract_wisdom")
        self.assertEqual(r_wis["item"]["pattern"], "extract_wisdom")
        self.assertEqual(r_wis["item"]["status"], "ready")
        for sec in ("## Core Insights", "## Counter-Intuitive Ideas", "## Verbatim Quotes", "## Actionable Items"):
            self.assertIn(sec, r_wis["item"]["structured_md"])

        # 2. viral_teardown (even on podcast_long, deconstruct_status becomes done)
        pod, _ = self.storage.upsert_item(
            url="https://www.xiaoyuzhoufm.com/episode/viral-1",
            platform="xiaoyuzhou",
            title="Podcast Viral Hook Study",
            duration_sec=2400,
            raw_text="Stop losing 90% of listeners in the first 5 seconds. Open with tension and a clear benchmark.",
        )
        r_vir = process_item(self.storage, pod["id"], provider_name="mock", pattern="viral_teardown", auto_distill=False)
        self.assertEqual(r_vir["item"]["pattern"], "viral_teardown")
        self.assertEqual(r_vir["item"]["deconstruct_status"], "done")
        for sec in ("## Opening Hook Mechanics", "## Pacing & Structure Rhythm", "## Emotional Triggers", "## Reusable Template"):
            self.assertIn(sec, r_vir["item"]["deconstruct_md"])

        # 3. fact_check
        r_fc = process_item(self.storage, item["id"], provider_name="mock", pattern="fact_check", auto_distill=False)
        self.assertEqual(r_fc["item"]["pattern"], "fact_check")
        for sec in (
            "## Trust Verdict",
            "## Verifiable Facts vs. Opinions",
            "## Reasoning Gaps & Biases",
            "## Items Requiring Verification",
            "## Promo / Hidden-Ad Signals",
        ):
            self.assertIn(sec, r_fc["item"]["fact_check_md"])

        # 4. skill_distill forces SKILL.md creation even on a short note with auto_distill=False
        short_item, _ = self.storage.upsert_item(
            url="https://example.org/short-tip",
            platform="web",
            title="Short Verification Tip",
            raw_text="Check output logs after running tests.",
        )
        r_sk = process_item(self.storage, short_item["id"], provider_name="mock", pattern="skill_distill", auto_distill=False)
        self.assertEqual(r_sk["item"]["pattern"], "skill_distill")
        self.assertIsNotNone(r_sk["skill"])
        self.assertTrue(Path(r_sk["skill"]["export_path"]).is_file())

        # 5. Custom pattern works in both mock and live LLM provider modes
        (self.config.patterns_dir / "custom_lens.md").write_text(
            "---\ntitle: Custom Lens\ndescription: Custom prompt test\n---\nCUSTOM_DIRECTIVE_TOKEN: Extract invariants.\n",
            encoding="utf-8",
        )
        r_custom_mock = process_item(self.storage, item["id"], provider_name="mock", pattern="custom_lens", auto_distill=False)
        self.assertEqual(r_custom_mock["item"]["pattern"], "custom_lens")
        self.assertIn("CUSTOM_DIRECTIVE_TOKEN", r_custom_mock["item"]["structured_md"])

        seen_prompts: list[str] = []

        class RecordingProvider:
            name = "recording"

            def generate(self, system_prompt: str, user_prompt: str, *, temperature: float = 0.2) -> str:
                seen_prompts.append(system_prompt)
                return "## Custom Result\n- Invariant verified."

        r_custom_live = process_item(
            self.storage,
            item["id"],
            provider=RecordingProvider(),
            pattern="custom_lens",
            auto_distill=False,
        )
        self.assertEqual(len(seen_prompts), 1)
        self.assertIn("CUSTOM_DIRECTIVE_TOKEN", seen_prompts[0])
        self.assertIn("Invariant verified.", r_custom_live["item"]["structured_md"])

    def test_queue_state_machine_midflight_failure_retry_and_lazy_hydration(self) -> None:
        # 1. Fast-capture enqueue must validate URL without network fetch
        with mock.patch("favbrain.ingest.validate_public_url") as mock_val:
            with mock.patch("favbrain.ingest.safe_fetch_bytes", side_effect=AssertionError("Must not fetch during --queue")):
                q_res = ingest_url(
                    self.storage,
                    "https://example.org/queued-article",
                    pattern="extract_wisdom",
                    enqueue=True,
                )
        mock_val.assert_called_once()
        self.assertTrue(q_res["queued"])
        queued_item = q_res["item"]
        self.assertEqual(queued_item["status"], "queued")
        self.assertEqual(queued_item["pattern"], "extract_wisdom")

        # 2. Mid-flight 'processing' state check + lazy hydration before LLM call
        observed_midflight_statuses: list[str] = []
        storage_ref = self.storage

        class InspectingProvider:
            name = "inspecting"

            def generate(self, system_prompt: str, user_prompt: str, *, temperature: float = 0.2) -> str:
                live = storage_ref.get_item(queued_item["id"])
                assert live is not None
                observed_midflight_statuses.append(live["status"])
                return "## Core Insights\n- Hydrated and processed cleanly."

        fake_html = "<html><head><title>Hydrated Title</title></head><body><p>Hydrated article body text.</p></body></html>"
        fake_fetch = mock.MagicMock(
            final_url="https://example.org/queued-article",
            content_type="text/html",
            body=fake_html.encode("utf-8"),
        )
        with mock.patch("favbrain.ingest.validate_public_url"):
            with mock.patch("favbrain.ingest.safe_fetch_bytes", return_value=fake_fetch):
                proc_res = process_item(
                    self.storage,
                    queued_item["id"],
                    provider=InspectingProvider(),
                    auto_distill=False,
                )

        self.assertEqual(observed_midflight_statuses, ["processing"])
        self.assertEqual(proc_res["item"]["status"], "ready")
        self.assertEqual(proc_res["item"]["title"], "Hydrated Title")
        self.assertEqual(proc_res["item"]["last_error"], "")

        # 3. Batch failure isolation & --retry-failed recovery
        item_fail, _ = self.storage.upsert_item(
            url="https://example.org/will-fail",
            title="Flaky Item",
            raw_text="Body text for flaky item.",
            status="queued",
        )
        item_ok, _ = self.storage.upsert_item(
            url="https://example.org/will-succeed",
            title="Healthy Item",
            raw_text="Brief healthy note.",
            status="queued",
        )

        class FlakyProvider:
            name = "flaky"

            def generate(self, system_prompt: str, user_prompt: str, *, temperature: float = 0.2) -> str:
                if "Flaky Item" in user_prompt:
                    raise RuntimeError("upstream timeout 504")
                return "## Executive Summary\nHealthy summary."

        with mock.patch("favbrain.ai_engine.resolve_provider", return_value=FlakyProvider()):
            batch_1 = process_queue(self.storage, auto_distill=False)

        self.assertEqual(len(batch_1), 2)
        reloaded_fail = self.storage.get_item(item_fail["id"])
        reloaded_ok = self.storage.get_item(item_ok["id"])
        assert reloaded_fail is not None and reloaded_ok is not None
        self.assertEqual(reloaded_fail["status"], "failed")
        self.assertIn("upstream timeout 504", reloaded_fail["last_error"])
        self.assertEqual(reloaded_ok["status"], "ready")

        # Without retry_failed=True, failed items are skipped
        batch_skip = process_queue(self.storage, provider_name="mock", retry_failed=False)
        self.assertEqual(batch_skip, [])

        # With retry_failed=True, failed item retries and transitions failed -> processing -> ready
        batch_retry = process_queue(self.storage, provider_name="mock", retry_failed=True, auto_distill=False)
        self.assertEqual(len(batch_retry), 1)
        recovered = self.storage.get_item(item_fail["id"])
        assert recovered is not None
        self.assertEqual(recovered["status"], "ready")
        self.assertEqual(recovered["last_error"], "")

    def test_painless_legacy_db_migration_and_readonly_compat(self) -> None:
        legacy_cfg = AppConfig(data_dir=self.tmp_path / "legacy_data")
        legacy_cfg.ensure_dirs()
        conn = sqlite3.connect(str(legacy_cfg.db_path))
        conn.executescript(
            """
            CREATE TABLE folders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                slug TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                icon TEXT NOT NULL DEFAULT '📁',
                is_default INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );
            CREATE TABLE items (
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
                status TEXT NOT NULL DEFAULT 'pending',
                content_route TEXT NOT NULL DEFAULT 'standard',
                structured_md TEXT NOT NULL DEFAULT '',
                fact_check_md TEXT NOT NULL DEFAULT '',
                deconstruct_md TEXT NOT NULL DEFAULT '',
                deconstruct_status TEXT NOT NULL DEFAULT 'pending',
                source_meta_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE VIRTUAL TABLE items_fts USING fts5(
                title, author, summary, raw_text, structured_md, fact_check_md, deconstruct_md,
                content='items', content_rowid='id', tokenize='unicode61'
            );
            CREATE TRIGGER items_ai AFTER INSERT ON items BEGIN
                INSERT INTO items_fts(rowid, title, author, summary, raw_text, structured_md, fact_check_md, deconstruct_md)
                VALUES (new.id, new.title, new.author, new.summary, new.raw_text, new.structured_md, new.fact_check_md, new.deconstruct_md);
            END;
            CREATE TABLE skills (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_id INTEGER REFERENCES items(id) ON DELETE SET NULL,
                slug TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                markdown TEXT NOT NULL,
                export_path TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            INSERT INTO folders (slug, name, icon, is_default, created_at)
            VALUES ('inbox-misc', 'Inbox & Misc', '📥', 1, '2026-01-01T00:00:00+00:00');
            INSERT INTO items (url, canonical_url, title, raw_text, status, source_meta_json, created_at, updated_at)
            VALUES
              ('https://example.org/old-1', 'https://example.org/old-1', 'Old Pending', 'legacy_fts_token alpha', 'pending', '{}', '2026-01-01T00:00:00+00:00', '2026-01-01T00:00:00+00:00'),
              ('https://example.org/old-2', 'https://example.org/old-2', 'Old Processed', 'legacy_fts_token beta', 'processed', '{}', '2026-01-01T00:00:01+00:00', '2026-01-01T00:00:01+00:00'),
              ('https://example.org/old-3', 'https://example.org/old-3', 'Old Error', 'legacy_fts_token gamma', 'error', '{"last_error": "legacy timeout"}', '2026-01-01T00:00:02+00:00', '2026-01-01T00:00:02+00:00');
            """
        )
        conn.commit()
        conn.close()

        # Read-only open before migration must still read legacy DB cleanly
        ro_legacy = Storage(legacy_cfg, read_only=True)
        ro_items = ro_legacy.list_items()
        self.assertEqual(len(ro_items), 3)
        self.assertEqual(ro_items[0]["pattern"], "default")
        self.assertIsNotNone(ro_legacy.get_item(1))

        # Writable open migrates schema & rows without losing data
        migrated = Storage(legacy_cfg)
        summary = migrated.get_queue_summary()
        self.assertEqual(summary["counts"]["total"], 3)
        self.assertEqual(summary["counts"]["queued"], 1)
        self.assertEqual(summary["counts"]["ready"], 1)
        self.assertEqual(summary["counts"]["failed"], 1)

        item1 = migrated.get_item(1)
        item2 = migrated.get_item(2)
        item3 = migrated.get_item(3)
        assert item1 and item2 and item3
        self.assertEqual(item1["status"], "queued")
        self.assertEqual(item1["pattern"], "default")
        self.assertEqual(item2["status"], "ready")
        self.assertEqual(item3["status"], "failed")
        self.assertEqual(item3["last_error"], "legacy timeout")
        self.assertEqual(len(migrated.list_items(query="legacy_fts_token")), 3)

    def test_cli_patterns_queue_analyze_and_process(self) -> None:
        ddir = str(self.config.data_dir)

        # 1. favbrain patterns --json
        out_pat = io.StringIO()
        with contextlib.redirect_stdout(out_pat):
            rc = cli_main(["--data-dir", ddir, "patterns", "--json"])
        self.assertEqual(rc, 0)
        pat_payload = json.loads(out_pat.getvalue())
        self.assertEqual(len(pat_payload["patterns"]), 5)

        # 2. favbrain add --queue --process conflict -> exit code 2
        err_conflict = io.StringIO()
        with contextlib.redirect_stderr(err_conflict):
            rc_conflict = cli_main(["--data-dir", ddir, "add", "https://example.org/c", "--queue", "--process"])
        self.assertEqual(rc_conflict, 2)

        # 3. favbrain add <url> --queue --pattern viral_teardown
        out_add = io.StringIO()
        with mock.patch("favbrain.ingest.validate_public_url"):
            with mock.patch("favbrain.ingest.safe_fetch_bytes", side_effect=AssertionError("Must not fetch on --queue")):
                with contextlib.redirect_stdout(out_add):
                    rc_add = cli_main([
                        "--data-dir", ddir,
                        "add", "https://example.org/cli-queued",
                        "--title", "CLI Queued Post",
                        "--queue", "--pattern", "viral_teardown",
                    ])
        self.assertEqual(rc_add, 0)
        self.assertIn("Queued item #", out_add.getvalue())
        self.assertIn("pattern=viral_teardown", out_add.getvalue())

        # 4. favbrain queue --json
        out_q = io.StringIO()
        with contextlib.redirect_stdout(out_q):
            rc_q = cli_main(["--data-dir", ddir, "queue", "--json"])
        self.assertEqual(rc_q, 0)
        q_data = json.loads(out_q.getvalue())
        self.assertEqual(q_data["counts"]["queued"], 1)
        item_id = q_data["queued_items"][0]["id"]

        # 5. favbrain process --provider mock (hydrates + processes queued item)
        fake_fetch = mock.MagicMock(
            final_url="https://example.org/cli-queued",
            content_type="text/html",
            body=b"<html><head><title>CLI Queued Post</title></head><body><p>First hook line. Second actionable insight.</p></body></html>",
        )
        out_proc = io.StringIO()
        with mock.patch("favbrain.ingest.validate_public_url"):
            with mock.patch("favbrain.ingest.safe_fetch_bytes", return_value=fake_fetch):
                with contextlib.redirect_stdout(out_proc):
                    rc_proc = cli_main(["--data-dir", ddir, "process", "--provider", "mock"])
        self.assertEqual(rc_proc, 0)
        self.assertIn("succeeded=1", out_proc.getvalue())

        # 6. favbrain analyze <id> --pattern extract_wisdom --provider mock
        out_ana = io.StringIO()
        with contextlib.redirect_stdout(out_ana):
            rc_ana = cli_main(["--data-dir", ddir, "analyze", str(item_id), "--pattern", "extract_wisdom", "--provider", "mock"])
        self.assertEqual(rc_ana, 0)
        self.assertIn("pattern=extract_wisdom", out_ana.getvalue())
        updated = self.storage.get_item(item_id)
        assert updated is not None
        self.assertEqual(updated["pattern"], "extract_wisdom")
        self.assertIn("## Core Insights", updated["structured_md"])

        # 7. Invalid pattern rejected cleanly
        err_bad = io.StringIO()
        with contextlib.redirect_stderr(err_bad):
            rc_bad = cli_main(["--data-dir", ddir, "analyze", str(item_id), "--pattern", "../bad"])
        self.assertEqual(rc_bad, 1)

    def test_web_api_and_mcp_pattern_queue_endpoints(self) -> None:
        (self.config.patterns_dir / "team_lens.md").write_text(
            "# Team Lens\nCustom review criteria.\n",
            encoding="utf-8",
        )
        server = create_server(self.storage, host="127.0.0.1", port=0, provider_name="mock")
        port = server.server_address[1]
        base = f"http://127.0.0.1:{port}"
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            # 1. GET /api/patterns
            with urllib.request.urlopen(f"{base}/api/patterns") as resp:
                self.assertEqual(resp.status, 200)
                pats = json.loads(resp.read().decode("utf-8"))["patterns"]
                pat_names = [p["name"] for p in pats]
                self.assertIn("extract_wisdom", pat_names)
                self.assertIn("team_lens", pat_names)

            # 2. POST /api/items with queue=true (fast capture, no fetch)
            with mock.patch("favbrain.ingest.validate_public_url"):
                with mock.patch("favbrain.ingest.safe_fetch_bytes", side_effect=AssertionError("Must not fetch when queue=true")):
                    add_req = urllib.request.Request(
                        f"{base}/api/items",
                        data=json.dumps({
                            "url": "https://example.org/web-queued",
                            "title": "Web Queued Article",
                            "queue": True,
                            "pattern": "extract_wisdom",
                        }).encode("utf-8"),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    with urllib.request.urlopen(add_req) as resp:
                        self.assertEqual(resp.status, 201)
                        add_data = json.loads(resp.read().decode("utf-8"))
                        self.assertTrue(add_data["queued"])
                        item_id = add_data["item"]["id"]
                        self.assertEqual(add_data["item"]["status"], "queued")
                        self.assertEqual(add_data["item"]["pattern"], "extract_wisdom")

            # 3. Invalid pattern returns HTTP 400
            bad_req = urllib.request.Request(
                f"{base}/api/items",
                data=json.dumps({"url": "https://example.org/x", "queue": True, "pattern": "../evil"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(bad_req)
            self.assertEqual(ctx.exception.code, 400)
            ctx.exception.close()

            # 4. GET /api/queue
            with urllib.request.urlopen(f"{base}/api/queue") as resp:
                q_summary = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(q_summary["counts"]["queued"], 1)

            # 5. Mark failed, verify POST /api/queue/process with retry_failed=true recovers it
            self.storage.mark_item_status(item_id, status="failed", error_message="simulated failure")
            fake_fetch = mock.MagicMock(
                final_url="https://example.org/web-queued",
                content_type="text/html",
                body=b"<html><head><title>Web Queued Article</title></head><body><p>Recovered insight line.</p></body></html>",
            )
            proc_req = urllib.request.Request(
                f"{base}/api/queue/process",
                data=json.dumps({"retry_failed": True}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with mock.patch("favbrain.ingest.validate_public_url"):
                with mock.patch("favbrain.ingest.safe_fetch_bytes", return_value=fake_fetch):
                    with urllib.request.urlopen(proc_req) as resp:
                        proc_data = json.loads(resp.read().decode("utf-8"))
                        self.assertEqual(proc_data["succeeded"], 1)
                        self.assertEqual(proc_data["queue"]["ready"], 1)
                        self.assertEqual(proc_data["queue"]["failed"], 0)

            # 6. POST /api/items/<id>/process with pattern override
            reproc_req = urllib.request.Request(
                f"{base}/api/items/{item_id}/process",
                data=json.dumps({"pattern": "viral_teardown"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(reproc_req) as resp:
                reproc = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(reproc["pattern"], "viral_teardown")
                self.assertEqual(reproc["item"]["pattern"], "viral_teardown")

            # 7. UI assets contain pattern & queue controls without inline handlers
            with urllib.request.urlopen(f"{base}/") as resp:
                html = resp.read().decode("utf-8")
                self.assertIn("add-pattern-select", html)
                self.assertIn("queue-url-btn", html)
                self.assertIn("retry-failed-btn", html)
                self.assertIsNone(re.search(r"\son[a-z]+\s*=", html, flags=re.IGNORECASE))
            with urllib.request.urlopen(f"{base}/static/app.js") as resp:
                js = resp.read().decode("utf-8")
                self.assertIn("/api/patterns", js)
                self.assertIn("/api/queue/process", js)
                self.assertIn("createElement(\"option\")", js)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)

        # 8. MCP stdio roundtrip for list_patterns & process_queue (read-only blocked, --allow-write works)
        queued_mcp, _ = self.storage.upsert_item(
            url="https://example.org/mcp-q",
            title="MCP Queue Test",
            raw_text="MCP modular pattern execution test content.",
            status="queued",
            pattern="fact_check",
        )
        ro_storage = Storage(self.config, read_only=True)
        ro_reqs = [
            {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "list_patterns", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "process_queue", "arguments": {}}},
        ]
        ro_in = io.BytesIO(("\n".join(json.dumps(r) for r in ro_reqs) + "\n").encode("utf-8"))
        ro_out = io.BytesIO()
        MCPServer(ro_storage).serve_stdio(stdin=ro_in, stdout=ro_out)
        ro_resps = [json.loads(ln) for ln in ro_out.getvalue().decode("utf-8").splitlines() if ln.strip()]
        pats_mcp = json.loads(ro_resps[0]["result"]["content"][0]["text"])["patterns"]
        self.assertTrue(any(p["name"] == "team_lens" for p in pats_mcp))
        self.assertTrue(ro_resps[1]["result"]["isError"])

        rw_reqs = [
            {"jsonrpc": "2.0", "id": 10, "method": "tools/call", "params": {"name": "process_queue", "arguments": {"limit": 5}}},
        ]
        rw_in = io.BytesIO((json.dumps(rw_reqs[0]) + "\n").encode("utf-8"))
        rw_out = io.BytesIO()
        MCPServer(self.storage, provider_name="mock").serve_stdio(stdin=rw_in, stdout=rw_out)
        rw_resp = json.loads(rw_out.getvalue().decode("utf-8").splitlines()[0])
        rw_payload = json.loads(rw_resp["result"]["content"][0]["text"])
        self.assertEqual(rw_payload["summary"]["succeeded"], 1)
        done_mcp = self.storage.get_item(queued_mcp["id"])
        assert done_mcp is not None
        self.assertEqual(done_mcp["status"], "ready")
        self.assertEqual(done_mcp["pattern"], "fact_check")

    def test_save_failure_marks_failed_and_reclaims_stale_processing_lease(self) -> None:
        item, _ = self.storage.upsert_item(
            url="https://example.org/save-lock-fail",
            title="Save Lock Item",
            raw_text="Simple note for save failure recovery.",
            status="queued",
        )

        with mock.patch.object(
            self.storage,
            "save_ai_results",
            side_effect=sqlite3.OperationalError("database is locked"),
        ):
            with self.assertRaises(sqlite3.OperationalError):
                process_item(self.storage, item["id"], provider_name="mock", auto_distill=False)

        after_fail = self.storage.get_item(item["id"])
        assert after_fail is not None
        self.assertEqual(after_fail["status"], "failed")
        self.assertIn("database is locked", after_fail["last_error"])

        # Simulate a crashed worker leaving status='processing' with an expired lease timestamp
        stale_ts = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        with self.storage.connect() as conn:
            conn.execute(
                "UPDATE items SET status = 'processing', processing_started_at = ?, last_error = '' WHERE id = ?",
                (stale_ts, item["id"]),
            )

        # Fresh lease threshold (2 hours) must NOT reclaim active processing
        self.assertIsNone(
            self.storage.claim_item_for_processing(item["id"], allow_any_status=True, stale_after_sec=7200)
        )

        # Short lease threshold (60s) reclaims zombie 'processing' into 'failed' on queue pass
        res_skip = process_queue(self.storage, provider_name="mock", retry_failed=False, stale_after_sec=60)
        self.assertEqual(res_skip, [])
        reclaimed = self.storage.get_item(item["id"])
        assert reclaimed is not None
        self.assertEqual(reclaimed["status"], "failed")
        self.assertIn("lease expired", reclaimed["last_error"].lower())

        # Direct claim_item_for_processing also reclaims an expired 'processing' row atomically
        with self.storage.connect() as conn:
            conn.execute(
                "UPDATE items SET status = 'processing', processing_started_at = ?, last_error = '' WHERE id = ?",
                (stale_ts, item["id"]),
            )
        results_retry = process_queue(
            self.storage,
            provider_name="mock",
            retry_failed=True,
            auto_distill=False,
            stale_after_sec=60,
        )
        self.assertEqual(len(results_retry), 1)
        recovered = self.storage.get_item(item["id"])
        assert recovered is not None
        self.assertEqual(recovered["status"], "ready")
        self.assertEqual(recovered["last_error"], "")

    def test_processing_stays_active_during_distill_and_reenqueue_does_not_clobber(self) -> None:
        item, _ = self.storage.upsert_item(
            url="https://example.org/distill-lock-test",
            title="AI Agent Workflow Playbook",
            raw_text=("Step-by-step AI agent workflow guide for reliable local execution. " * 6),
            status="queued",
            pattern="default",
        )

        from favbrain import ai_engine

        real_distill = ai_engine.distill_skill
        observed_during_distill: dict[str, object] = {}
        distill_calls = 0

        def spy_distill(storage_arg, item_id_arg, **kwargs):
            nonlocal distill_calls
            distill_calls += 1
            live = storage_arg.get_item(item_id_arg)
            assert live is not None
            observed_during_distill["status_in_distill"] = live["status"]
            # Concurrent retry queue run during distillation must NOT claim or double-export
            concurrent_batch = process_queue(storage_arg, provider_name="mock", retry_failed=True)
            observed_during_distill["concurrent_batch_len"] = len(concurrent_batch)
            # Re-enqueueing same URL mid-processing must NOT reset status to queued or overwrite pattern
            with mock.patch("favbrain.ingest.validate_public_url"):
                re_q = ingest_url(storage_arg, item["url"], enqueue=True, pattern="fact_check")
            observed_during_distill["reenqueue_queued"] = re_q["queued"]
            observed_during_distill["reenqueue_already_processing"] = re_q["already_processing"]
            observed_during_distill["status_after_reenqueue"] = re_q["item"]["status"]
            observed_during_distill["pattern_after_reenqueue"] = re_q["item"]["pattern"]
            return real_distill(storage_arg, item_id_arg, **kwargs)

        with mock.patch("favbrain.ai_engine.distill_skill", side_effect=spy_distill):
            res = process_item(self.storage, item["id"], provider_name="mock", auto_distill=True)

        self.assertEqual(distill_calls, 1)
        self.assertEqual(observed_during_distill["status_in_distill"], "processing")
        self.assertEqual(observed_during_distill["concurrent_batch_len"], 0)
        self.assertFalse(observed_during_distill["reenqueue_queued"])
        self.assertTrue(observed_during_distill["reenqueue_already_processing"])
        self.assertEqual(observed_during_distill["status_after_reenqueue"], "processing")
        self.assertEqual(observed_during_distill["pattern_after_reenqueue"], "default")
        self.assertEqual(res["item"]["status"], "ready")
        self.assertEqual(res["item"]["pattern"], "default")
        self.assertIsNotNone(res["skill"])

    def test_missing_custom_pattern_marks_failed_without_blocking_queue_head(self) -> None:
        pat_file = self.config.patterns_dir / "ephemeral_pat.md"
        pat_file.write_text("# Ephemeral\nTemporary custom pattern.\n", encoding="utf-8")

        item_a, _ = self.storage.upsert_item(
            url="https://example.org/head-missing-pat",
            title="Head Item Missing Pattern",
            raw_text="Body A.",
            status="queued",
            pattern="ephemeral_pat",
        )
        item_b, _ = self.storage.upsert_item(
            url="https://example.org/tail-valid-pat",
            title="Tail Item Valid",
            raw_text="Body B.",
            status="queued",
            pattern="default",
        )
        pat_file.unlink()

        # With limit=1, missing pattern at queue head must fail cleanly and never block next limit=1 run
        res1 = process_queue(self.storage, provider_name="mock", limit=1, auto_distill=False)
        self.assertEqual(len(res1), 1)
        failed_a = self.storage.get_item(item_a["id"])
        assert failed_a is not None
        self.assertEqual(failed_a["status"], "failed")
        self.assertIn("ephemeral_pat", failed_a["last_error"])

        res2 = process_queue(self.storage, provider_name="mock", limit=1, auto_distill=False)
        self.assertEqual(len(res2), 1)
        ready_b = self.storage.get_item(item_b["id"])
        assert ready_b is not None
        self.assertEqual(ready_b["status"], "ready")

    def test_concurrent_multiprocess_legacy_migration_is_idempotent(self) -> None:
        legacy_cfg = AppConfig(data_dir=self.tmp_path / "mp_legacy")
        legacy_cfg.ensure_dirs()
        conn = sqlite3.connect(str(legacy_cfg.db_path))
        conn.executescript(
            """
            CREATE TABLE folders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                slug TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                icon TEXT NOT NULL DEFAULT '📁',
                is_default INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );
            CREATE TABLE items (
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
                status TEXT NOT NULL DEFAULT 'pending',
                content_route TEXT NOT NULL DEFAULT 'standard',
                structured_md TEXT NOT NULL DEFAULT '',
                fact_check_md TEXT NOT NULL DEFAULT '',
                deconstruct_md TEXT NOT NULL DEFAULT '',
                deconstruct_status TEXT NOT NULL DEFAULT 'pending',
                source_meta_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE VIRTUAL TABLE items_fts USING fts5(
                title, author, summary, raw_text, structured_md, fact_check_md, deconstruct_md,
                content='items', content_rowid='id', tokenize='unicode61'
            );
            CREATE TRIGGER items_ai AFTER INSERT ON items BEGIN
                INSERT INTO items_fts(rowid, title, author, summary, raw_text, structured_md, fact_check_md, deconstruct_md)
                VALUES (new.id, new.title, new.author, new.summary, new.raw_text, new.structured_md, new.fact_check_md, new.deconstruct_md);
            END;
            CREATE TABLE skills (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_id INTEGER REFERENCES items(id) ON DELETE SET NULL,
                slug TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                markdown TEXT NOT NULL,
                export_path TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            INSERT INTO items (url, canonical_url, title, raw_text, status, source_meta_json, created_at, updated_at)
            VALUES ('https://example.org/mp-old', 'https://example.org/mp-old', 'MP Legacy Item', 'mp_fts_marker text', 'pending', '{}', '2026-01-01T00:00:00+00:00', '2026-01-01T00:00:00+00:00');
            """
        )
        conn.commit()
        conn.close()

        script = (
            "import sys; "
            "from pathlib import Path; "
            "from favbrain.config import AppConfig; "
            "from favbrain.storage import Storage; "
            "st = Storage(AppConfig(data_dir=Path(sys.argv[1]))); "
            "assert len(st.list_items()) == 1"
        )
        env = {**os.environ, "PYTHONPATH": str(REPO_ROOT)}
        procs = [
            subprocess.Popen(
                [sys.executable, "-c", script, str(legacy_cfg.data_dir)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=env,
            )
            for _ in range(8)
        ]
        outputs = [p.communicate(timeout=30) for p in procs]
        for idx, (proc, (out, err)) in enumerate(zip(procs, outputs)):
            self.assertEqual(proc.returncode, 0, f"Worker {idx} failed ({proc.returncode}): stdout={out!r} stderr={err!r}")

        migrated = Storage(legacy_cfg)
        items = migrated.list_items(query="mp_fts_marker")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["status"], "queued")
        self.assertEqual(items[0]["pattern"], "default")
        self.assertEqual(items[0]["processing_started_at"], "")

    def test_unified_limit_validation_across_storage_http_mcp_cli(self) -> None:
        # 1. Storage boundary rejection
        for bad_limit in (0, -1, 201):
            with self.assertRaises(ValueError):
                self.storage.list_items(limit=bad_limit)
            with self.assertRaises(ValueError):
                self.storage.list_queue_items(limit=bad_limit)
            with self.assertRaises(ValueError):
                self.storage.get_queue_summary(limit=bad_limit)
            with self.assertRaises(ValueError):
                self.storage.list_skills(limit=bad_limit)

        # 2. CLI rejects invalid --limit with exit code 2
        ddir = str(self.config.data_dir)
        for cmd in (
            ["--data-dir", ddir, "queue", "--limit", "0"],
            ["--data-dir", ddir, "process", "--limit", "0"],
            ["--data-dir", ddir, "search", "SQLite", "--limit", "-1"],
        ):
            err_buf = io.StringIO()
            with contextlib.redirect_stderr(err_buf):
                rc = cli_main(cmd)
            self.assertEqual(rc, 2, f"Expected exit code 2 for {cmd}, got {rc}")

        # 3. MCP rejects limit=0 and out-of-range limits with isError=True
        mcp_reqs = [
            {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "search_stashes", "arguments": {"query": "a", "limit": 0}}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "process_queue", "arguments": {"limit": 0}}},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "process_queue", "arguments": {"limit": 999}}},
        ]
        mcp_in = io.BytesIO(("\n".join(json.dumps(r) for r in mcp_reqs) + "\n").encode("utf-8"))
        mcp_out = io.BytesIO()
        MCPServer(self.storage, provider_name="mock").serve_stdio(stdin=mcp_in, stdout=mcp_out)
        mcp_resps = [json.loads(ln) for ln in mcp_out.getvalue().decode("utf-8").splitlines() if ln.strip()]
        self.assertEqual(len(mcp_resps), 3)
        for resp in mcp_resps:
            self.assertTrue(resp["result"]["isError"], f"Expected isError=True for {resp}")

        # 4. HTTP GET and POST endpoints reject limit=0 / non-integer / negative with HTTP 400
        server = create_server(self.storage, host="127.0.0.1", port=0, provider_name="mock")
        port = server.server_address[1]
        base = f"http://127.0.0.1:{port}"
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            for ep in (
                "/api/queue?limit=0",
                "/api/queue?limit=abc",
                "/api/items?limit=0",
                "/api/items?limit=-5",
                "/api/skills?limit=0",
                "/api/search?q=test&limit=0",
            ):
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(f"{base}{ep}")
                self.assertEqual(ctx.exception.code, 400, f"Expected 400 for GET {ep}")
                ctx.exception.close()

            for ep, payload in (
                ("/api/queue/process", {"limit": 0}),
                ("/api/process", {"limit": -2}),
                ("/api/queue/process", {"limit": "invalid"}),
            ):
                req = urllib.request.Request(
                    f"{base}{ep}",
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(req)
                self.assertEqual(ctx.exception.code, 400, f"Expected 400 for POST {ep} {payload}")
                ctx.exception.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)

    def test_fencing_token_blocks_stale_worker_overwrite_and_heartbeat_keeps_active_lease(self) -> None:
        # Part A: Blocked worker 1 wakes after lease expiry (>600s) and takeover by worker 2;
        # worker 1's claim_token must fence off DB saves, status updates, hydration, and SKILL.md export.
        long_workflow_text = (
            "Step-by-step reproducible AI workflow checklist for agent automation, evaluation harness, "
            "prompt debugging, deployment verification, monitoring alerts, rollback recovery, and caching. "
            * 4
        )
        item, _ = self.storage.upsert_item(
            url="https://example.com/fencing-race",
            platform="web",
            title="Fencing Token Workflow Guide",
            raw_text=long_workflow_text,
            status="queued",
            pattern="extract_wisdom",
        )
        item_id = item["id"]

        entered = threading.Event()
        release = threading.Event()
        worker1_exc: list[BaseException] = []

        class BlockingProvider:
            name = "blocking-mock"

            def generate(self, system_prompt: str, user_prompt: str, *, temperature: float = 0.2) -> str:
                entered.set()
                release.wait(timeout=5)
                return "## Stale Output\n\n- Old extract_wisdom result from frozen worker"

        t1 = threading.Thread(
            target=lambda: self._capture_exc(
                worker1_exc,
                process_item,
                self.storage,
                item_id,
                provider=BlockingProvider(),
                pattern="extract_wisdom",
                from_queue=True,
                stale_after_sec=600.0,
                heartbeat_interval_sec=0.0,
            ),
            daemon=True,
        )
        t1.start()
        self.assertTrue(entered.wait(timeout=3), "Worker 1 did not enter BlockingProvider.generate")

        inflight = self.storage.get_item(item_id)
        self.assertIsNotNone(inflight)
        self.assertEqual(inflight["status"], "processing")
        stale_token = inflight["claim_token"]
        self.assertTrue(stale_token)
        self.assertTrue(self.storage.verify_claim_token(item_id, stale_token))

        # Simulate Worker 1 stalling for 601 seconds beyond default 600s lease
        expired_iso = (datetime.now(timezone.utc) - timedelta(seconds=601)).strftime("%Y-%m-%dT%H:%M:%S.%f+00:00")
        with self.storage.connect() as conn:
            conn.execute(
                "UPDATE items SET processing_started_at = ?, updated_at = ? WHERE id = ?",
                (expired_iso, expired_iso, item_id),
            )

        # Worker 2 takes over directly (or after queue reclaim) with fact_check pattern and succeeds + exports SKILL.md
        res2 = process_item(
            self.storage,
            item_id,
            provider_name="mock",
            pattern="fact_check",
            from_queue=True,
            stale_after_sec=600.0,
        )
        self.assertFalse(res2.get("skipped"))
        after_w2 = self.storage.get_item(item_id)
        self.assertEqual(after_w2["status"], "ready")
        self.assertEqual(after_w2["pattern"], "fact_check")
        self.assertEqual(after_w2["claim_token"], "")
        self.assertIsNotNone(res2["skill"])
        skill_path = Path(res2["skill"]["export_path"])
        self.assertTrue(skill_path.is_file())
        skill_md_before = skill_path.read_text(encoding="utf-8")

        # Direct low-level fencing checks while/after Worker 2 holds or completes lease
        with self.assertRaises(StaleClaimError):
            self.storage.save_skill(
                item_id=item_id,
                slug=res2["skill"]["slug"],
                name="clobbered",
                description="should fail",
                markdown="---\nname: clobbered\ndescription: bad\n---\nclobbered\n",
                expected_claim_token=stale_token,
            )
        with self.assertRaises(StaleClaimError):
            self.storage.save_ai_results(
                item_id,
                content_route="standard",
                summary="stale summary",
                structured_md="stale md",
                fact_check_md="",
                deconstruct_md="",
                deconstruct_status="done",
                expected_claim_token=stale_token,
            )
        with self.assertRaises(StaleClaimError):
            self.storage.mark_item_status(
                item_id,
                status="failed",
                error_message="stale failure",
                expected_claim_token=stale_token,
            )
        self.assertFalse(self.storage.renew_processing_lease(item_id, claim_token=stale_token))

        # Wake frozen Worker 1: it must fail with StaleClaimError and never overwrite DB or SKILL.md
        release.set()
        t1.join(timeout=5)
        self.assertEqual(len(worker1_exc), 1)
        self.assertIsInstance(worker1_exc[0], StaleClaimError)

        final_item = self.storage.get_item(item_id)
        self.assertEqual(final_item["status"], "ready")
        self.assertEqual(final_item["pattern"], "fact_check")
        self.assertEqual(final_item["structured_md"], after_w2["structured_md"])
        self.assertEqual(skill_path.read_text(encoding="utf-8"), skill_md_before)

        # Also verify hydrate_queued_item refuses hydration if claim_token is stale
        needs_fetch_item, _ = self.storage.upsert_item(
            url="https://example.com/hydrate-fence",
            platform="web",
            title="Queued",
            source_meta={"needs_fetch": True},
            status="queued",
            reset_status=True,
        )
        with mock.patch("favbrain.ingest.safe_fetch_bytes") as mock_fetch:
            with self.assertRaises(StaleClaimError):
                hydrate_queued_item(self.storage, needs_fetch_item, claim_token="deadbeef" * 4)
            mock_fetch.assert_not_called()

        # Part B: Healthy long task with active heartbeat keeps lease alive past stale_after_sec
        slow_item, _ = self.storage.upsert_item(
            url="https://example.com/active-heartbeat",
            platform="web",
            title="Long Active Task",
            raw_text="Active worker step 1 validation.",
            status="queued",
        )
        hb_entered = threading.Event()
        hb_done: list[dict] = []

        class SlowHealthyProvider:
            name = "slow-healthy"

            def generate(self, system_prompt: str, user_prompt: str, *, temperature: float = 0.2) -> str:
                hb_entered.set()
                time.sleep(0.45)
                return "## Healthy Result\n\n- Completed cleanly with active lease renewal."

        t_hb = threading.Thread(
            target=lambda: hb_done.append(
                process_item(
                    self.storage,
                    slow_item["id"],
                    provider=SlowHealthyProvider(),
                    from_queue=True,
                    auto_distill=False,
                    stale_after_sec=0.25,
                    heartbeat_interval_sec=0.06,
                )
            ),
            daemon=True,
        )
        t_hb.start()
        self.assertTrue(hb_entered.wait(timeout=3))
        # Wait past stale_after_sec (0.25s) while heartbeat is actively renewing every 0.06s
        time.sleep(0.32)
        self.assertEqual(self.storage.reclaim_stale_processing(stale_after_sec=0.25), 0)
        self.assertIsNone(
            self.storage.claim_item_for_processing(
                slow_item["id"],
                allowed_statuses=("queued", "failed"),
                stale_after_sec=0.25,
            )
        )
        t_hb.join(timeout=5)
        self.assertEqual(len(hb_done), 1)
        self.assertEqual(hb_done[0]["item"]["status"], "ready")
        self.assertEqual(self.storage.get_item(slow_item["id"])["claim_token"], "")

    @staticmethod
    def _capture_exc(bucket: list[BaseException], fn, *args, **kwargs) -> None:
        try:
            fn(*args, **kwargs)
        except BaseException as exc:
            bucket.append(exc)

    def test_retry_failed_prioritizes_queued_and_rotates_failed_fairly(self) -> None:
        # Two older items fail on missing custom patterns; a third healthy item is queued later.
        fail_1, _ = self.storage.upsert_item(
            url="https://example.com/missing-1",
            platform="web",
            title="Missing Pattern 1",
            raw_text="Body 1",
            status="queued",
            pattern="missing_pat_1",
        )
        fail_2, _ = self.storage.upsert_item(
            url="https://example.com/missing-2",
            platform="web",
            title="Missing Pattern 2",
            raw_text="Body 2",
            status="queued",
            pattern="missing_pat_2",
        )
        # Seed both into failed state in order fail_1 -> fail_2
        process_queue(self.storage, provider_name="mock", limit=10)
        self.assertEqual(self.storage.get_item(fail_1["id"])["status"], "failed")
        self.assertEqual(self.storage.get_item(fail_2["id"])["status"], "failed")

        # Now add a newer healthy queued item
        healthy_q, _ = self.storage.upsert_item(
            url="https://example.com/healthy-queued",
            platform="web",
            title="Healthy Queued Item",
            raw_text="Actionable workflow insight for developers.",
            status="queued",
            pattern="default",
        )

        # Round 1: --retry-failed --limit 1 must prioritize queued over earlier failed items!
        r1 = process_queue(self.storage, provider_name="mock", limit=1, retry_failed=True, auto_distill=False)
        self.assertEqual(len(r1), 1)
        self.assertEqual(r1[0]["item"]["id"], healthy_q["id"])
        self.assertEqual(r1[0]["item"]["status"], "ready")

        # Round 2: next --retry-failed --limit 1 picks oldest updated failed item (fail_1), which re-fails to tail
        r2 = process_queue(self.storage, provider_name="mock", limit=1, retry_failed=True, auto_distill=False)
        self.assertEqual(len(r2), 1)
        self.assertEqual(r2[0]["item"]["id"], fail_1["id"])
        self.assertEqual(self.storage.get_item(fail_1["id"])["status"], "failed")

        # Round 3: next --retry-failed --limit 1 rotates fairly to fail_2 instead of starving on fail_1!
        r3 = process_queue(self.storage, provider_name="mock", limit=1, retry_failed=True, auto_distill=False)
        self.assertEqual(len(r3), 1)
        self.assertEqual(r3[0]["item"]["id"], fail_2["id"])
        self.assertEqual(self.storage.get_item(fail_2["id"])["status"], "failed")

        # Round 4: materialize missing_pat_1 and confirm rotation wraps cleanly back to fail_1 and succeeds
        (self.config.patterns_dir / "missing_pat_1.md").write_text(
            "# Fixed Pattern 1\nExtract key insights.\n",
            encoding="utf-8",
        )
        r4 = process_queue(self.storage, provider_name="mock", limit=1, retry_failed=True, auto_distill=False)
        self.assertEqual(len(r4), 1)
        self.assertEqual(r4[0]["item"]["id"], fail_1["id"])
        self.assertEqual(r4[0]["item"]["status"], "ready")

    def test_item_id_with_invalid_limit_rejected_in_cli_and_mcp(self) -> None:
        item, _ = self.storage.upsert_item(
            url="https://example.com/item-limit-check",
            platform="web",
            title="Item Limit Check",
            raw_text="Ensure --item-id never bypasses --limit validation.",
            status="queued",
        )
        item_id = item["id"]

        for bad_limit in ("0", "-1", "201"):
            err_buf = io.StringIO()
            with contextlib.redirect_stderr(err_buf):
                rc = cli_main([
                    "--data-dir", str(self.config.data_dir),
                    "process", "--item-id", str(item_id), "--limit", bad_limit, "--provider", "mock",
                ])
            self.assertEqual(rc, 2, f"Expected CLI exit code 2 for --item-id with --limit={bad_limit}")
            self.assertEqual(self.storage.get_item(item_id)["status"], "queued")

        mcp_reqs = [
            {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "process_queue", "arguments": {"item_id": item_id, "limit": 0}}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "process_queue", "arguments": {"item_id": item_id, "limit": -3}}},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "process_queue", "arguments": {"item_id": item_id, "limit": 99}}},
        ]
        mcp_in = io.BytesIO(("\n".join(json.dumps(r) for r in mcp_reqs) + "\n").encode("utf-8"))
        mcp_out = io.BytesIO()
        MCPServer(self.storage, provider_name="mock").serve_stdio(stdin=mcp_in, stdout=mcp_out)
        mcp_resps = [json.loads(ln) for ln in mcp_out.getvalue().decode("utf-8").splitlines() if ln.strip()]
        self.assertEqual(len(mcp_resps), 3)
        for resp in mcp_resps:
            self.assertTrue(resp["result"].get("isError"), f"Expected isError=True for {resp}")
        self.assertEqual(self.storage.get_item(item_id)["status"], "queued")

        # Valid limit=1 with item_id succeeds via MCP too
        mcp_ok_in = io.BytesIO(
            (
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": 4,
                        "method": "tools/call",
                        "params": {"name": "process_queue", "arguments": {"item_id": item_id, "limit": 1}},
                    }
                )
                + "\n"
            ).encode("utf-8")
        )
        mcp_ok_out = io.BytesIO()
        MCPServer(self.storage, provider_name="mock").serve_stdio(stdin=mcp_ok_in, stdout=mcp_ok_out)
        ok_resp = json.loads(mcp_ok_out.getvalue().decode("utf-8").splitlines()[0])
        self.assertFalse(ok_resp["result"].get("isError"), f"Expected MCP success for limit=1: {ok_resp}")
        self.assertEqual(self.storage.get_item(item_id)["status"], "ready")

        # Re-queue and verify CLI valid limit=1 with --item-id succeeds
        self.storage.mark_item_status(item_id, status="queued")
        out_buf = io.StringIO()
        with contextlib.redirect_stdout(out_buf):
            rc_ok = cli_main([
                "--data-dir", str(self.config.data_dir),
                "process", "--item-id", str(item_id), "--limit", "1", "--provider", "mock", "--no-auto-distill",
            ])
        self.assertEqual(rc_ok, 0)
        self.assertEqual(self.storage.get_item(item_id)["status"], "ready")

    def test_frontend_already_processing_handling_and_api_flag(self) -> None:
        app_js_path = REPO_ROOT / "favbrain" / "web" / "app.js"
        app_js = app_js_path.read_text(encoding="utf-8")
        self.assertIn('"toast.alreadyProcessing"', app_js)
        self.assertIn("条目正在处理中（未重复入队）", app_js)
        self.assertIn("resp?.already_processing", app_js)

        node_bin = shutil.which("node")
        if node_bin:
            js_harness = r"""
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");

const src = fs.readFileSync(process.env.APP_JS_PATH, "utf8");
const i18nMatch = src.match(/const I18N = \{[\s\S]*?\n\};/);
assert(i18nMatch, "Could not locate I18N object in app.js");
const btnMatch = src.match(/\$\("queue-url-btn"\)\.onclick = async \(\) => \{[\s\S]*?\n  \};/);
assert(btnMatch, "Could not locate queue-url-btn handler in app.js");

async function runScenario(apiPayload, lang) {
  const elements = {
    "add-url-input": { value: "https://example.com/in-flight" },
    "add-pattern-select": { value: "extract_wisdom" },
    "queue-url-btn": { disabled: false, onclick: null },
  };
  const toasts = [];
  let reloaded = 0;
  const ctx = {
    currentLang: lang,
    localStorage: { getItem: () => null, setItem: () => {} },
    document: { documentElement: { setAttribute: () => {} } },
    $: (id) => elements[id],
    api: async () => apiPayload,
    showToast: (msg) => toasts.push(msg),
    loadOverview: async () => { reloaded += 1; },
    loadItems: async () => { reloaded += 1; },
    Promise,
  };
  vm.createContext(ctx);
  vm.runInContext(
    i18nMatch[0].replace(/^const I18N\b/, "var I18N") + "\n" +
    'function t(key, vars = {}) { const table = I18N[currentLang] || I18N.en; let txt = table[key] ?? I18N.en[key] ?? key; return String(txt).replace(/\\{(\\w+)\\}/g, (_, k) => String(vars[k] ?? "")); }\n' +
    btnMatch[0],
    ctx
  );
  await elements["queue-url-btn"].onclick();
  return { elements, toasts, reloaded, I18N: ctx.I18N };
}

(async () => {
  const s1 = await runScenario({ already_processing: true, queued: false, item: { status: "processing" } }, "zh");
  assert.strictEqual(s1.toasts[0], s1.I18N.zh["toast.alreadyProcessing"]);
  assert.notStrictEqual(s1.toasts[0], "已秒收入队（extract_wisdom）！");
  assert.strictEqual(s1.elements["add-url-input"].value, "https://example.com/in-flight");
  assert.strictEqual(s1.elements["queue-url-btn"].disabled, false);

  const s2 = await runScenario({ already_processing: true, queued: false, item: { status: "processing" } }, "en");
  assert.strictEqual(s2.toasts[0], s2.I18N.en["toast.alreadyProcessing"]);

  const s3 = await runScenario({ already_processing: false, queued: true, item: { status: "queued" } }, "zh");
  assert.strictEqual(s3.toasts[0], "已秒收入队（extract_wisdom）！");
  assert.strictEqual(s3.elements["add-url-input"].value, "");
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
"""
            proc = subprocess.run(
                [node_bin, "-e", js_harness],
                env={**os.environ, "APP_JS_PATH": str(app_js_path)},
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, f"Node frontend test failed:\n{proc.stderr}\n{proc.stdout}")

    def test_stale_worker_blocked_in_transcription_cannot_overwrite_transcript_or_updated_at(self) -> None:
        item, _ = self.storage.upsert_item(
            url="https://example.com/podcast-stale-transcribe",
            platform="podcast_rss",
            title="Podcast Transcription Fence Test",
            raw_text="Episode notes placeholder for AI processing.",
            audio_url="https://cdn.example.org/episode.mp3",
            status="queued",
            pattern="default",
        )
        item_id = item["id"]

        entered = threading.Event()
        release = threading.Event()
        worker1_exc: list[BaseException] = []
        chunk_calls = {"count": 0}
        chunk_lock = threading.Lock()

        def fake_download(url: str, dest: Path) -> None:
            dest.write_bytes(b"ID3-dummy-audio")

        def fake_split(media_path: Path, out_dir: Path, chunk_sec: int = 120) -> list[Path]:
            chunk_path = out_dir / "chunk_000.wav"
            chunk_path.write_bytes(b"RIFF-dummy-wav")
            return [chunk_path]

        def fake_transcribe_chunk(chunk_path: Path, backend: str, offset_sec: float) -> list[str]:
            with chunk_lock:
                chunk_calls["count"] += 1
                call_idx = chunk_calls["count"]
            if call_idx == 1:
                entered.set()
                release.wait(timeout=5)
                return ["- `[00:00]` OLD_TRANSCRIPT from stale worker"]
            return ["- `[00:00]` NEW_TRANSCRIPT from takeover worker"]

        with (
            mock.patch("favbrain.ai_engine.detect_local_asr_backend", return_value="faster-whisper"),
            mock.patch("favbrain.transcribe.detect_local_asr_backend", return_value="faster-whisper"),
            mock.patch("favbrain.transcribe._stream_download_media", side_effect=fake_download),
            mock.patch("favbrain.transcribe._probe_duration_sec", return_value=12.0),
            mock.patch("favbrain.transcribe._split_to_wav_chunks", side_effect=fake_split),
            mock.patch("favbrain.transcribe._transcribe_wav_chunk", side_effect=fake_transcribe_chunk),
        ):
            t1 = threading.Thread(
                target=lambda: self._capture_exc(
                    worker1_exc,
                    process_item,
                    self.storage,
                    item_id,
                    provider_name="mock",
                    auto_distill=False,
                    from_queue=True,
                    stale_after_sec=600.0,
                    heartbeat_interval_sec=0.0,
                ),
                daemon=True,
            )
            t1.start()
            self.assertTrue(entered.wait(timeout=3), "Worker 1 did not reach _transcribe_wav_chunk")

            inflight = self.storage.get_item(item_id)
            self.assertIsNotNone(inflight)
            self.assertEqual(inflight["status"], "processing")
            stale_token = inflight["claim_token"]
            self.assertTrue(stale_token)

            # Backdate Worker 1 lease by 601 seconds and run takeover Worker 2
            expired_iso = (datetime.now(timezone.utc) - timedelta(seconds=601)).strftime(
                "%Y-%m-%dT%H:%M:%S.%f+00:00"
            )
            with self.storage.connect() as conn:
                conn.execute(
                    "UPDATE items SET processing_started_at = ?, updated_at = ? WHERE id = ?",
                    (expired_iso, expired_iso, item_id),
                )

            res2 = process_item(
                self.storage,
                item_id,
                provider_name="mock",
                auto_distill=False,
                from_queue=True,
                stale_after_sec=600.0,
            )
            self.assertFalse(res2.get("skipped"))
            after_w2 = self.storage.get_item(item_id)
            self.assertEqual(after_w2["status"], "ready")
            self.assertEqual(after_w2["claim_token"], "")
            updated_at_after_w2 = after_w2["updated_at"]
            transcript_rel = f"{item_id}.md.gz"
            self.assertIn("NEW_TRANSCRIPT", self.storage.read_transcript(transcript_rel))

            # Release stale Worker 1 from _transcribe_wav_chunk: must abort with StaleClaimError
            release.set()
            t1.join(timeout=5)
            self.assertEqual(len(worker1_exc), 1)
            self.assertIsInstance(worker1_exc[0], StaleClaimError)

            final_item = self.storage.get_item(item_id)
            self.assertEqual(final_item["status"], "ready")
            self.assertEqual(final_item["updated_at"], updated_at_after_w2)
            archive_text = self.storage.read_transcript(transcript_rel)
            self.assertIn("NEW_TRANSCRIPT", archive_text)
            self.assertNotIn("OLD_TRANSCRIPT", archive_text)
            self.assertEqual(
                sorted(p.name for p in self.config.transcripts_dir.iterdir()),
                [transcript_rel],
            )

        # Also verify direct subtitle path and ingest_url audio path refuse stale tokens cleanly (never swallowed)
        with self.assertRaises(StaleClaimError):
            transcribe_media_to_archive(
                self.storage,
                item_id,
                title="Stale Subtitle",
                subtitle_text="00:00:01.000 --> 00:00:02.000\nOLD_SUBTITLE\n",
                expected_claim_token=stale_token,
            )
        with self.assertRaises(StaleClaimError):
            self.storage.save_transcript(
                item_id,
                "# OLD_TRANSCRIPT\n",
                expected_claim_token="",
            )

        podcast_html = (
            '<html><head><title>Podcast Episode</title>'
            '<meta property="og:audio" content="https://cdn.example.org/episode.mp3" /></head>'
            "<body><p>Show notes</p></body></html>"
        )
        fake_fetch = mock.MagicMock(
            final_url="https://example.com/podcast-stale-transcribe",
            content_type="text/html",
            body=podcast_html.encode("utf-8"),
        )
        with (
            mock.patch("favbrain.ingest.validate_public_url"),
            mock.patch("favbrain.ingest.safe_fetch_bytes", return_value=fake_fetch),
        ):
            with self.assertRaises(StaleClaimError):
                ingest_url(
                    self.storage,
                    "https://example.com/podcast-stale-transcribe",
                    fetch_network=True,
                    expected_claim_token=stale_token,
                )

        # Confirm archive, updated_at, and directory still have zero stale mutations or temp files
        after_all = self.storage.get_item(item_id)
        self.assertEqual(after_all["updated_at"], updated_at_after_w2)
        self.assertIn("NEW_TRANSCRIPT", self.storage.read_transcript(transcript_rel))
        self.assertNotIn("OLD_SUBTITLE", self.storage.read_transcript(transcript_rel))
        self.assertEqual(
            sorted(p.name for p in self.config.transcripts_dir.iterdir()),
            [transcript_rel],
        )


if __name__ == "__main__":
    unittest.main()
