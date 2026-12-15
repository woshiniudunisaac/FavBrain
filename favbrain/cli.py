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
from favbrain.ai_engine import distill_skill, process_item, process_pending, summarize_batch_results
from favbrain.config import AppConfig, configure_utf8_stdio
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
    p_add.add_argument("--process", action="store_true", help="Immediately run 4-in-1 AI processing")
    p_add.add_argument("--provider", default=None, help="AI provider: auto|ollama|openai|anthropic|gemini|cli|mock (default: $FAVBRAIN_PROVIDER or auto)")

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
    p_proc = sub.add_parser("process", help="Run 4-in-1 AI pipeline on pending items or a single item")
    p_proc.add_argument("--item-id", type=int, default=None, help="Process a specific item ID")
    p_proc.add_argument("--provider", default=None, help="AI provider: auto|ollama|openai|anthropic|gemini|cli|mock (default: $FAVBRAIN_PROVIDER or auto)")
    p_proc.add_argument("--limit", type=int, default=20, help="Max pending items to process")
    p_proc.add_argument("--no-auto-distill", action="store_true", help="Skip automatic SKILL.md distillation")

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
    sub.add_parser("mcp", help="Run the read-only Model Context Protocol (MCP) server over stdio")

    return parser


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
        MCPServer(Storage(config, read_only=True)).serve_stdio()
        return 0

    storage = Storage(config)

    if args.command == "init":
        print(f"Initialized favbrain workspace at: {config.data_dir}")
        print(f"  Database:    {config.db_path}")
        print(f"  Transcripts: {config.transcripts_dir}")
        print(f"  Skills:      {config.skills_dir}")
        if args.demo:
            info = seed_demo_data(storage, lang=args.lang)
            print(f"Seeded {info['seeded_items']} demo stashes ({info['lang']}) and distilled skill '{info['demo_skill_slug']}'.")
            print(f"  Exported SKILL.md: {info['demo_skill_path']}")
            if args.lang == "zh":
                print("Next: run `favbrain serve` and open http://127.0.0.1:8765/?lang=zh")
            else:
                print("Next: run `favbrain serve` and open http://127.0.0.1:8765")
        return 0

    if args.command == "add":
        res = ingest_url(storage, args.url, fetch_network=not args.no_fetch, title_override=args.title)
        item = res["item"]
        verb = "Added" if res["created"] else "Updated"
        print(f"{verb} item #{item['id']} [{item['platform']}]: {item['title']}")
        if res.get("hint"):
            print(f"Hint: {res['hint']}")
        if args.process:
            proc = process_item(storage, item["id"], provider_name=args.provider)
            status = (proc.get("item") or {}).get("status", "unknown")
            if status != "processed" or proc.get("error"):
                print(
                    f"Warning: item #{item['id']} finished with status={status}: {proc.get('error') or 'incomplete processing'}",
                    file=sys.stderr,
                )
                return 1
            print(f"Processed #{item['id']} via {proc['provider']} (route={proc['route']}).")
            if proc.get("skill"):
                print(f"Distilled SKILL.md: {proc['skill']['export_path']}")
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
        from_json = Path(args.from_json) if args.from_json else None
        res = import_github(storage, from_json=from_json, limit=args.limit, fetch_readme=args.fetch_readme)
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
        if args.item_id is not None:
            res = process_item(
                storage,
                args.item_id,
                provider_name=args.provider,
                auto_distill=not args.no_auto_distill,
            )
            status = (res.get("item") or {}).get("status", "unknown")
            if status != "processed" or res.get("error"):
                print(
                    f"Error: item #{args.item_id} finished with status={status}: {res.get('error') or 'incomplete processing'}",
                    file=sys.stderr,
                )
                return 1
            print(f"Processed item #{args.item_id} via {res['provider']} (route={res['route']}).")
            if res.get("skill"):
                print(f"  Distilled SKILL.md -> {res['skill']['export_path']}")
            return 0
        else:
            results = process_pending(
                storage,
                provider_name=args.provider,
                limit=args.limit,
                auto_distill=not args.no_auto_distill,
            )
            counts = summarize_batch_results(results)
            print(
                f"Batch process complete: total={counts['total']}, "
                f"succeeded={counts['succeeded']}, partial={counts['partial']}, failed={counts['failed']}."
            )
            if counts["partial"] > 0 or counts["failed"] > 0:
                print(
                    "Some items finished with partial or failed status; inspect item errors and retry.",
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
        items = storage.list_items(query=args.query, platform=args.platform, limit=args.limit)
        skills = storage.list_skills(query=args.query, limit=args.limit)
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
