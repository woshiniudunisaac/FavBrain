"""Tests for 4-in-1 AI mock pipeline, smart content routing, and SKILL.md export."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from favbrain.ai_engine import classify_route, distill_skill, process_item
from favbrain.cli import build_parser
from favbrain.config import AppConfig
from favbrain.providers import MockHeuristicProvider, OpenAICompatibleProvider, resolve_provider
from favbrain.storage import Storage


class TestAIPipeline(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)
        self.storage = Storage(AppConfig(data_dir=self.tmp_path / "data"))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_smart_routing_and_4_in_1_outputs(self) -> None:
        # 1. Long podcast -> podcast_long route, verbatim structured, skipped deconstruct
        pod, _ = self.storage.upsert_item(
            url="https://www.xiaoyuzhoufm.com/episode/ep1",
            platform="xiaoyuzhou",
            title="Long Engineering Podcast",
            author="Host A",
            duration_sec=3600,
            raw_text="- `[00:00]` Intro to local-first architecture.\n\n- `[15:00]` SQLite WAL benchmarks show 10ms latency.",
        )
        self.assertEqual(classify_route(pod), "podcast_long")
        res_pod = process_item(self.storage, pod["id"], provider_name="mock")
        self.assertEqual(res_pod["route"], "podcast_long")
        self.assertIn("## Verbatim Preserved Sections", res_pod["item"]["structured_md"])
        self.assertEqual(res_pod["item"]["deconstruct_status"], "skipped")

        # 2. GitHub repo -> repo route, README digest, skipped deconstruct
        repo, _ = self.storage.upsert_item(
            url="https://github.com/org/cool-cli",
            platform="github",
            title="org/cool-cli",
            raw_text="A fast Rust CLI for local indexing and search.",
        )
        self.assertEqual(classify_route(repo), "repo")
        res_repo = process_item(self.storage, repo["id"], provider_name="mock", auto_distill=False)
        self.assertEqual(res_repo["route"], "repo")
        self.assertIn("## README Digest", res_repo["item"]["structured_md"])
        self.assertEqual(res_repo["item"]["deconstruct_status"], "skipped")

        # 3. Standard article with sponsor signal -> standard route, done deconstruct, hidden-ad flag
        art, _ = self.storage.upsert_item(
            url="https://example.org/workflow-article",
            platform="web",
            title="AI Agent Workflow Checklist",
            raw_text=(
                "Follow this 3-step AI agent workflow guide to cut bugs by 50%. "
                "I think deterministic checks beat long prompts. "
                "Use code SAVE20 for a sponsored discount code on our partner tool."
            ),
        )
        self.assertEqual(classify_route(art), "standard")
        res_art = process_item(self.storage, art["id"], provider_name="mock", auto_distill=False)
        self.assertEqual(res_art["item"]["deconstruct_status"], "done")
        self.assertIn("Opening Hook Mechanics", res_art["item"]["deconstruct_md"])
        self.assertIn("Promotional Signals Detected", res_art["item"]["fact_check_md"])

    def test_distill_skill_generates_valid_skill_md_and_exports_file(self) -> None:
        item, _ = self.storage.upsert_item(
            url="https://example.org/testing-playbook",
            platform="web",
            title="ProofLoop Verification Playbook",
            raw_text="Always run automated unit tests before claiming a fix is complete. Check edge cases and logs.",
        )
        skill = distill_skill(self.storage, item["id"], provider_name="mock")
        self.assertTrue(skill["markdown"].startswith("---\nname: "))
        self.assertIn("description:", skill["markdown"])
        self.assertIn("## Step-by-Step Workflow", skill["markdown"])
        export_path = Path(skill["export_path"])
        self.assertTrue(export_path.is_file())
        self.assertEqual(export_path.name, "SKILL.md")
        self.assertEqual(export_path.read_text(encoding="utf-8"), skill["markdown"])

    def test_cli_provider_default_respects_env_var(self) -> None:
        parser = build_parser()
        args = parser.parse_args(["process"])
        self.assertIsNone(args.provider)

        env = {"FAVBRAIN_PROVIDER": "mock", "OPENAI_API_KEY": "sk-dummy-key"}
        with mock.patch.dict(os.environ, env, clear=True):
            # Default CLI (None) must honor FAVBRAIN_PROVIDER=mock rather than picking OpenAI
            prov = resolve_provider(args.provider)
            self.assertIsInstance(prov, MockHeuristicProvider)
            # Explicit CLI flag overrides FAVBRAIN_PROVIDER
            explicit_args = parser.parse_args(["process", "--provider", "openai"])
            prov2 = resolve_provider(explicit_args.provider)
            self.assertIsInstance(prov2, OpenAICompatibleProvider)

    def test_failed_distillation_marks_partial_not_processed(self) -> None:
        item, _ = self.storage.upsert_item(
            url="https://example.org/partial-fail",
            platform="web",
            title="AI Agent Workflow Guide",
            raw_text=("Step-by-step workflow checklist for reliable local AI agents. " * 10),
        )
        with mock.patch("favbrain.ai_engine.distill_skill", side_effect=RuntimeError("disk full")):
            res = process_item(self.storage, item["id"], provider_name="mock", auto_distill=True)

        self.assertEqual(res["item"]["status"], "partial")
        self.assertIn("disk full", res["error"])
        meta = json.loads(res["item"]["source_meta_json"])
        self.assertIn("disk full", meta.get("last_error", ""))

    def test_cli_process_partial_returns_nonzero_and_accurate_batch_counts(self) -> None:
        import contextlib
        import io
        from favbrain.cli import main as cli_main

        # Item 1: eligible for auto-distill (will fail distill -> partial)
        item1, _ = self.storage.upsert_item(
            url="https://example.org/batch-partial",
            platform="web",
            title="AI Workflow Checklist",
            raw_text=("Step-by-step AI agent workflow guide for reliable automation. " * 10),
        )
        # Item 2: short non-workflow note (auto-distill not triggered -> processed)
        self.storage.upsert_item(
            url="https://example.org/batch-ok",
            platform="web",
            title="Short Note",
            raw_text="Brief observation about typography.",
        )

        # Single-item CLI process must return exit code 1 when partial
        out1, err1 = io.StringIO(), io.StringIO()
        with mock.patch("favbrain.ai_engine.distill_skill", side_effect=RuntimeError("export denied")):
            with contextlib.redirect_stdout(out1), contextlib.redirect_stderr(err1):
                rc1 = cli_main(["--data-dir", str(self.storage.config.data_dir), "process", "--item-id", str(item1["id"]), "--provider", "mock"])
        self.assertEqual(rc1, 1)
        self.assertIn("status=partial", err1.getvalue())

        # Reset item1 back to pending and run batch process -> 1 succeeded, 1 partial, exit code 1
        self.storage.mark_item_status(item1["id"], status="pending", error_message="")
        out2, err2 = io.StringIO(), io.StringIO()
        with mock.patch("favbrain.ai_engine.distill_skill", side_effect=RuntimeError("export denied")):
            with contextlib.redirect_stdout(out2), contextlib.redirect_stderr(err2):
                rc2 = cli_main(["--data-dir", str(self.storage.config.data_dir), "process", "--provider", "mock"])
        self.assertEqual(rc2, 1)
        self.assertIn("succeeded=1, partial=1, failed=0", out2.getvalue())

    def test_local_cli_provider_passes_utf8_encoding_to_subprocess(self) -> None:
        import subprocess
        from favbrain.providers import LocalCLIProvider

        captured: dict[str, object] = {}

        def fake_run(cmd, **kwargs):
            captured["cmd"] = cmd
            captured.update(kwargs)
            return subprocess.CompletedProcess(cmd, 0, stdout="处理完成", stderr="")

        with mock.patch("favbrain.providers.subprocess.run", side_effect=fake_run):
            out = LocalCLIProvider("ollama run qwen2.5:14b").generate("系统", "中文提示词")

        self.assertEqual(out, "处理完成")
        self.assertEqual(captured.get("encoding"), "utf-8")
        self.assertEqual(captured.get("errors"), "replace")


if __name__ == "__main__":
    unittest.main()
