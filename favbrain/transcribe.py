"""Local zero-token transcription: subtitle-first + anti-OOM chunked Whisper pipeline.

Domain: Audio/Video Transcription
IO: Downloads media into a short-lived temp directory, runs local ffmpeg/whisper tools,
    writes atomic .md.gz transcripts, and guarantees 0 MB temp media residue.
"""

from __future__ import annotations

import importlib.util
import re
import shutil
import subprocess
import tempfile
import urllib.request
from pathlib import Path
from typing import Any

from favbrain.config import (
    AUDIO_CHUNK_SECONDS,
    MAX_MEDIA_DOWNLOAD_BYTES,
    MAX_MEDIA_DURATION_SEC,
)
from favbrain.security import USER_AGENT, _SafeRedirectHandler, validate_public_url
from favbrain.storage import StaleClaimError, Storage

TIMECODE_RE = re.compile(
    r"(?:(\d{1,2}):)?(\d{2}):(\d{2})[.,]\d{3}\s*-->\s*(?:(\d{1,2}):)?(\d{2}):(\d{2})[.,]\d{3}"
)
HTML_TAG_RE = re.compile(r"<[^>]+>")


def format_timestamp(seconds: float) -> str:
    total = max(0, int(seconds))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def parse_subtitles_to_markdown(raw_text: str, title: str = "") -> str:
    """Convert SRT or WebVTT subtitles into clean timestamped Markdown paragraphs."""
    lines = raw_text.replace("\r\n", "\n").splitlines()
    entries: list[tuple[str, str]] = []
    current_ts: str | None = None
    buf: list[str] = []

    def flush() -> None:
        nonlocal buf
        if current_ts is not None and buf:
            cleaned = HTML_TAG_RE.sub("", " ".join(buf)).strip()
            cleaned = re.sub(r"\s+", " ", cleaned)
            if cleaned and (not entries or entries[-1][1] != cleaned):
                entries.append((current_ts, cleaned))
        buf = []

    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            flush()
            continue
        if line.upper().startswith(("WEBVTT", "KIND:", "LANGUAGE:", "NOTE")):
            continue
        if line.isdigit() and not buf:
            continue
        m = TIMECODE_RE.search(line)
        if m:
            flush()
            h = int(m.group(1) or 0)
            mm = int(m.group(2))
            ss = int(m.group(3))
            current_ts = format_timestamp(h * 3600 + mm * 60 + ss)
            continue
        if current_ts is not None:
            buf.append(line)
    flush()

    header = f"# Transcript: {title}\n\n" if title else "# Transcript\n\n"
    if not entries:
        return header + raw_text.strip() + "\n"
    body = "\n".join(f"- `[{ts}]` {text}" for ts, text in entries)
    return f"{header}{body}\n"


def detect_local_asr_backend() -> str | None:
    """Detect available local ASR engine in priority order."""
    if importlib.util.find_spec("mlx_whisper") is not None:
        return "mlx_whisper"
    if importlib.util.find_spec("faster_whisper") is not None:
        return "faster_whisper"
    if shutil.which("whisper"):
        return "whisper_cli"
    return None


def _stream_download_media(url: str, dest: Path, max_bytes: int = MAX_MEDIA_DOWNLOAD_BYTES) -> int:
    """SSRF-checked streaming download with strict byte cap."""
    validate_public_url(url)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT}, method="GET")
    opener = urllib.request.build_opener(_SafeRedirectHandler())
    total = 0
    with opener.open(req, timeout=30.0) as resp:
        validate_public_url(resp.geturl())
        with dest.open("wb") as out:
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_bytes:
                    raise ValueError(f"Media download exceeded {max_bytes} byte safety cap")
                out.write(chunk)
    return total


def _probe_duration_sec(media_path: Path) -> float | None:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return None
    proc = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(media_path),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        check=False,
    )
    if proc.returncode != 0:
        return None
    try:
        return float(proc.stdout.strip())
    except ValueError:
        return None


