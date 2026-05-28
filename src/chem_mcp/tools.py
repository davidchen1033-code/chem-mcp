"""Tool definitions for the minimal chem-mcp server."""

from __future__ import annotations

import platform
from pathlib import Path
from typing import Any

from chem_mcp.origin_driver import OriginError, detect_origin, import_file as origin_import_file


ToolMap = dict[str, dict[str, Any]]


SERVER_HEALTH_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {},
    "additionalProperties": False,
}

ORIGIN_DETECT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {},
    "additionalProperties": False,
}

ORIGIN_IMPORT_FILE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "input_path": {"type": "string"},
        "project_name": {
            "type": "string",
            "description": "Backward-compatible alias for the Origin workbook name.",
        },
        "book_name": {"type": "string"},
        "worksheet_name": {"type": "string"},
        "format_hint": {
            "type": "string",
            "enum": ["auto", "csv", "xlsx", "txt", "dat"],
        },
    },
    "required": ["input_path"],
    "additionalProperties": False,
}

ORIGIN_RUN_TEMPLATE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "template_path": {"type": "string"},
        "project_name": {"type": "string"},
        "worksheet_name": {"type": "string"},
        "output_folder": {"type": "string"},
    },
    "required": ["template_path"],
    "additionalProperties": False,
}

ORIGIN_EXPORT_GRAPH_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "graph_name": {"type": "string"},
        "output_path": {"type": "string"},
        "format": {"type": "string", "enum": ["png", "svg", "pdf", "emf"]},
        "dpi": {"type": "integer", "minimum": 72, "maximum": 1200},
    },
    "required": ["output_path", "format"],
    "additionalProperties": False,
}

CHEMDRAW_DETECT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {},
    "additionalProperties": False,
}

CHEMDRAW_OPEN_STRUCTURE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "input_path": {"type": "string"},
        "input_format": {
            "type": "string",
            "enum": ["auto", "cdxml", "cdx", "mol", "sdf", "smiles"],
        },
    },
    "required": ["input_path"],
    "additionalProperties": False,
}

CHEMDRAW_EXPORT_CDXML_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "document_id": {"type": "string"},
        "input_path": {"type": "string"},
        "output_path": {"type": "string"},
    },
    "required": ["output_path"],
    "additionalProperties": False,
}

CHEMDRAW_CONVERT_FORMAT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "input_path": {"type": "string"},
        "output_path": {"type": "string"},
        "input_format": {"type": "string"},
        "output_format": {
            "type": "string",
            "enum": ["cdxml", "mol", "sdf", "smiles", "svg", "png"],
        },
    },
    "required": ["input_path", "output_path", "output_format"],
    "additionalProperties": False,
}


TOOLS: list[dict[str, Any]] = [
    {
        "name": "server_health",
        "title": "Server Health",
        "description": "Report chem-mcp status, host platform, and enabled backends.",
        "inputSchema": SERVER_HEALTH_SCHEMA,
    },
    {
        "name": "origin_detect",
        "title": "Detect Origin",
        "description": "Check whether Origin is installed and which automation backend is available.",
        "inputSchema": ORIGIN_DETECT_SCHEMA,
    },
    {
        "name": "origin_import_file",
        "title": "Import File Into Origin",
        "description": "Import a local data file into a new Origin workbook.",
        "inputSchema": ORIGIN_IMPORT_FILE_SCHEMA,
    },
    {
        "name": "origin_run_template",
        "title": "Run Origin Template",
        "description": "Apply an Origin analysis or plotting template to an imported dataset.",
        "inputSchema": ORIGIN_RUN_TEMPLATE_SCHEMA,
    },
    {
        "name": "origin_export_graph",
        "title": "Export Origin Graph",
        "description": "Export a named or active Origin graph to an image or vector file.",
        "inputSchema": ORIGIN_EXPORT_GRAPH_SCHEMA,
    },
    {
        "name": "chemdraw_detect",
        "title": "Detect ChemDraw",
        "description": "Check whether ChemDraw is installed and report the current support level.",
        "inputSchema": CHEMDRAW_DETECT_SCHEMA,
    },
    {
        "name": "chemdraw_open_structure",
        "title": "Open Structure",
        "description": "Load a chemistry structure file into the ChemDraw workflow layer.",
        "inputSchema": CHEMDRAW_OPEN_STRUCTURE_SCHEMA,
    },
    {
        "name": "chemdraw_export_cdxml",
        "title": "Export CDXML",
        "description": "Export a loaded structure or input file to CDXML.",
        "inputSchema": CHEMDRAW_EXPORT_CDXML_SCHEMA,
    },
    {
        "name": "chemdraw_convert_format",
        "title": "Convert Structure Format",
        "description": "Convert structure data between supported chemistry formats.",
        "inputSchema": CHEMDRAW_CONVERT_FORMAT_SCHEMA,
    },
]


