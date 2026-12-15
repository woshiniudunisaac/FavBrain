"""Read-only Model Context Protocol (MCP) JSON-RPC 2.0 server over stdio.

Domain: Agent Integration (MCP)
IO: Reads JSON-RPC 2.0 requests from stdin, queries local SQLite Storage (read-only),
    and writes JSON-RPC 2.0 responses to stdout.
"""

from __future__ import annotations

import json
import sys
from typing import Any, BinaryIO

from favbrain import __version__
from favbrain.config import configure_utf8_stdio
from favbrain.storage import Storage

MCP_PROTOCOL_VERSION = "2024-11-05"

TOOLS_SPEC: list[dict[str, Any]] = [
    {
        "name": "search_stashes",
        "description": "Search locally stashed bookmarks, articles, videos, podcasts, and GitHub repos using SQLite FTS5.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Full-text search query"},
                "platform": {
                    "type": "string",
                    "description": "Optional platform filter: xiaohongshu, douyin, bilibili, podcast, github, web, youtube, x",
                },
                "folder": {"type": "string", "description": "Optional folder slug filter"},
                "limit": {"type": "integer", "description": "Max results (default 15, max 50)", "default": 15},
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_stash_detail",
        "description": "Retrieve full structured notes, fact-check audit, breakdown, and archived transcript for a stashed item.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "item_id": {"type": "integer", "description": "Numeric item ID"},
            },
            "required": ["item_id"],
        },
    },
    {
        "name": "list_folders",
        "description": "List all local folders with item counts, unread counts, and distilled skill counts.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "list_skills",
        "description": "List distilled standalone Agent Skills (SKILL.md) stored locally.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Optional filter keyword"},
            },
        },
    },
    {
        "name": "get_skill_markdown",
        "description": "Fetch the complete standalone SKILL.md content and local export path for a distilled skill by slug.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "slug": {"type": "string", "description": "Skill slug (kebab-case)"},
            },
            "required": ["slug"],
        },
    },
]


class MCPServer:
    """Read-only MCP JSON-RPC 2.0 request dispatcher."""

    def __init__(self, storage: Storage) -> None:
        self.storage = storage

    def handle_request(self, req: Any) -> dict[str, Any] | None:
        if not isinstance(req, dict):
            return {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32600, "message": "Invalid Request: JSON-RPC payload must be an object"},
            }
        method = req.get("method")
        if not isinstance(method, str) or not method:
            return {
                "jsonrpc": "2.0",
                "id": req.get("id"),
                "error": {"code": -32600, "message": "Invalid Request: missing or non-string 'method'"},
            }
        req_id = req.get("id")
        params = req.get("params") if isinstance(req.get("params"), dict) else {}

        # Notifications have no id and must not receive a response
        if method and method.startswith("notifications/"):
            return None

        try:
            if method == "initialize":
                result = {
                    "protocolVersion": MCP_PROTOCOL_VERSION,
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "favbrain", "version": __version__},
                }
                return {"jsonrpc": "2.0", "id": req_id, "result": result}

            if method == "ping":
                return {"jsonrpc": "2.0", "id": req_id, "result": {}}

            if method == "tools/list":
                return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS_SPEC}}

            if method == "tools/call":
                name = str(params.get("name") or "")
                arguments = params.get("arguments") or {}
                tool_result = self._call_tool(name, arguments)
                return {"jsonrpc": "2.0", "id": req_id, "result": tool_result}

            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32603, "message": str(exc)},
            }

    def _call_tool(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        if name == "search_stashes":
            query = str(args.get("query") or "").strip()
            platform = str(args.get("platform") or "").strip() or None
            folder = str(args.get("folder") or "").strip() or None
            limit = max(1, min(int(args.get("limit") or 15), 50))
            items = self.storage.list_items(
                query=query,
                platform=platform,
                folder_slug=folder,
                limit=limit,
            )
            payload = {"query": query, "count": len(items), "items": items}
            return {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False, indent=2)}]}

        if name == "get_stash_detail":
            item_id = int(args["item_id"])
            item = self.storage.get_item(item_id, include_transcript=True)
            if not item:
                return {
                    "isError": True,
                    "content": [{"type": "text", "text": f"Item {item_id} not found."}],
                }
            skill = self.storage.get_skill_by_item(item_id)
            item["skill"] = skill
            return {"content": [{"type": "text", "text": json.dumps(item, ensure_ascii=False, indent=2)}]}

        if name == "list_folders":
            folders = self.storage.list_folders()
            return {"content": [{"type": "text", "text": json.dumps({"folders": folders}, ensure_ascii=False, indent=2)}]}

        if name == "list_skills":
            q = str(args.get("query") or "").strip() or None
            skills = self.storage.list_skills(query=q)
            compact = [
                {
                    "slug": s["slug"],
                    "name": s["name"],
                    "description": s["description"],
                    "export_path": s["export_path"],
                    "item_id": s["item_id"],
                }
                for s in skills
            ]
            return {"content": [{"type": "text", "text": json.dumps({"skills": compact}, ensure_ascii=False, indent=2)}]}

        if name == "get_skill_markdown":
            slug = str(args.get("slug") or "").strip()
            skill = self.storage.get_skill_by_slug(slug)
            if not skill:
                return {
                    "isError": True,
                    "content": [{"type": "text", "text": f"Skill '{slug}' not found."}],
                }
            return {"content": [{"type": "text", "text": skill["markdown"]}]}

        return {
            "isError": True,
            "content": [{"type": "text", "text": f"Unknown tool: {name}"}],
        }

    def serve_stdio(self, stdin: BinaryIO | None = None, stdout: BinaryIO | None = None) -> None:
        """Serve JSON-RPC 2.0 over stdio (supports newline-delimited JSON and Content-Length framing)."""
        if stdin is None or stdout is None:
            configure_utf8_stdio()
        in_stream = stdin or sys.stdin.buffer
        out_stream = stdout or sys.stdout.buffer

        while True:
            line = in_stream.readline()
            if not line:
                break
            stripped = line.strip()
            if not stripped:
                continue

            use_content_length = False
            if stripped.lower().startswith(b"content-length:"):
                use_content_length = True
                length = int(stripped.split(b":", 1)[1].strip())
                # Consume remaining headers until blank line
                while True:
                    hdr = in_stream.readline()
                    if not hdr or hdr in (b"\r\n", b"\n"):
                        break
                raw_msg = in_stream.read(length)
            else:
                raw_msg = stripped

            try:
                req = json.loads(raw_msg.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                err_resp = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": f"Parse error: {exc}"},
                }
                self._write_message(out_stream, err_resp, framed=use_content_length)
                continue

            resp = self.handle_request(req)
            if resp is not None:
                self._write_message(out_stream, resp, framed=use_content_length)

    @staticmethod
    def _write_message(out_stream: BinaryIO, payload: dict[str, Any], *, framed: bool = False) -> None:
        encoded = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        if framed:
            header = f"Content-Length: {len(encoded)}\r\n\r\n".encode("ascii")
            out_stream.write(header + encoded)
        else:
            out_stream.write(encoded + b"\n")
        out_stream.flush()
