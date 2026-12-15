"""Unit tests for the zero-install FavBrain pure-Skill bundle."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

import favbrain
from favbrain.providers import OpenAICompatibleProvider, resolve_provider

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_MD = REPO_ROOT / "skills" / "favbrain" / "SKILL.md"
QUICK_PROMPT_MD = REPO_ROOT / "skills" / "favbrain" / "references" / "quick-prompt-cn.md"
README_CN_MD = REPO_ROOT / "README_CN.md"
README_EN_MD = REPO_ROOT / "README.md"
LEGACY_BRAND = "stash" + "2" + "skill"


def _parse_frontmatter(text: str) -> dict[str, str]:
    match = re.match(r"^---\n(.*?)\n---\n", text, flags=re.DOTALL)
    if not match:
        raise AssertionError("SKILL.md must begin with valid YAML frontmatter delimited by ---")
    fields: dict[str, str] = {}
    for raw_line in match.group(1).splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if ":" not in line:
            raise AssertionError(f"Invalid YAML frontmatter line: {raw_line!r}")
        key, value = line.split(":", 1)
        fields[key.strip()] = value.strip()
    return fields


class TestSkillBundle(unittest.TestCase):
    def test_skill_files_exist(self) -> None:
        self.assertTrue(SKILL_MD.is_file(), f"Missing {SKILL_MD}")
        self.assertTrue(QUICK_PROMPT_MD.is_file(), f"Missing {QUICK_PROMPT_MD}")

    def test_skill_frontmatter_and_structure(self) -> None:
        content = SKILL_MD.read_text(encoding="utf-8")
        fields = _parse_frontmatter(content)

        self.assertEqual(fields.get("name"), "favbrain")
        description = fields.get("description", "")
        self.assertTrue(description, "YAML frontmatter 'description' must be non-empty")
        self.assertIn("整理收藏", description)
        self.assertIn("save to FavBrain", description)

        line_count = len(content.splitlines())
        self.assertLessEqual(line_count, 230, f"SKILL.md too long: {line_count} lines")

        for marker in ("~/FavBrain-Vault/", "INDEX.md", "SKILL.md", "[待核实]"):
            self.assertIn(marker, content)

    def test_ecosystem_and_ollama_guides(self) -> None:
        for doc in (SKILL_MD, README_CN_MD, README_EN_MD):
            text = doc.read_text(encoding="utf-8")
            for marker in ("Agent-Reach", "xiaohongshu-mcp", "FAVBRAIN_PROVIDER=ollama", "Ollama"):
                self.assertIn(marker, text, f"Missing {marker!r} in {doc.name}")

    def test_version_and_ollama_provider_shorthand(self) -> None:
        self.assertEqual(favbrain.__version__, "0.1.2")
        provider = resolve_provider("ollama")
        self.assertIsInstance(provider, OpenAICompatibleProvider)
        self.assertEqual(provider.base_url, "http://localhost:11434/v1")

    def test_quick_prompt_is_usable(self) -> None:
        content = QUICK_PROMPT_MD.read_text(encoding="utf-8")
        self.assertIn("FavBrain", content)
        self.assertIn("[待核实]", content)
        self.assertIn("```text", content)

    def test_no_legacy_name_residue(self) -> None:
        for path in (SKILL_MD, QUICK_PROMPT_MD):
            text = path.read_text(encoding="utf-8").lower()
            self.assertNotIn(LEGACY_BRAND, text, f"Legacy name found in {path}")


if __name__ == "__main__":
    unittest.main()