TOOL_BY_NAME: ToolMap = {tool["name"]: tool for tool in TOOLS}


def get_tools() -> list[dict[str, Any]]:
    """Return the full MCP tool catalog."""
    return TOOLS


def tool_exists(name: str) -> bool:
    """Check whether a requested tool name is registered."""
    return name in TOOL_BY_NAME


def call_tool(name: str, arguments: dict[str, Any] | None) -> tuple[bool, dict[str, Any], str]:
    """Dispatch a tool call and return structured content with a plain summary."""
    args = arguments or {}

    if name == "server_health":
        platform_name = f"{platform.system()}-{platform.release()}"
        backend_list = ["conversion"]
        if platform.system() == "Windows":
            backend_list.extend(["origin", "chemdraw"])
        elif platform.system() == "Darwin":
            backend_list.append("chemdraw")
        result = {
            "ok": True,
            "server": "chem-mcp",
            "version": "0.1.0",
            "platform": platform_name,
            "enabled_backends": backend_list,
        }
        return True, result, f"chem-mcp is running on {platform_name}."

    if name == "origin_detect":
        result = detect_origin()
        installed = bool(result.get("installed"))
        summary = "Origin automation is available." if installed else "Origin automation is not available."
        return True, result, summary

    if name == "chemdraw_detect":
        system = platform.system()
        result = {
            "ok": True,
            "backend": "chemdraw",
            "installed": system in {"Windows", "Darwin"},
            "version": None,
            "platform_support": "partial" if system == "Darwin" else "full" if system == "Windows" else "unsupported",
            "available_modes": ["file_io", "export"],
            "warnings": ["ChemDraw detection is stubbed in v0.1."],
        }
        return True, result, "ChemDraw detection completed."

    if name == "origin_import_file":
        try:
            result = origin_import_file(
                args.get("input_path", ""),
                project_name=args.get("book_name") or args.get("project_name"),
                worksheet_name=args.get("worksheet_name"),
                format_hint=args.get("format_hint", "auto"),
            )
        except OriginError as exc:
            error_result = {
                "ok": False,
                "backend": "origin",
                "error_code": exc.code,
                "message": exc.message,
                "details": exc.details,
            }
            return False, error_result, exc.message
        return True, result, f"Imported {Path(result['input_path']).name} into Origin."

    if name == "origin_run_template":
        return _stub_path_tool("origin", args, "template_path", "Running Origin templates is not implemented yet.")

    if name == "origin_export_graph":
        return _stub_path_tool("origin", args, "output_path", "Exporting Origin graphs is not implemented yet.")

    if name == "chemdraw_open_structure":
        return _stub_path_tool("chemdraw", args, "input_path", "Opening ChemDraw structures is not implemented yet.")

    if name == "chemdraw_export_cdxml":
        return _stub_path_tool("chemdraw", args, "output_path", "Exporting CDXML is not implemented yet.")

    if name == "chemdraw_convert_format":
        return _stub_path_tool("conversion", args, "output_path", "Structure conversion is not implemented yet.")

    return False, _error_result("UNKNOWN_TOOL", f"Unknown tool '{name}'."), f"Unknown tool '{name}'."


def _stub_path_tool(
    backend: str,
    arguments: dict[str, Any],
    key_field: str,
    message: str,
) -> tuple[bool, dict[str, Any], str]:
    value = arguments.get(key_field)
    result = {
        "ok": False,
        "backend": backend,
        "details": dict(arguments),
        "error_code": "NOT_IMPLEMENTED",
        "message": message,
        "suggested_action": "Implement the backend driver for this tool.",
    }
    if isinstance(value, str):
        result[key_field] = str(Path(value))
    return False, result, message


def _error_result(code: str, message: str) -> dict[str, Any]:
    return {
        "ok": False,
        "error_code": code,
        "message": message,
        "details": {},
    }