def _split_to_wav_chunks(media_path: Path, chunks_dir: Path, chunk_sec: int = AUDIO_CHUNK_SECONDS) -> list[Path]:
    """Convert media to 16kHz mono WAV and segment into fixed chunks using safe ffmpeg flags."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError(
            "ffmpeg is required for local audio chunking; install ffmpeg "
            "(Windows: 'winget install Gyan.FFmpeg', macOS: 'brew install ffmpeg') and retry."
        )
    pattern = str(chunks_dir / "chunk_%04d.wav")
    cmd = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-protocol_whitelist",
        "file,pipe",
        "-i",
        str(media_path),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-f",
        "segment",
        "-segment_time",
        str(chunk_sec),
        "-c:a",
        "pcm_s16le",
        pattern,
    ]
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=600,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg conversion failed: {proc.stderr.strip()[:300]}")
    return sorted(chunks_dir.glob("chunk_*.wav"))


def _transcribe_wav_chunk(chunk_path: Path, backend: str, offset_sec: int) -> list[str]:
    if backend == "mlx_whisper":
        import mlx_whisper  # type: ignore

        result = mlx_whisper.transcribe(str(chunk_path))
        segments = result.get("segments") or []
        if segments:
            return [
                f"- `[{format_timestamp(offset_sec + float(seg.get('start', 0)))}]` {str(seg.get('text', '')).strip()}"
                for seg in segments
                if str(seg.get("text", "")).strip()
            ]
        text = str(result.get("text", "")).strip()
        return [f"- `[{format_timestamp(offset_sec)}]` {text}"] if text else []

    if backend == "faster_whisper":
        from faster_whisper import WhisperModel  # type: ignore

        model = WhisperModel("small", device="auto", compute_type="int8")
        segments, _ = model.transcribe(str(chunk_path))
        return [
            f"- `[{format_timestamp(offset_sec + float(seg.start))}]` {seg.text.strip()}"
            for seg in segments
            if seg.text.strip()
        ]

    if backend == "whisper_cli":
        whisper_bin = shutil.which("whisper") or "whisper"
        out_dir = chunk_path.parent / f"out_{chunk_path.stem}"
        out_dir.mkdir(exist_ok=True)
        proc = subprocess.run(
            [whisper_bin, str(chunk_path), "--output_format", "txt", "--output_dir", str(out_dir)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=600,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"whisper CLI failed: {proc.stderr.strip()[:200]}")
        txt_file = out_dir / f"{chunk_path.stem}.txt"
        text = txt_file.read_text(encoding="utf-8-sig", errors="replace").strip() if txt_file.is_file() else ""
        return [f"- `[{format_timestamp(offset_sec)}]` {text}"] if text else []

    raise RuntimeError(f"Unsupported ASR backend: {backend}")


def transcribe_media_to_archive(
    storage: Storage,
    item_id: int,
    *,
    title: str = "",
    subtitle_text: str | None = None,
    audio_url: str | None = None,
    local_media_path: Path | None = None,
    transcriber_fn: Any = None,
    expected_claim_token: str | None = None,
) -> dict[str, Any]:
    """Subtitle-first transcription with anti-OOM chunked Whisper fallback and guaranteed cleanup.

    Returns a status dict with keys: ok, method, transcript_path, chars, message.
    """
    # 1. Subtitle-first: zero media download!
    if subtitle_text and subtitle_text.strip():
        md = parse_subtitles_to_markdown(subtitle_text, title=title)
        rel_path = storage.save_transcript(
            item_id,
            md,
            expected_claim_token=expected_claim_token,
        )
        return {
            "ok": True,
            "method": "subtitles",
            "transcript_path": rel_path,
            "chars": len(md),
            "message": "Imported existing subtitles directly (0 MB media downloaded).",
        }

    # 2. Local ASR fallback with guaranteed temp cleanup
    backend = "custom" if transcriber_fn else detect_local_asr_backend()
    if not backend:
        return {
            "ok": False,
            "method": "unavailable",
            "transcript_path": "",
            "chars": 0,
            "message": (
                "No local ASR backend detected. Windows/Linux: run `pip install favbrain[transcribe]` "
                "(faster-whisper) or install `openai-whisper`; macOS Apple Silicon: run `pip install favbrain[apple-silicon]`."
            ),
        }

    if not audio_url and not local_media_path:
        return {
            "ok": False,
            "method": "none",
            "transcript_path": "",
            "chars": 0,
            "message": "No subtitle or audio source available for transcription.",
        }

    if expected_claim_token is not None and not storage.verify_claim_token(item_id, expected_claim_token):
        raise StaleClaimError(
            f"Stale claim token for item {item_id}; refusing local audio download/transcription"
        )

    tmp_dir_obj = tempfile.TemporaryDirectory(prefix="favbrain_media_")
    tmp_dir = Path(tmp_dir_obj.name)
    try:
        if local_media_path:
            media_file = Path(local_media_path).resolve()
        else:
            assert audio_url is not None
            media_file = tmp_dir / "source_media.bin"
            _stream_download_media(audio_url, media_file)

        duration = _probe_duration_sec(media_file)
        if duration is not None and duration > MAX_MEDIA_DURATION_SEC:
            raise ValueError(
                f"Media duration {int(duration)}s exceeds {MAX_MEDIA_DURATION_SEC}s safety cap"
            )

        if transcriber_fn is not None:
            md = str(transcriber_fn(media_file, tmp_dir))
        else:
            chunks_dir = tmp_dir / "chunks"
            chunks_dir.mkdir(exist_ok=True)
            chunks = _split_to_wav_chunks(media_file, chunks_dir, chunk_sec=AUDIO_CHUNK_SECONDS)
            lines: list[str] = [f"# Transcript: {title or f'Item {item_id}'}\n"]
            for idx, chunk in enumerate(chunks):
                if expected_claim_token is not None and not storage.verify_claim_token(item_id, expected_claim_token):
                    raise StaleClaimError(
                        f"Stale claim token for item {item_id}; aborting remaining ASR chunks"
                    )
                offset_sec = idx * AUDIO_CHUNK_SECONDS
                lines.extend(_transcribe_wav_chunk(chunk, backend, offset_sec))
            md = "\n".join(lines).strip() + "\n"

        rel_path = storage.save_transcript(
            item_id,
            md,
            expected_claim_token=expected_claim_token,
        )
        return {
            "ok": True,
            "method": backend,
            "transcript_path": rel_path,
            "chars": len(md),
            "message": f"Transcribed locally via {backend} and cleaned up temporary media.",
        }
    finally:
        # Guarantees 0 MB audio/video residue on disk
        tmp_dir_obj.cleanup()
