# Contributing to FavBrain

Thank you for your interest in contributing to **FavBrain** (`favbrain`)!

## Development Setup

```bash
git clone https://github.com/woshiniudunisaac/FavBrain.git
cd FavBrain
python3 -m unittest discover -s tests -v
```

Core runtime has **zero external dependencies** (Python 3.11+ stdlib only). Please keep core modules lightweight and cross-platform (macOS, Linux, Windows).

## Security & Compliance Guidelines

- **No unofficial scraping hacks**: Never add browser cookie extractors, CAPTCHA bypasses, or undocumented private API scrapers.
- **SSRF protection**: All outbound URL fetches must go through `favbrain.security.safe_fetch_bytes` / `validate_public_url`.
- **Safe archives & UI**: Preserve path-traversal checks, the 4 MiB transcript decompression cap, parameterized SQL queries, and XSS-safe rendering in `favbrain/web/app.js`.
- **No personal data in commits**: Never commit `.env`, `.sqlite3`, or private bookmark exports.

## Submitting a Pull Request

1. Fork the repository and create a feature branch.
2. Add or update unit/integration tests under `tests/`.
3. Verify `python3 -m unittest discover -s tests -v` passes with 0 failures.
4. Keep PRs focused and include a short summary of what changed and how it was tested.
