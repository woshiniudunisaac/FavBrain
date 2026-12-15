"""BYOK multi-provider LLM adapter: OpenAI-compatible, Anthropic, Gemini, local CLI, and offline mock.

Domain: AI Provider Abstraction
IO: Sends HTTPS requests to user-configured LLM APIs or pipes prompts to a local CLI;
    falls back cleanly to deterministic offline heuristics (`mock`) when no key is configured.
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Protocol


class LLMProvider(Protocol):
    name: str

    def generate(self, system_prompt: str, user_prompt: str, *, temperature: float = 0.2) -> str:
        ...


@dataclass
class OpenAICompatibleProvider:
    api_key: str
    base_url: str = "https://api.openai.com/v1"
    model: str = "gpt-4o-mini"
    name: str = "openai"

    def generate(self, system_prompt: str, user_prompt: str, *, temperature: float = 0.2) -> str:
        endpoint = self.base_url.rstrip("/") + "/chat/completions"
        payload = {
            "model": self.model,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=90) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError("OpenAI-compatible provider returned empty choices")
        return str(choices[0].get("message", {}).get("content", "")).strip()


@dataclass
class AnthropicProvider:
    api_key: str
    model: str = "claude-3-5-sonnet-latest"
    base_url: str = "https://api.anthropic.com/v1"
    name: str = "anthropic"

    def generate(self, system_prompt: str, user_prompt: str, *, temperature: float = 0.2) -> str:
        endpoint = self.base_url.rstrip("/") + "/messages"
        payload = {
            "model": self.model,
            "max_tokens": 4096,
            "temperature": temperature,
            "system": system_prompt,
            "messages": [{"role": "user", "content": user_prompt}],
        }
        headers = {
            "Content-Type": "application/json",
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
        }
        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=90) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        blocks = data.get("content") or []
        texts = [str(b.get("text", "")) for b in blocks if isinstance(b, dict) and b.get("type") == "text"]
        return "\n".join(texts).strip()


@dataclass
class GeminiProvider:
    api_key: str
    model: str = "gemini-2.5-flash"
    name: str = "gemini"

    def generate(self, system_prompt: str, user_prompt: str, *, temperature: float = 0.2) -> str:
        endpoint = (
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
            f"?key={self.api_key}"
        )
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {"temperature": temperature},
        }
        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=90) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        candidates = data.get("candidates") or []
        if not candidates:
            raise RuntimeError("Gemini API returned no candidates")
        parts = candidates[0].get("content", {}).get("parts") or []
        return "\n".join(str(p.get("text", "")) for p in parts if isinstance(p, dict)).strip()


@dataclass
class LocalCLIProvider:
    cli_cmd: str
    name: str = "cli"

    def generate(self, system_prompt: str, user_prompt: str, *, temperature: float = 0.2) -> str:
        is_windows = os.name == "nt"
        args = shlex.split(self.cli_cmd, posix=not is_windows)
        if is_windows:
            args = [
                a[1:-1] if len(a) >= 2 and a[0] == a[-1] and a[0] in ("'", '"') else a
                for a in args
            ]
        if not args:
            raise ValueError("FAVBRAIN_CLI_CMD cannot be empty")
        combined_prompt = f"{system_prompt}\n\n---\n\n{user_prompt}"
        proc = subprocess.run(
            args,
            input=combined_prompt,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"Local CLI provider failed ({proc.returncode}): {proc.stderr.strip()[:300]}")
        return proc.stdout.strip()


@dataclass
class MockHeuristicProvider:
    """Deterministic zero-key provider used as offline fallback and for fast testing."""

    name: str = "mock"

    def generate(self, system_prompt: str, user_prompt: str, *, temperature: float = 0.2) -> str:
        # Mock generation is handled directly by deterministic heuristics in ai_engine.py
        return user_prompt[:500]


def resolve_provider(provider_name: str | None = None) -> LLMProvider:
    """Resolve an LLM provider from explicit flag or environment variables."""
    choice = (provider_name or os.environ.get("FAVBRAIN_PROVIDER") or "auto").strip().lower()

    if choice == "mock":
        return MockHeuristicProvider()

    if choice == "ollama":
        api_key = os.environ.get("FAVBRAIN_API_KEY") or "ollama"
        base_url = os.environ.get("FAVBRAIN_BASE_URL") or "http://localhost:11434/v1"
        model = os.environ.get("FAVBRAIN_MODEL") or "qwen2.5:14b"
        return OpenAICompatibleProvider(api_key=api_key, base_url=base_url, model=model)

    if choice == "openai":
        api_key = os.environ.get("FAVBRAIN_API_KEY") or os.environ.get("OPENAI_API_KEY") or ""
        if not api_key:
            raise ValueError("OpenAI-compatible provider selected but FAVBRAIN_API_KEY/OPENAI_API_KEY is not set")
        base_url = os.environ.get("FAVBRAIN_BASE_URL") or os.environ.get("OPENAI_BASE_URL") or "https://api.openai.com/v1"
        model = os.environ.get("FAVBRAIN_MODEL") or os.environ.get("OPENAI_MODEL") or "gpt-4o-mini"
        return OpenAICompatibleProvider(api_key=api_key, base_url=base_url, model=model)

    if choice == "anthropic":
        api_key = os.environ.get("ANTHROPIC_API_KEY") or ""
        if not api_key:
            raise ValueError("Anthropic provider selected but ANTHROPIC_API_KEY is not set")
        model = os.environ.get("ANTHROPIC_MODEL") or "claude-3-5-sonnet-latest"
        return AnthropicProvider(api_key=api_key, model=model)

    if choice == "gemini":
        api_key = os.environ.get("GEMINI_API_KEY") or ""
        if not api_key:
            raise ValueError("Gemini provider selected but GEMINI_API_KEY is not set")
        model = os.environ.get("GEMINI_MODEL") or "gemini-2.5-flash"
        return GeminiProvider(api_key=api_key, model=model)

    if choice == "cli":
        cli_cmd = os.environ.get("FAVBRAIN_CLI_CMD") or ""
        if not cli_cmd:
            raise ValueError("CLI provider selected but FAVBRAIN_CLI_CMD is not set")
        return LocalCLIProvider(cli_cmd=cli_cmd)

    if choice == "auto":
        if os.environ.get("FAVBRAIN_API_KEY") or os.environ.get("OPENAI_API_KEY"):
            return resolve_provider("openai")
        if os.environ.get("ANTHROPIC_API_KEY"):
            return resolve_provider("anthropic")
        if os.environ.get("GEMINI_API_KEY"):
            return resolve_provider("gemini")
        if os.environ.get("FAVBRAIN_CLI_CMD"):
            return resolve_provider("cli")
        return MockHeuristicProvider()

    raise ValueError(f"Unknown provider: {provider_name!r}. Choose from auto, ollama, openai, anthropic, gemini, cli, mock.")
