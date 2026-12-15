"""Tests for SQLite WAL + FTS5, folder_locked=1, .md.gz archive safety, and transcription cleanup."""

from __future__ import annotations

import concurrent.futures
import gzip
import tempfile
import unittest
from pathlib import Path

from favbrain.config import AppConfig, MAX_TRANSCRIPT_BYTES
from favbrain.storage import Storage
from favbrain.transcribe import parse_subtitles_to_markdown, transcribe_media_to_archive


class TestStorageAndTranscribe(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)
        self.storage = Storage(AppConfig(data_dir=self.tmp_path / "data"))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_sqlite_wal_and_fts5_search(self) -> None:
        with self.storage.connect() as conn:
            mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
            self.assertEqual(mode.lower(), "wal")

        item, created = self.storage.upsert_item(
            url="https://example.org/fts-test",
            title="Zero-Token Local Knowledge Graph",
            raw_text="SQLite FTS5 provides fast unicode61 tokenization for offline bookmarks.",
        )
        self.assertTrue(created)
        hits = self.storage.list_items(query="unicode61")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["id"], item["id"])

    def test_folder_locked_preserved_across_ai_recategorization(self) -> None:
        item, _ = self.storage.upsert_item(
            url="https://example.org/lock-test",
            title="Agent Workflow Guide",
            raw_text="Step by step LLM agent prompt workflow.",
        )
        custom = self.storage.create_folder("My Pinned Reading", "📌")
        self.storage.update_item_user_fields(item["id"], folder_id=custom["id"], lock_folder=True)

        updated = self.storage.save_ai_results(
            item["id"],
            content_route="standard",
            summary="Summary",
            structured_md="## Summary\nDone",
            fact_check_md="## Trust\nClean",
            deconstruct_md="## Hook\nDone",
            deconstruct_status="done",
            suggested_folder_slug="ai-workflows",
        )
        assert updated is not None
        self.assertEqual(updated["folder_id"], custom["id"])
        self.assertEqual(updated["folder_locked"], 1)

    def test_transcript_gzip_roundtrip_bomb_cap_and_path_traversal(self) -> None:
        item, _ = self.storage.upsert_item(url="https://example.org/t1", title="Podcast T1")
        rel = self.storage.save_transcript(item["id"], "# Transcript\n- `[00:00]` Hello world.\n")
        self.assertEqual(rel, f"{item['id']}.md.gz")
        self.assertIn("Hello world.", self.storage.read_transcript(rel))

        # Path traversal must be rejected
        with self.assertRaises(ValueError):
            self.storage.read_transcript("../../etc/passwd.gz")

        # Decompression bomb (> 4 MiB) must be rejected
        bomb_file = self.storage.config.transcripts_dir / "999.md.gz"
        with gzip.open(bomb_file, "wb") as gz:
            gz.write(b"A" * (MAX_TRANSCRIPT_BYTES + 1024))
        with self.assertRaises(ValueError):
            self.storage.read_transcript("999.md.gz")

    def test_subtitle_first_and_temp_media_cleanup(self) -> None:
        vtt = "WEBVTT\n\n00:00:01.000 --> 00:00:04.000\nWelcome to local transcription.\n"
        md = parse_subtitles_to_markdown(vtt, title="Demo")
        self.assertIn("`[00:01]` Welcome to local transcription.", md)

        item, _ = self.storage.upsert_item(url="https://example.org/v1", title="Demo Video")
        res = transcribe_media_to_archive(self.storage, item["id"], title="Demo Video", subtitle_text=vtt)
        self.assertTrue(res["ok"])
        self.assertEqual(res["method"], "subtitles")

        # Verify temp directory is cleaned up even when a custom transcriber writes temp files
        seen_tmp_dir: list[Path] = []
        dummy_audio = self.tmp_path / "sample.wav"
        dummy_audio.write_bytes(b"RIFF0000WAVE")

        def fake_transcriber(media_path: Path, tmp_dir: Path) -> str:
            seen_tmp_dir.append(tmp_dir)
            (tmp_dir / "temp_chunk.wav").write_bytes(b"123456")
            return "# Transcript\n- `[00:00]` Transcribed from chunk.\n"

        res2 = transcribe_media_to_archive(
            self.storage,
            item["id"],
            title="Demo Audio",
            local_media_path=dummy_audio,
            transcriber_fn=fake_transcriber,
        )
        self.assertTrue(res2["ok"])
        self.assertEqual(len(seen_tmp_dir), 1)
        self.assertFalse(seen_tmp_dir[0].exists(), "Temporary media directory must be deleted in finally")

    def test_concurrent_same_url_upsert_is_atomic(self) -> None:
        url = "https://example.org/concurrent-article"

        def worker(idx: int) -> tuple[int, bool]:
            item, created = self.storage.upsert_item(
                url=url,
                title=f"Title {idx}",
                raw_text=f"Body {idx}",
            )
            return item["id"], created

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(worker, range(8)))

        ids = {r[0] for r in results}
        created_count = sum(1 for r in results if r[1])
        self.assertEqual(len(ids), 1, "All 8 concurrent upserts must resolve to a single row")
        self.assertEqual(created_count, 1, "Exactly one thread should observe created=True")
        self.assertEqual(len(self.storage.list_items()), 1)

    def test_same_slug_skill_collision_preserves_original_file_and_association(self) -> None:
        item1, _ = self.storage.upsert_item(url="https://example.org/s1", title="Prompt Guide")
        item2, _ = self.storage.upsert_item(url="https://example.org/s2", title="Prompt Guide")

        s1 = self.storage.save_skill(
            item_id=item1["id"],
            slug="prompt-guide",
            name="prompt-guide",
            description="First item skill",
            markdown="---\nname: prompt-guide\ndescription: First\n---\n# First\n",
        )
        s2 = self.storage.save_skill(
            item_id=item2["id"],
            slug="prompt-guide",
            name="prompt-guide",
            description="Second item skill",
            markdown="---\nname: prompt-guide\ndescription: Second\n---\n# Second\n",
        )

        self.assertNotEqual(s1["slug"], s2["slug"])
        self.assertNotEqual(s1["export_path"], s2["export_path"])
        # Original file and association must remain intact
        self.assertIn("# First", Path(s1["export_path"]).read_text(encoding="utf-8"))
        self.assertIn("# Second", Path(s2["export_path"]).read_text(encoding="utf-8"))
        self.assertEqual(self.storage.get_skill_by_item(item1["id"])["slug"], s1["slug"])
        self.assertEqual(self.storage.get_skill_by_item(item2["id"])["slug"], s2["slug"])

    def test_skill_export_dir_switch_protects_unrelated_file_and_allows_own_overwrite(self) -> None:
        item, _ = self.storage.upsert_item(url="https://example.org/s-export", title="Export Guard")
        s1 = self.storage.save_skill(
            item_id=item["id"],
            slug="export-guard",
            name="export-guard",
            description="v1",
            markdown="---\nname: export-guard\ndescription: v1\n---\n# v1\n",
        )
        # Re-exporting to same default dir overwrites its own file in place
        s1_v2 = self.storage.save_skill(
            item_id=item["id"],
            slug="export-guard",
            name="export-guard",
            description="v2",
            markdown="---\nname: export-guard\ndescription: v2\n---\n# v2\n",
        )
        self.assertEqual(s1_v2["export_path"], s1["export_path"])
        self.assertIn("# v2", Path(s1_v2["export_path"]).read_text(encoding="utf-8"))

        # Switching to a new --export-dir where an unrelated SKILL.md already exists must NOT overwrite it
        custom_dir = self.tmp_path / "custom_skills"
        unrelated_file = custom_dir / "export-guard" / "SKILL.md"
        unrelated_file.parent.mkdir(parents=True, exist_ok=True)
        unrelated_file.write_text("# Unrelated Pre-Existing Skill\n", encoding="utf-8")

        s1_moved = self.storage.save_skill(
            item_id=item["id"],
            slug="export-guard",
            name="export-guard",
            description="v3",
            markdown="---\nname: export-guard\ndescription: v3\n---\n# v3\n",
            export_dir=custom_dir,
        )
        self.assertEqual(unrelated_file.read_text(encoding="utf-8"), "# Unrelated Pre-Existing Skill\n")
        self.assertNotEqual(Path(s1_moved["export_path"]).resolve(), unrelated_file.resolve())
        self.assertIn("# v3", Path(s1_moved["export_path"]).read_text(encoding="utf-8"))

    def test_concurrent_same_slug_skill_distillation_is_consistent(self) -> None:
        items = [
            self.storage.upsert_item(url=f"https://example.org/conc-skill-{i}", title="Shared Skill Title")[0]
            for i in range(8)
        ]

        def worker(it: dict) -> dict:
            return self.storage.save_skill(
                item_id=it["id"],
                slug="shared-skill-title",
                name="shared-skill-title",
                description=f"Desc {it['id']}",
                markdown=f"---\nname: shared-skill-title\ndescription: Desc {it['id']}\n---\n# Item {it['id']}\n",
            )

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            saved = list(pool.map(worker, items))

        slugs = {s["slug"] for s in saved}
        export_paths = {Path(s["export_path"]).resolve() for s in saved}
        self.assertEqual(len(slugs), 8, "8 concurrent same-slug saves must produce 8 unique slugs")
        self.assertEqual(len(export_paths), 8, "8 concurrent same-slug saves must produce 8 distinct SKILL.md files")
        for s in saved:
            content = Path(s["export_path"]).read_text(encoding="utf-8")
            self.assertIn(f"# Item {s['item_id']}", content)
            db_row = self.storage.get_skill_by_slug(s["slug"])
            assert db_row is not None
            self.assertEqual(db_row["item_id"], s["item_id"])
            self.assertEqual(db_row["export_path"], s["export_path"])


if __name__ == "__main__":
    unittest.main()
