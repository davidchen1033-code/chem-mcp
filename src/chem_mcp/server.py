"""Minimal stdio MCP server for chem-mcp."""

from __future__ import annotations

import json
import sys
from typing import Any

from chem_mcp.tools import call_tool, get_tools, tool_exists

JSONRPC_VERSION = "2.0"
SERVER_NAME = "chem-mcp"
SERVER_VERSION = "0.1.0"
PROTOCOL_VERSION = "2025-03-26"


def main() -> int:
    """Run the stdio MCP server loop."""
    while True:
        message = _read_message()
        if message is None:
            return 0

        if "method" in message:
            response = _handle_request(message)
            if response is not None and "id" in message:
                _write_message(response)
        elif "id" in message:
            response = _error_response(message["id"], -32600, "Invalid request.")
            _write_message(response)


def _handle_request(message: dict[str, Any]) -> dict[str, Any] | None:
    method = message.get("method")
    request_id = message.get("id")
    params = message.get("params", {})

    if method == "initialize":
        return _result_response(
            request_id,
            {
                "protocolVersion": PROTOCOL_VERSION,
                "serverInfo": {
                    "name": SERVER_NAME,
                    "version": SERVER_VERSION,
                },
                "capabilities": {
                    "tools": {
                        "listChanged": False,
                    }
                },
                "instructions": (
                    "chem-mcp is a Windows-first local chemistry MCP server. "
                    "Prefer Origin tools for charting and data workflows. "
                    "Prefer ChemDraw tools for structure IO and CDXML export. "
                    "Call origin_detect or chemdraw_detect before dependent tools "
                    "when software availability is uncertain."
                ),
            },
        )

    if method == "notifications/initialized":
        return None

    if method == "ping":
        return _result_response(request_id, {})

    if method == "tools/list":
        return _result_response(request_id, {"tools": get_tools()})

    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments")
        if not isinstance(name, str) or not tool_exists(name):
            return _result_response(
                request_id,
                {
                    "content": [
                        {
                            "type": "text",
                            "text": f"Unknown tool '{name}'.",
                        }
                    ],
                    "structuredContent": {
                        "ok": False,
                        "error_code": "UNKNOWN_TOOL",
                        "message": f"Unknown tool '{name}'.",
                    },
                    "isError": True,
                },
            )

        ok, structured, summary = call_tool(name, arguments if isinstance(arguments, dict) else {})
        return _result_response(
            request_id,
            {
                "content": [
                    {
                        "type": "text",
                        "text": summary,
                    }
                ],
                "structuredContent": structured,
                "isError": not ok,
            },
        )

    return _error_response(request_id, -32601, f"Method not found: {method}")


def _read_message() -> dict[str, Any] | None:
    headers: dict[str, str] = {}
    while True:
        line = sys.stdin.buffer.readline()
        if not line:
            return None
        if line in (b"\r\n", b"\n"):
            break
        decoded = line.decode("utf-8").strip()
        if ":" not in decoded:
            continue
        key, value = decoded.split(":", 1)
        headers[key.strip().lower()] = value.strip()

    content_length = headers.get("content-length")
    if content_length is None:
        return None

    body = sys.stdin.buffer.read(int(content_length))
    if not body:
        return None
    return json.loads(body.decode("utf-8"))


def _write_message(payload: dict[str, Any]) -> None:
    raw = json.dumps(payload, ensure_ascii=True).encode("utf-8")
    sys.stdout.buffer.write(f"Content-Length: {len(raw)}\r\n\r\n".encode("ascii"))
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()


def _result_response(request_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {
        "jsonrpc": JSONRPC_VERSION,
        "id": request_id,
        "result": result,
    }


def _error_response(request_id: Any, code: int, message: str) -> dict[str, Any]:
    return {
        "jsonrpc": JSONRPC_VERSION,
        "id": request_id,
        "error": {
            "code": code,
            "message": message,
        },
    }


if __name__ == "__main__":
    raise SystemExit(main())
