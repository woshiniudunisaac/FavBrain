"""Unit tests for all compliant offline importers and HTML/RSS extractors."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from favbrain.config import AppConfig
from favbrain.ingest import (
    _extract_video_with_ytdlp,
    detect_platform,
    extract_podcast_rss,
    extract_web_html,
    import_bookmarks_html,
    import_douyin_json,
    import_github,
    import_inbox,
    import_markdown,
    import_x_json,
    ingest_url,
)
from favbrain.storage import Storage


class TestImporters(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)
        self.storage = Storage(AppConfig(data_dir=self.tmp_path / "data"))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_platform_detection(self) -> None:
        self.assertEqual(detect_platform("https://www.xiaohongshu.com/explore/abc123"), "xiaohongshu")
        self.assertEqual(detect_platform("https://xiaohongshu.com/discovery/item/123"), "xiaohongshu")
        self.assertEqual(detect_platform("http://xhslink.com/a/abc"), "xiaohongshu")
        self.assertEqual(detect_platform("https://www.xhs.cn/note/1"), "xiaohongshu")
        self.assertEqual(detect_platform("https://www.douyin.com/video/7400001"), "douyin")
        self.assertEqual(detect_platform("https://v.douyin.com/iRNBxyz/"), "douyin")
        self.assertEqual(detect_platform("https://www.iesdouyin.com/share/video/7400001"), "douyin")
        self.assertEqual(detect_platform("https://fakexiaohongshu.com/a"), "web")
        self.assertEqual(detect_platform("https://fakedouyin.com/b"), "web")
        self.assertEqual(detect_platform("https://youtu.be/abc123"), "youtube")
        self.assertEqual(detect_platform("https://www.bilibili.com/video/BV1xx"), "bilibili")
        self.assertEqual(detect_platform("https://www.xiaoyuzhoufm.com/episode/123"), "xiaoyuzhou")
        self.assertEqual(detect_platform("https://github.com/org/repo"), "github")
        self.assertEqual(detect_platform("https://x.com/alice/status/12345"), "x")
        self.assertEqual(detect_platform("https://feeds.example.org/podcast.xml"), "podcast_rss")
        self.assertEqual(detect_platform("https://example.org/post"), "web")

    def test_import_bookmarks_html(self) -> None:
        bm_file = self.tmp_path / "bookmarks.html"
        bm_file.write_text(
            """<!DOCTYPE NETSCAPE-Bookmark-file-1>
            <DL><p>
              <DT><A HREF="https://example.org/ai-guide">AI Workflow Guide</A>
              <DT><A HREF="https://github.com/org/awesome-cli">Awesome CLI</A>
            </DL><p>""",
            encoding="utf-8",
        )
        res = import_bookmarks_html(self.storage, bm_file)
        self.assertEqual(res["added"], 2)
        items = self.storage.list_items()
        self.assertEqual(len(items), 2)

    def test_import_x_json_with_note_tweet_quoted_and_article(self) -> None:
        x_file = self.tmp_path / "x_bookmarks.json"
        payload = [
            {
                "rest_id": "10001",
                "user": {"screen_name": "alice_dev", "name": "Alice Dev"},
                "full_text": "Truncated preview...",
                "note_tweet": {
                    "note_tweet_results": {
                        "result": {"text": "Full long-form note_tweet explaining local SQLite FTS5 indexing."}
                    }
                },
                "quoted_tweet": {
                    "user": {"screen_name": "bob_sys"},
                    "full_text": "Always enable WAL mode for concurrent reads.",
                },
                "article": {
                    "title": "Deep Dive into Agent Skills",
                    "plain_text": "Executable SKILL.md files beat long chat prompts.",
                },
            }
        ]
        x_file.write_text(json.dumps(payload), encoding="utf-8")
        res = import_x_json(self.storage, x_file)
        self.assertEqual(res["added"], 1)
        item = self.storage.get_item(self.storage.list_items()[0]["id"])
        assert item is not None
        self.assertEqual(item["platform"], "x")
        self.assertIn("Full long-form note_tweet", item["raw_text"])
        self.assertIn("Always enable WAL mode", item["raw_text"])
        self.assertIn("Deep Dive into Agent Skills", item["raw_text"])

    def test_import_github_from_json(self) -> None:
        gh_file = self.tmp_path / "starred.json"
        payload = [
            {
                "full_name": "example-org/fast-fts",
                "html_url": "https://github.com/example-org/fast-fts",
                "description": "Fast FTS5 indexing utilities",
                "language": "Python",
                "stargazers_count": 420,
                "owner": {"login": "example-org"},
                "topics": ["sqlite", "fts5"],
            }
        ]
        gh_file.write_text(json.dumps(payload), encoding="utf-8")
        res = import_github(self.storage, from_json=gh_file)
        self.assertEqual(res["added"], 1)
        items = self.storage.list_items(platform="github")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["title"], "example-org/fast-fts")

    def test_import_douyin_open_json(self) -> None:
        dy_file = self.tmp_path / "douyin.json"
        payload = {
            "data": {
                "list": [
                    {
                        "item_id": "7300001",
                        "title": "Three tips for clear technical demos",
                        "author": "TechDemo",
                        "text": "Start with the working output in the first 3 seconds.",
                        "duration": 95,
                    }
                ]
            }
        }
        dy_file.write_text(json.dumps(payload), encoding="utf-8")
        res = import_douyin_json(self.storage, dy_file)
        self.assertEqual(res["added"], 1)
        items = self.storage.list_items()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["platform"], "douyin")
        self.assertIn("douyin.com/video/7300001", items[0]["url"])

    def test_social_login_wall_graceful_skeleton_without_crash(self) -> None:
        from favbrain.security import SSRFError

        with mock.patch("favbrain.ingest.validate_public_url"):
            with mock.patch("favbrain.ingest.safe_fetch_bytes", side_effect=RuntimeError("HTTP Error 403: Forbidden")):
                xhs_res = ingest_url(self.storage, "https://www.xiaohongshu.com/explore/67a1b2c3", fetch_network=True)

        self.assertEqual(xhs_res["item"]["platform"], "xiaohongshu")
        self.assertEqual(xhs_res["item"]["raw_text"], "")
        self.assertIn("xiaohongshu-mcp", xhs_res["hint"])
        self.assertIn("douyin-open-cli", xhs_res["hint"])
        self.assertIn("WorkBuddy", xhs_res["hint"])

        login_html = "<html><head><title>抖音-记录美好生活</title></head><body><p>请先登录验证</p></body></html>"
        fake_fetch = mock.MagicMock(
            final_url="https://www.douyin.com/video/7400001",
            content_type="text/html",
            body=login_html.encode("utf-8"),
        )
        with mock.patch("favbrain.ingest.validate_public_url"):
            with mock.patch("favbrain.ingest.safe_fetch_bytes", return_value=fake_fetch):
                dy_res = ingest_url(self.storage, "https://v.douyin.com/abc123/", fetch_network=True)

        self.assertEqual(dy_res["item"]["platform"], "douyin")
        self.assertEqual(dy_res["item"]["raw_text"], "")
        self.assertIn("xiaohongshu-mcp", dy_res["hint"])

        with mock.patch("favbrain.ingest.validate_public_url"):
            with mock.patch("favbrain.ingest.safe_fetch_bytes", side_effect=SSRFError("private IP blocked")):
                with self.assertRaises(SSRFError):
                    ingest_url(self.storage, "https://www.xiaohongshu.com/explore/ssrf", fetch_network=True)

    def test_import_markdown_and_inbox(self) -> None:
        inbox = self.tmp_path / "inbox"
        inbox.mkdir()
        (inbox / "links.md").write_text(
            "- [Design Doc](https://example.org/design-doc)\n- https://example.org/plain-link\n",
            encoding="utf-8",
        )
        (inbox / "note.md").write_text("# Local Idea\nBuild small composable tools.\n", encoding="utf-8")
        res = import_inbox(self.storage, inbox)
        self.assertEqual(res["added"], 3)

        # Re-importing same markdown file should update, not duplicate
        res2 = import_markdown(self.storage, inbox / "links.md")
        self.assertEqual(res2["added"], 0)
        self.assertEqual(res2["updated"], 2)

    def test_extract_xiaoyuzhou_next_data_and_rss(self) -> None:
        html_doc = """
        <html><head><title>Episode</title></head><body>
        <script id="__NEXT_DATA__" type="application/json">
        {"props":{"pageProps":{"episode":{"title":"Long Podcast Ep 1","duration":2400,"shownotes":"Detailed notes","podcast":{"title":"Tech Pod"},"media":{"url":"https://cdn.example.org/ep1.m4a"}}}}}
        </script>
        </body></html>
        """
        parsed = extract_web_html(html_doc, "https://www.xiaoyuzhoufm.com/episode/abc")
        self.assertEqual(parsed["title"], "Long Podcast Ep 1")
        self.assertEqual(parsed["duration_sec"], 2400)
        self.assertEqual(parsed["audio_url"], "https://cdn.example.org/ep1.m4a")

        rss_xml = """<?xml version="1.0" encoding="UTF-8"?>
        <rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd">
          <channel>
            <title>Craft Show</title>
            <item>
              <title>Ep 10: Local First</title>
              <link>https://example.org/ep10</link>
              <description>Why SQLite wins.</description>
              <enclosure url="https://cdn.example.org/ep10.mp3" type="audio/mpeg"/>
              <itunes:duration>45:00</itunes:duration>
            </item>
          </channel>
        </rss>"""
        eps = extract_podcast_rss(rss_xml, "https://example.org/feed.xml")
        self.assertEqual(len(eps), 1)
        self.assertEqual(eps[0]["duration_sec"], 2700)
        self.assertEqual(eps[0]["audio_url"], "https://cdn.example.org/ep10.mp3")

    def test_same_filename_local_notes_and_short_edit_preserved(self) -> None:
        dir_a = self.tmp_path / "dir_a"
        dir_b = self.tmp_path / "dir_b"
        dir_a.mkdir()
        dir_b.mkdir()
        note_a = dir_a / "notes.md"
        note_b = dir_b / "notes.md"
        note_a.write_text("# Alpha Note\n" + ("Long original paragraph. " * 20), encoding="utf-8")
        note_b.write_text("# Beta Note\nSeparate note in another folder.", encoding="utf-8")

        import_markdown(self.storage, note_a)
        import_markdown(self.storage, note_b)
        items = self.storage.list_items()
        self.assertEqual(len(items), 2, "Same-filename notes in different dirs must not collide")

        # Shorten note_a and re-import -> shortened content must replace old raw_text
        note_a.write_text("# Alpha Note\nShort edited text.", encoding="utf-8")
        res = import_markdown(self.storage, note_a)
        self.assertEqual(res["updated"], 1)
        alpha = next(it for it in self.storage.list_items() if it["title"] == "Alpha Note")
        full_alpha = self.storage.get_item(alpha["id"])
        assert full_alpha is not None
        self.assertIn("Short edited text.", full_alpha["raw_text"])
        self.assertNotIn("Long original paragraph.", full_alpha["raw_text"])

    def test_ytdlp_uses_no_simulate_and_ingest_wires_transcription(self) -> None:
        captured_cmd: list[str] = []
        captured_kwargs: dict[str, object] = {}

        def fake_run(cmd: list[str], **kwargs) -> subprocess.CompletedProcess[str]:
            captured_cmd.extend(cmd)
            captured_kwargs.update(kwargs)
            out_idx = cmd.index("-o") + 1
            out_tmpl = cmd[out_idx]
            vtt_path = Path(out_tmpl.replace("%(ext)s", "en.vtt"))
            vtt_path.write_text("WEBVTT\n\n00:00:02.000 --> 00:00:05.000\nReal subtitle line.\n", encoding="utf-8")
            payload = {"title": "Sample Video", "uploader": "Channel", "description": "Desc", "duration": 120}
            return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(payload), stderr="")

        with mock.patch("favbrain.ingest.shutil.which", return_value="/usr/bin/yt-dlp"):
            with mock.patch("favbrain.ingest.subprocess.run", side_effect=fake_run):
                yt_res = _extract_video_with_ytdlp("https://youtu.be/demo123")

        self.assertIn("--no-simulate", captured_cmd)
        self.assertEqual(captured_kwargs.get("encoding"), "utf-8")
        self.assertEqual(captured_kwargs.get("errors"), "replace")
        self.assertIn("Real subtitle line.", yt_res["subtitle_text"])

        # Verify ingest_url invokes transcribe_media_to_archive for audio_url when no subtitles exist
        podcast_html = (
            '<html><head><title>Pod Ep</title><meta property="og:audio" content="https://cdn.example.org/a.mp3" /></head>'
            "<body><p>Episode notes</p></body></html>"
        )
        fake_fetch = mock.MagicMock(
            final_url="https://example.org/ep1",
            content_type="text/html",
            body=podcast_html.encode("utf-8"),
        )
        with mock.patch("favbrain.ingest.validate_public_url"):
            with mock.patch("favbrain.ingest.safe_fetch_bytes", return_value=fake_fetch):
                with mock.patch("favbrain.ingest.transcribe_media_to_archive", return_value={"ok": False, "method": "unavailable"}) as mock_tx:
                    res = ingest_url(self.storage, "https://example.org/ep1", fetch_network=True)
        mock_tx.assert_called_once()
        self.assertEqual(res["transcription"]["method"], "unavailable")

    def test_github_metadata_reimport_preserves_existing_readme_and_fts(self) -> None:
        gh_with_readme = self.tmp_path / "starred_full.json"
        gh_without_readme = self.tmp_path / "starred_meta_only.json"
        gh_with_readme.write_text(
            json.dumps(
                [
                    {
                        "full_name": "example-org/fts-guard",
                        "html_url": "https://github.com/example-org/fts-guard",
                        "description": "Short description",
                        "language": "Python",
                        "stargazers_count": 100,
                        "owner": {"login": "example-org"},
                        "readme": "# Detailed README\nContains unique_readme_marker_token for full-text search.\n" * 5,
                    }
                ]
            ),
            encoding="utf-8",
        )
        gh_without_readme.write_text(
            json.dumps(
                [
                    {
                        "full_name": "example-org/fts-guard",
                        "html_url": "https://github.com/example-org/fts-guard",
                        "description": "Short description",
                        "language": "Python",
                        "stargazers_count": 120,
                        "owner": {"login": "example-org"},
                    }
                ]
            ),
            encoding="utf-8",
        )

        import_github(self.storage, from_json=gh_with_readme)
        self.assertEqual(len(self.storage.list_items(query="unique_readme_marker_token")), 1)

        # Re-importing metadata without README must NOT wipe out the stored README or FTS5 match
        import_github(self.storage, from_json=gh_without_readme)
        hits = self.storage.list_items(query="unique_readme_marker_token")
        self.assertEqual(len(hits), 1)
        full_item = self.storage.get_item(hits[0]["id"])
        assert full_item is not None
        self.assertIn("unique_readme_marker_token", full_item["raw_text"])

    def test_github_short_readme_preserved_when_longer_metadata_reimported_without_readme(self) -> None:
        gh_short_readme = self.tmp_path / "gh_short_readme.json"
        gh_long_meta_no_readme = self.tmp_path / "gh_long_meta_no_readme.json"
        gh_new_readme = self.tmp_path / "gh_new_readme.json"

        gh_short_readme.write_text(
            json.dumps(
                [
                    {
                        "full_name": "example-org/short-readme-repo",
                        "html_url": "https://github.com/example-org/short-readme-repo",
                        "description": "Tiny desc",
                        "language": "Python",
                        "stargazers_count": 10,
                        "owner": {"login": "example-org"},
                        "topics": ["cli"],
                        "readme": "short_readme_secret_token",
                    }
                ]
            ),
            encoding="utf-8",
        )
        gh_long_meta_no_readme.write_text(
            json.dumps(
                [
                    {
                        "full_name": "example-org/short-readme-repo",
                        "html_url": "https://github.com/example-org/short-readme-repo",
                        "description": "Expanded description that is intentionally much longer than the original metadata plus short readme combined " * 4,
                        "language": "Python",
                        "stargazers_count": 250,
                        "owner": {"login": "example-org"},
                        "topics": ["sqlite", "fts5", "knowledge-base", "agent-skills", "local-first", "mcp-server"],
                    }
                ]
            ),
            encoding="utf-8",
        )
        gh_new_readme.write_text(
            json.dumps(
                [
                    {
                        "full_name": "example-org/short-readme-repo",
                        "html_url": "https://github.com/example-org/short-readme-repo",
                        "description": "Updated desc",
                        "language": "Python",
                        "stargazers_count": 300,
                        "owner": {"login": "example-org"},
                        "topics": ["sqlite"],
                        "readme": "brand_new_readme_token",
                    }
                ]
            ),
            encoding="utf-8",
        )

        # 1. Import with short README
        import_github(self.storage, from_json=gh_short_readme)
        initial_hits = self.storage.list_items(query="short_readme_secret_token")
        self.assertEqual(len(initial_hits), 1)
        old_raw_len = len(self.storage.get_item(initial_hits[0]["id"])["raw_text"])

        # 2. Re-import without README but much longer description + topics (total len > old raw_text)
        import_github(self.storage, from_json=gh_long_meta_no_readme)
        after_hits = self.storage.list_items(query="short_readme_secret_token")
        self.assertEqual(len(after_hits), 1, "Short README must remain FTS-searchable after longer metadata-only re-import")
        full = self.storage.get_item(after_hits[0]["id"])
        assert full is not None
        self.assertGreater(len(full["raw_text"]), old_raw_len)
        self.assertIn("short_readme_secret_token", full["raw_text"])
        self.assertIn("Expanded description", full["raw_text"])
        self.assertIn("mcp-server", full["raw_text"])

        # 3. Re-import with a real new README replaces the old README cleanly
        import_github(self.storage, from_json=gh_new_readme)
        self.assertEqual(len(self.storage.list_items(query="brand_new_readme_token")), 1)
        self.assertEqual(len(self.storage.list_items(query="short_readme_secret_token")), 0)

    def test_local_markdown_note_never_leaks_abs_path_to_skill_or_prompt(self) -> None:
        from favbrain.ai_engine import distill_skill, process_item

        secret_dir = self.tmp_path / "private_local_folder_xyz"
        secret_dir.mkdir()
        note_file = secret_dir / "workflow.md"
        note_file.write_text(
            "# Local Workflow Note\nStep 1: Verify inputs.\nStep 2: Run unit tests.\n",
            encoding="utf-8",
        )

        import_markdown(self.storage, note_file)
        item = self.storage.list_items()[0]
        self.assertTrue(item["url"].startswith("local-note://workflow.md#"))
        self.assertNotIn("private_local_folder_xyz", item["url"])
        self.assertNotIn(str(self.tmp_path), item["url"])

        # 1. Mock SKILL.md must not contain local absolute path
        skill = distill_skill(self.storage, item["id"], provider_name="mock")
        self.assertNotIn("private_local_folder_xyz", skill["markdown"])
        self.assertNotIn(str(self.tmp_path), skill["markdown"])

        # 2. Live LLM prompts must not contain local absolute path
        captured_prompts: list[str] = []

        class RecordingProvider:
            name = "recording"

            def generate(self, system_prompt: str, user_prompt: str, *, temperature: float = 0.2) -> str:
                captured_prompts.append(system_prompt + "\n" + user_prompt)
                return "---\nname: local-workflow-note\ndescription: Safe skill\n---\n# Local Workflow Note\n"

        process_item(self.storage, item["id"], provider=RecordingProvider(), auto_distill=True)
        self.assertGreaterEqual(len(captured_prompts), 3)
        for prompt in captured_prompts:
            self.assertNotIn("private_local_folder_xyz", prompt)
            self.assertNotIn(str(self.tmp_path), prompt)

    def test_windows_and_unc_paths_sanitized_in_source_ref_and_skill(self) -> None:
        from favbrain.ai_engine import _safe_source_ref, distill_skill, process_item

        posix_sample = "/" + "Users" + "/alice/notes/demo.md"
        file_uri_sample = "file:///C:" + "/" + "Users" + "/alice/notes/demo.md"
        cases = [
            (r"C:\Users\alice\notes\demo.md", "local-note://demo.md"),
            (r"D:\Private\中文笔记.md#sec", "local-note://中文笔记.md"),
            (r"\\corp-server\share\private\demo.md", "local-note://demo.md"),
            (file_uri_sample, "local-note://demo.md"),
            (posix_sample, "local-note://demo.md"),
            (r"local-note://C:\Users\alice\demo.md", "local-note://demo.md"),
            ("local-note://workflow.md#abc123def456", "local-note://workflow.md#abc123def456"),
            ("https://example.org/post", "https://example.org/post"),
        ]
        for raw, expected in cases:
            with self.subTest(raw=raw):
                self.assertEqual(_safe_source_ref(raw), expected)

        win_path = r"C:\Users\alice\notes\demo.md"
        item, _ = self.storage.upsert_item(
            url=win_path,
            canonical_url="local-note://demo.md#win123",
            platform="web",
            title="Windows Local Workflow",
            raw_text="Step 1: Verify inputs.\nStep 2: Run unit tests.\n",
        )
        skill = distill_skill(self.storage, item["id"], provider_name="mock")
        self.assertIn("local-note://demo.md", skill["markdown"])
        for forbidden in ("C:\\", "alice", "\\notes\\"):
            self.assertNotIn(forbidden, skill["markdown"])

        captured_prompts: list[str] = []

        class RecordingProvider:
            name = "recording"

            def generate(self, system_prompt: str, user_prompt: str, *, temperature: float = 0.2) -> str:
                captured_prompts.append(system_prompt + "\n" + user_prompt)
                return "---\nname: win-local-workflow\ndescription: Safe skill\n---\n# Win Local Workflow\n"

        process_item(self.storage, item["id"], provider=RecordingProvider(), auto_distill=True)
        self.assertGreaterEqual(len(captured_prompts), 3)
        for prompt in captured_prompts:
            self.assertIn("local-note://demo.md", prompt)
            for forbidden in ("C:\\", "alice", "\\notes\\"):
                self.assertNotIn(forbidden, prompt)

    def test_utf8_bom_dotenv_chinese_import_and_stdio_reconfigure(self) -> None:
        from favbrain.config import configure_utf8_stdio, load_dotenv

        env_file = self.tmp_path / ".env"
        env_file.write_text("FAVBRAIN_MODEL=qwen2.5:14b\n", encoding="utf-8-sig")
        with mock.patch.dict(os.environ, {}, clear=True):
            load_dotenv(env_file)
            self.assertEqual(os.environ.get("FAVBRAIN_MODEL"), "qwen2.5:14b")

        md_file = self.tmp_path / "bom_cn.md"
        md_file.write_text("# 中文收藏测试\nWindows 兼容性验证内容。\n", encoding="utf-8-sig")
        res = import_markdown(self.storage, md_file)
        self.assertEqual(res["added"], 1)
        hits = self.storage.list_items(query="中文收藏测试")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["title"], "中文收藏测试")

        class NoReconfigureStream:
            pass

        class FailingReconfigureStream:
            def reconfigure(self, **kwargs) -> None:
                raise OSError("pipe unavailable")

        with mock.patch("favbrain.config.sys.stdout", NoReconfigureStream()):
            with mock.patch("favbrain.config.sys.stderr", FailingReconfigureStream()):
                with mock.patch("favbrain.config.sys.stdin", NoReconfigureStream()):
                    configure_utf8_stdio()


if __name__ == "__main__":
    unittest.main()
