"""Unit tests for the zero-install FavBrain pure-Skill bundle."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

import favbrain
from favbrain.providers import OpenAICompatibleProvider, resolve_provider

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_MD = REPO_ROOT / "skills" / "favbrain" / "SKILL.md"
QUICK_PROMPT_MD = REPO_ROOT / "skills" / "favbrain" / "references" / "quick-prompt-cn.md"
README_CN_MD = REPO_ROOT / "README_CN.md"
README_EN_MD = REPO_ROOT / "README.md"
ENV_EXAMPLE = REPO_ROOT / ".env.example"
PYPROJECT_TOML = REPO_ROOT / "pyproject.toml"
CI_YML = REPO_ROOT / ".github" / "workflows" / "ci.yml"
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

        # Strict YAML 1.2 validation: unquoted scalar with ': ' breaks YAML parsers
        fm_block = re.match(r"^---\n(.*?)\n---\n", content, flags=re.DOTALL).group(1)
        if ": " in description:
            self.assertTrue(
                description.startswith('"') and description.endswith('"'),
                "Frontmatter description containing ': ' must be wrapped in double quotes for YAML 1.2 compliance",
            )
        try:
            import yaml  # type: ignore[import-not-found]
        except ImportError:
            yaml = None
        if yaml is not None:
            parsed = yaml.safe_load(fm_block)
            self.assertIsInstance(parsed, dict)
            self.assertEqual(parsed.get("name"), "favbrain")
            self.assertIn("整理收藏", parsed.get("description", ""))
            self.assertIn("save to FavBrain", parsed.get("description", ""))
        ruby = shutil.which("ruby")
        if ruby:
            proc = subprocess.run(
                [ruby, "-ryaml", "-rjson", "-e", "puts JSON.generate(YAML.safe_load(STDIN.read))"],
                input=fm_block,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=True,
            )
            ruby_parsed = json.loads(proc.stdout)
            self.assertEqual(ruby_parsed.get("name"), "favbrain")
            self.assertIn("整理收藏", ruby_parsed.get("description", ""))
            self.assertIn("save to FavBrain", ruby_parsed.get("description", ""))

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
        self.assertEqual(favbrain.__version__, "0.2.1")
        self.assertIn(
            f'version = "{favbrain.__version__}"',
            PYPROJECT_TOML.read_text(encoding="utf-8"),
        )
        provider = resolve_provider("ollama")
        self.assertIsInstance(provider, OpenAICompatibleProvider)
        self.assertEqual(provider.base_url, "http://localhost:11434/v1")

    def test_bilingual_screenshots_and_readme_links(self) -> None:
        cn_text = README_CN_MD.read_text(encoding="utf-8")
        en_text = README_EN_MD.read_text(encoding="utf-8")
        expected_assets = (
            ("docs/assets/favbrain-workbench-zh.png", cn_text),
            ("docs/assets/favbrain-skill-detail-zh.png", cn_text),
            ("docs/assets/favbrain-workbench.png", en_text),
            ("docs/assets/favbrain-skill-detail.png", en_text),
        )
        for rel_path, readme_text in expected_assets:
            self.assertIn(rel_path, readme_text)
            asset_file = REPO_ROOT / rel_path
            self.assertTrue(asset_file.is_file(), f"Missing screenshot: {asset_file}")
            self.assertLess(asset_file.stat().st_size, 500 * 1024, f"Screenshot too large: {asset_file}")

    def test_env_example_has_no_secret_placeholders(self) -> None:
        self.assertTrue(ENV_EXAMPLE.is_file(), f"Missing {ENV_EXAMPLE}")
        text = ENV_EXAMPLE.read_text(encoding="utf-8")
        forbidden_markers = (
            "your-secret" + "-token",
            "sk" + "-",
            "AI" + "za",
            "ghp" + "_",
        )
        for marker in forbidden_markers:
            self.assertNotIn(marker, text, f"Forbidden placeholder {marker!r} found in .env.example")

        key_line_re = re.compile(r"^\s*#?\s*([A-Z0-9_]*(?:KEY|TOKEN))\s*=(.*)$")
        found_keys = []
        for raw_line in text.splitlines():
            match = key_line_re.match(raw_line)
            if match:
                found_keys.append(match.group(1))
                self.assertEqual(
                    match.group(2).strip(),
                    "",
                    f"Credential template {match.group(1)} in .env.example must stay empty",
                )
        self.assertIn("FAVBRAIN_API_KEY", found_keys)

    def test_beginner_faq_guides_present(self) -> None:
        cn_text = README_CN_MD.read_text(encoding="utf-8")
        en_text = README_EN_MD.read_text(encoding="utf-8")
        for marker in (
            "非程序员 / 小白 3 分钟避坑指南",
            "127.0.0.1:8765",
            "USB-C",
            "xiaohongshu-login",
            ".env.example",
            "FAVBRAIN_PROVIDER=ollama",
        ):
            self.assertIn(marker, cn_text, f"Missing {marker!r} in README_CN.md")
        for marker in (
            "Beginner Quick-Start & FAQ",
            "127.0.0.1:8765",
            "USB-C",
            "xiaohongshu-login",
            ".env.example",
            "FAVBRAIN_PROVIDER=ollama",
        ):
            self.assertIn(marker, en_text, f"Missing {marker!r} in README.md")

        sample_key_prefix = "sk-" + "your-"
        self.assertNotIn(sample_key_prefix, cn_text)
        self.assertNotIn(sample_key_prefix, en_text)

    def test_windows_workbuddy_docs_and_ci_matrix(self) -> None:
        for doc in (README_CN_MD, README_EN_MD, SKILL_MD):
            text = doc.read_text(encoding="utf-8")
            for marker in (
                "faster-whisper",
                ".venv\\Scripts\\activate",
                "$env:FAVBRAIN_PROVIDER",
                "xiaohongshu-mcp-windows-amd64.exe",
            ):
                self.assertIn(marker, text, f"Missing {marker!r} in {doc.name}")

        self.assertTrue(CI_YML.is_file(), f"Missing {CI_YML}")
        ci_text = CI_YML.read_text(encoding="utf-8")
        self.assertIn("windows-latest", ci_text)
        self.assertIn("ubuntu-latest", ci_text)
        self.assertNotIn("cd /tmp", ci_text)

    def test_quick_prompt_is_usable(self) -> None:
        content = QUICK_PROMPT_MD.read_text(encoding="utf-8")
        self.assertIn("FavBrain", content)
        self.assertIn("[待核实]", content)
        self.assertIn("```text", content)

    def test_no_legacy_name_residue(self) -> None:
        for path in (SKILL_MD, QUICK_PROMPT_MD):
            text = path.read_text(encoding="utf-8").lower()
            self.assertNotIn(LEGACY_BRAND, text, f"Legacy name found in {path}")

    def test_fabric_pattern_routing_and_karakeep_queue_docs(self) -> None:
        skill_text = SKILL_MD.read_text(encoding="utf-8")
        for marker in (
            "Default Trigger Routing & Pattern Pipeline",
            "extract_wisdom",
            "viral_teardown",
            "fact_check",
            "skill_distill",
            "--queue",
        ):
            self.assertIn(marker, skill_text, f"Missing {marker!r} in SKILL.md")

        for doc in (README_CN_MD, README_EN_MD):
            text = doc.read_text(encoding="utf-8")
            for marker in (
                "extract_wisdom",
                "viral_teardown",
                "fact_check",
                "skill_distill",
                "favbrain queue",
                "--retry-failed",
                "/api/patterns",
                "/api/queue/process",
            ):
                self.assertIn(marker, text, f"Missing {marker!r} in {doc.name}")


if __name__ == "__main__":
    unittest.main()
