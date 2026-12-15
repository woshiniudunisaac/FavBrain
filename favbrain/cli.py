"""Command-line interface for favbrain.

Domain: CLI Entrypoint
IO: Dispatches subcommands to local SQLite Storage, importers, AI pipeline, HTTP server, and MCP stdio server.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from favbrain import __version__
from favbrain.ai_engine import (
    distill_skill,
    process_item,
    process_queue,
    summarize_batch_results,
)
from favbrain.config import AppConfig, configure_utf8_stdio, validate_limit
from favbrain.demo import seed_demo_data
from favbrain.ingest import (
    import_bookmarks_html,
    import_douyin_json,
    import_github,
    import_inbox,
    import_markdown,
    import_x_json,
    ingest_url,
)
from favbrain.mcp_server import MCPServer
from favbrain.patterns import list_patterns, load_pattern
from favbrain.server import create_server
from favbrain.storage import Storage


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="favbrain",
        description="Local AI-Native Bookmark-to-Skill Workbench (SQLite FTS5 + SKILL.md + MCP).",
    )
    parser.add_argument("--version", action="version", version=f"favbrain {__version__}")
    parser.add_argument(
        "--data-dir",
        type=str,
        default=None,
        help="Override local data directory (default: $FAVBRAIN_HOME or ~/.favbrain)",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    # init
    p_init = sub.add_parser("init", help="Initialize local SQLite database and directories")
    p_init.add_argument("--demo", action="store_true", help="Seed 3 realistic demo stashes & 1 distilled SKILL.md")
    p_init.add_argument(
        "--lang",
        choices=("en", "zh"),
        default="en",
        help="Demo dataset language when --demo is passed: en (default) or zh",
    )

    # add
    p_add = sub.add_parser("add", help="Add a single public URL (SSRF-checked)")
    p_add.add_argument("url", help="Public http(s) URL to stash")
    p_add.add_argument("--title", default="", help="Optional title override")
    p_add.add_argument("--no-fetch", action="store_true", help="Save URL metadata without network fetch")
    p_add.add_argument("--queue", action="store_true", help="Fast-capture into queue (status=queued) without blocking on fetch/AI")
    p_add.add_argument("--process", action="store_true", help="Immediately run AI processing")
    p_add.add_argument("--pattern", default=None, help="Pattern name (default, extract_wisdom, viral_teardown, fact_check, skill_distill, or custom)")
    p_add.add_argument("--provider", default=None, help="AI provider: auto|ollama|openai|anthropic|gemini|cli|mock (default: $FAVBRAIN_PROVIDER or auto)")

    # patterns
    p_pat = sub.add_parser("patterns", help="List built-in and custom ~/.favbrain/patterns/*.md patterns")
    p_pat.add_argument("--json", dest="as_json", action="store_true", help="Output raw JSON")

    # queue
    p_queue = sub.add_parser("queue", help="Inspect queued, processing, and failed items")
    p_queue.add_argument("--limit", type=int, default=50, help="Max items per group (default 50)")
    p_queue.add_argument("--json", dest="as_json", action="store_true", help="Output raw JSON")

    # analyze
    p_ana = sub.add_parser("analyze", help="Run a specific Pattern pipeline on an existing item")
    p_ana.add_argument("item_id", type=int, help="Numeric item ID")
    p_ana.add_argument("--pattern", default="default", help="Pattern name (default: default)")
    p_ana.add_argument("--provider", default=None, help="AI provider: auto|ollama|openai|anthropic|gemini|cli|mock")
    p_ana.add_argument("--no-auto-distill", action="store_true", help="Skip automatic SKILL.md distillation (note: --pattern skill_distill always distills)")

    # importers
    p_bm = sub.add_parser("import-bookmarks", help="Import Chrome/Safari/Edge Netscape bookmarks HTML")
    p_bm.add_argument("file", help="Path to exported bookmarks.html")

    p_x = sub.add_parser("import-x", help="Import offline X/Twitter bookmarks JSON")
    p_x.add_argument("file", help="Path to exported X bookmarks JSON")

    p_gh = sub.add_parser("import-github", help="Import GitHub Starred repos via official `gh` CLI or JSON")
    p_gh.add_argument("--from-json", default=None, help="Offline JSON file instead of calling `gh` CLI")
    p_gh.add_argument("--limit", type=int, default=100, help="Max repos to import (default 100)")
    p_gh.add_argument("--fetch-readme", action="store_true", help="Fetch repository README via `gh api`")

    p_dy = sub.add_parser("import-douyin-json", help="Import official douyin-open-cli JSON export")
    p_dy.add_argument("file", help="Path to douyin-open-cli JSON file")

    p_md = sub.add_parser("import-markdown", help="Import URLs or notes from a Markdown file")
    p_md.add_argument("file", help="Path to .md file")

    p_inbox = sub.add_parser("import-inbox", help="Import all .md files from a local drop folder")
    p_inbox.add_argument("dir", help="Path to inbox directory")

    # process
    p_proc = sub.add_parser("process", help="Run AI pipeline on queued items or a single item")
    p_proc.add_argument("--item-id", type=int, default=None, help="Process a specific item ID")
    p_proc.add_argument("--provider", default=None, help="AI provider: auto|ollama|openai|anthropic|gemini|cli|mock (default: $FAVBRAIN_PROVIDER or auto)")
    p_proc.add_argument("--limit", type=int, default=20, help="Max queued items to process")
    p_proc.add_argument("--retry-failed", action="store_true", help="Also retry failed and partial items in queue")
    p_proc.add_argument("--pattern", default=None, help="Override Pattern name for processed items")
    p_proc.add_argument("--no-auto-distill", action="store_true", help="Skip automatic SKILL.md distillation (note: --pattern skill_distill always distills)")

    # distill
    p_dist = sub.add_parser("distill", help="Distill a stashed item into a standalone SKILL.md")
    p_dist.add_argument("item_id", type=int, help="Numeric item ID")
    p_dist.add_argument("--provider", default=None, help="AI provider: auto|ollama|openai|anthropic|gemini|cli|mock (default: $FAVBRAIN_PROVIDER or auto)")
    p_dist.add_argument("--export-dir", default=None, help="Custom directory to export <slug>/SKILL.md")

    # search
    p_search = sub.add_parser("search", help="Full-text FTS5 search across stashes and skills")
    p_search.add_argument("query", help="Search query")
    p_search.add_argument("--platform", default=None, help="Filter by platform")
    p_search.add_argument("--limit", type=int, default=15, help="Max results")
    p_search.add_argument("--json", dest="as_json", action="store_true", help="Output raw JSON")

    # serve
    p_serve = sub.add_parser("serve", help="Start the local Web Workbench HTTP server")
    p_serve.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    p_serve.add_argument("--port", type=int, default=8765, help="Bind port (default: 8765)")
    p_serve.add_argument("--provider", default=None, help="Default AI provider for UI actions (default: $FAVBRAIN_PROVIDER or auto)")

    # mcp
    p_mcp = sub.add_parser("mcp", help="Run the Model Context Protocol (MCP) server over stdio")
    p_mcp.add_argument("--allow-write", action="store_true", help="Allow MCP process_queue tool to process queued items")
    p_mcp.add_argument("--provider", default=None, help="Default AI provider when --allow-write is enabled")

    return parser


def _is_ready_status(status: str | None) -> bool:
    return (status or "") in ("ready", "processed")


def main(argv: Sequence[str] | None = None) -> int:
    configure_utf8_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    config = AppConfig.from_env(args.data_dir)
    if args.command == "mcp":
        if not config.db_path.is_file():
            print(
                f"Error: favbrain database not found at {config.db_path}. Run `favbrain init` first.",
                file=sys.stderr,
            )
            return 1
        MCPServer(
            Storage(config, read_only=not args.allow_write),
            provider_name=args.provider,
        ).serve_stdio()
        return 0

    storage = Storage(config)

    if args.command == "init":
        print(f"Initialized favbrain workspace at: {config.data_dir}")
        print(f"  Database:    {config.db_path}")
        print(f"  Transcripts: {config.transcripts_dir}")
        print(f"  Skills:      {config.skills_dir}")
        print(f"  Patterns:    {config.patterns_dir}")
        if args.demo:
            info = seed_demo_data(storage, lang=args.lang)
            print(f"Seeded {info['seeded_items']} demo stashes ({info['lang']}) and distilled skill '{info['demo_skill_slug']}'.")
            print(f"  Exported SKILL.md: {info['demo_skill_path']}")
            if args.lang == "zh":
                print("Next: run `favbrain serve` and open http://127.0.0.1:8765/?lang=zh")
            else:
                print("Next: run `favbrain serve` and open http://127.0.0.1:8765")
        return 0

    if args.command == "patterns":
        items = [p.to_dict() for p in list_patterns(config.patterns_dir)]
        if args.as_json:
            print(json.dumps({"patterns": items, "patterns_dir": str(config.patterns_dir)}, ensure_ascii=False, indent=2))
            return 0
        print(f"Available Patterns ({len(items)}, custom dir: {config.patterns_dir}):")
        for p in items:
            print(f"  [{p['source']}] {p['name']} — {p['description']}")
        return 0

    if args.command == "queue":
        try:
            limit = validate_limit(args.limit, default=50, minimum=1, maximum=200, field_name="--limit")
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2
        summary = storage.get_queue_summary(limit=limit)
        if args.as_json:
            print(json.dumps(summary, ensure_ascii=False, indent=2))
            return 0
        c = summary["counts"]
        print(
            f"Queue summary: queued={c['queued']}, processing={c['processing']}, "
            f"ready={c['ready']}, partial={c['partial']}, failed={c['failed']} (total={c['total']})"
        )
        if summary["queued_items"]:
            print("\nQueued:")
            for it in summary["queued_items"]:
                print(f"  #{it['id']} [{it['platform']}] ({it['pattern']}) {it['title']}")
        if summary["failed_items"]:
            print("\nFailed:")
            for it in summary["failed_items"]:
                print(f"  #{it['id']} [{it['platform']}] ({it['pattern']}) {it['title']} — {it['last_error']}")
        if summary["partial_items"]:
            print("\nPartial (distill incomplete):")
            for it in summary["partial_items"]:
                print(f"  #{it['id']} [{it['platform']}] ({it['pattern']}) {it['title']} — {it['last_error']}")
        return 0

    if args.command == "add":
        if args.queue and args.process:
            print("Error: --queue and --process cannot be used together.", file=sys.stderr)
            return 2
        validated_pattern: str | None = None
        if args.pattern is not None:
            try:
                validated_pattern = load_pattern(args.pattern, patterns_dir=config.patterns_dir).name
            except ValueError as exc:
                print(f"Error: {exc}", file=sys.stderr)
                return 1
        res = ingest_url(
            storage,
            args.url,
            fetch_network=not args.no_fetch,
            title_override=args.title,
            pattern=validated_pattern,
            enqueue=args.queue,
        )
        item = res["item"]
        if args.queue:
            if res.get("already_processing"):
                print(f"Item #{item['id']} [{item['platform']}] is currently processing; left untouched.")
                return 0
            print(f"Queued item #{item['id']} [{item['platform']}] (pattern={item['pattern']}, status={item['status']}): {item['title']}")
            return 0
        verb = "Added" if res["created"] else "Updated"
        print(f"{verb} item #{item['id']} [{item['platform']}]: {item['title']}")
        if res.get("hint"):
            print(f"Hint: {res['hint']}")
        if args.process:
            proc = process_item(
                storage,
                item["id"],
                provider_name=args.provider,
                pattern=validated_pattern,
            )
            status = (proc.get("item") or {}).get("status", "unknown")
            if not _is_ready_status(status) or proc.get("error"):
                print(
                    f"Warning: item #{item['id']} finished with status={status}: {proc.get('error') or 'incomplete processing'}",
                    file=sys.stderr,
                )
                return 1
            print(f"Processed #{item['id']} via {proc['provider']} (pattern={proc['pattern']}, route={proc['route']}).")
            if proc.get("skill"):
                print(f"Distilled SKILL.md: {proc['skill']['export_path']}")
        return 0

    if args.command == "analyze":
        try:
            res = process_item(
                storage,
                args.item_id,
                provider_name=args.provider,
                pattern=args.pattern,
                auto_distill=not args.no_auto_distill,
            )
        except (KeyError, ValueError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        status = (res.get("item") or {}).get("status", "unknown")
        if not _is_ready_status(status) or res.get("error"):
            print(
                f"Error: item #{args.item_id} finished with status={status}: {res.get('error') or 'incomplete processing'}",
                file=sys.stderr,
            )
            return 1
        print(
            f"Analyzed item #{args.item_id} with pattern={res['pattern']} "
            f"via {res['provider']} (route={res['route']}, status={status})."
        )
        if res.get("skill"):
            print(f"  Distilled SKILL.md -> {res['skill']['export_path']}")
        return 0

    if args.command == "import-bookmarks":
        res = import_bookmarks_html(storage, Path(args.file))
        print(f"Imported bookmarks HTML: added={res['added']}, updated={res['updated']}, total={res['total']}")
        return 0

    if args.command == "import-x":
        res = import_x_json(storage, Path(args.file))
        print(f"Imported X JSON: added={res['added']}, updated={res['updated']}, total={res['total']}")
        return 0

    if args.command == "import-github":
        try:
            limit = validate_limit(args.limit, default=100, minimum=1, maximum=1000, field_name="--limit")
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2
        from_json = Path(args.from_json) if args.from_json else None
        res = import_github(storage, from_json=from_json, limit=limit, fetch_readme=args.fetch_readme)
        print(f"Imported GitHub stars: added={res['added']}, updated={res['updated']}, total={res['total']}")
        return 0

    if args.command == "import-douyin-json":
        res = import_douyin_json(storage, Path(args.file))
        print(f"Imported Douyin official JSON: added={res['added']}, updated={res['updated']}, total={res['total']}")
        return 0

    if args.command == "import-markdown":
        res = import_markdown(storage, Path(args.file))
        print(f"Imported Markdown: added={res['added']}, updated={res['updated']}, total={res['total']}")
        return 0

    if args.command == "import-inbox":
        res = import_inbox(storage, Path(args.dir))
        print(f"Imported Inbox directory: added={res['added']}, updated={res['updated']}, total={res['total']}")
        return 0

    if args.command == "process":
        validated_pattern: str | None = None
        if args.pattern is not None:
            try:
                validated_pattern = load_pattern(args.pattern, patterns_dir=config.patterns_dir).name
            except ValueError as exc:
                print(f"Error: {exc}", file=sys.stderr)
                return 1
        if args.item_id is not None:
            try:
                res = process_item(
                    storage,
                    args.item_id,
                    provider_name=args.provider,
                    pattern=validated_pattern,
                    auto_distill=not args.no_auto_distill,
                )
            except (KeyError, ValueError) as exc:
                print(f"Error: {exc}", file=sys.stderr)
                return 1
            status = (res.get("item") or {}).get("status", "unknown")
            if not _is_ready_status(status) or res.get("error"):
                print(
                    f"Error: item #{args.item_id} finished with status={status}: {res.get('error') or 'incomplete processing'}",
                    file=sys.stderr,
                )
                return 1
            print(
                f"Processed item #{args.item_id} via {res['provider']} "
                f"(pattern={res['pattern']}, route={res['route']}, status={status})."
            )
            if res.get("skill"):
                print(f"  Distilled SKILL.md -> {res['skill']['export_path']}")
            return 0
        else:
            try:
                limit = validate_limit(args.limit, default=20, minimum=1, maximum=200, field_name="--limit")
            except ValueError as exc:
                print(f"Error: {exc}", file=sys.stderr)
                return 2
            results = process_queue(
                storage,
                provider_name=args.provider,
                limit=limit,
                retry_failed=args.retry_failed,
                pattern=validated_pattern,
                auto_distill=not args.no_auto_distill,
            )
            counts = summarize_batch_results(results)
            print(
                f"Batch process complete: total={counts['total']}, "
                f"succeeded={counts['succeeded']}, partial={counts['partial']}, failed={counts['failed']}."
            )
            if counts["partial"] > 0 or counts["failed"] > 0:
                print(
                    "Some items finished with partial or failed status; inspect `favbrain queue` and retry with `--retry-failed`.",
                    file=sys.stderr,
                )
                return 1
            return 0

    if args.command == "distill":
        export_dir = Path(args.export_dir) if args.export_dir else None
        skill = distill_skill(storage, args.item_id, provider_name=args.provider, export_dir=export_dir)
        print(f"Distilled skill '{skill['slug']}' -> {skill['export_path']}")
        return 0

    if args.command == "search":
        try:
            limit = validate_limit(args.limit, default=15, minimum=1, maximum=200, field_name="--limit")
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2
        items = storage.list_items(query=args.query, platform=args.platform, limit=limit)
        skills = storage.list_skills(query=args.query, limit=limit)
        if args.as_json:
            print(json.dumps({"query": args.query, "items": items, "skills": skills}, ensure_ascii=False, indent=2))
            return 0
        print(f"Search results for '{args.query}' ({len(items)} stashes, {len(skills)} skills):")
        for it in items:
            skill_tag = " [⚡ Skill]" if it["has_skill"] else ""
            print(f"  #{it['id']} [{it['platform']}] {it['title']}{skill_tag}")
            print(f"      {it['url']}")
        for sk in skills:
            print(f"  ⚡ Skill: {sk['slug']} — {sk['description'][:90]}")
            print(f"      {sk['export_path']}")
        return 0

    if args.command == "serve":
        server = create_server(storage, host=args.host, port=args.port, provider_name=args.provider)
        print(f"favbrain workbench listening on http://{args.host}:{args.port}")
        print(f"Workspace: {config.data_dir}")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down favbrain server.")
        finally:
            server.server_close()
        return 0

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
