# Minimal MCP Protocol Design

This document defines the smallest useful MCP surface for `chem-mcp`.

## Design Principles

- `stdio` first, HTTP later if needed.
- Tools first, resources and prompts later.
- Structured output over plain prose.
- Stable names and schemas over broad raw access.
- Desktop automation is a fallback, not the default implementation path.

## Server Capabilities

For `v0.1`, the server only needs to expose the MCP basics needed for tool
discovery and execution:

- `initialize`
- `tools/list`
- `tools/call`

Later phases can add:

- `resources/list`
- `resources/read`
- `prompts/list`
- `prompts/get`
- progress reporting
- richer logging

## Initialize Behavior

The server should return:

- `protocolVersion`
- `serverInfo`
- `capabilities.tools`
- optional `instructions`

Example intent for `instructions`:

- Explain that the server is Windows-first.
- Tell the client that Origin tools should be preferred for charting tasks.
- Tell the client that ChemDraw tools are best for structure IO and export.
- Tell the client to call `origin_detect` or `chemdraw_detect` before using
  dependent tools when software availability is uncertain.

## Tool Naming Rules

- Use lowercase snake case.
- Prefix by backend where it improves clarity.
- Keep names task-oriented rather than implementation-oriented.

Good examples:

- `origin_import_file`
- `origin_export_graph`
- `chemdraw_export_cdxml`

Avoid:

- `run_powershell`
- `click_menu_item`
- `do_everything`

## Output Model

Every tool should return:

- human-readable `content` for the client transcript
- machine-readable `structuredContent` for downstream reasoning
- `isError` when the operation fails

Recommended common fields in `structuredContent`:

- `ok`
- `backend`
- `version`
- `input_path`
- `output_path`
- `artifacts`
- `warnings`
- `details`

## Tool Catalog

### `server_health`

Purpose:

- Confirm that the MCP server itself is responsive.
- Report host OS and enabled backend modules.

Suggested input:

```json
{
  "type": "object",
  "properties": {},
  "additionalProperties": false
}
```

Suggested structured output:

```json
{
  "ok": true,
  "server": "chem-mcp",
  "platform": "Windows-11",
  "enabled_backends": ["origin", "chemdraw", "conversion"]
}
```

### `origin_detect`

Purpose:

- Check whether Origin is installed and reachable.
- Report version and available automation backend.

Suggested input:

```json
{
  "type": "object",
  "properties": {},
  "additionalProperties": false
}
```

Suggested structured output:

```json
{
  "ok": true,
  "backend": "origin",
  "installed": true,
  "version": "2025b",
  "driver": "com",
  "workspace_available": true
}
```

### `origin_import_file`

Purpose:

- Import a local data file into Origin.

Suggested input:

```json
{
  "type": "object",
  "properties": {
    "input_path": { "type": "string" },
    "project_name": { "type": "string" },
    "book_name": { "type": "string" },
    "worksheet_name": { "type": "string" },
    "format_hint": {
      "type": "string",
      "enum": ["auto", "csv", "xlsx", "txt", "dat"]
    }
  },
  "required": ["input_path"],
  "additionalProperties": false
}
```

Suggested structured output:

```json
{
  "ok": true,
  "backend": "origin",
  "input_path": "C:/data/run01.csv",
  "project_name": "run01",
  "book_name": "run01",
  "worksheet_name": "Sheet1",
  "rows_imported": 1280,
  "columns_imported": 5
}
```

### `origin_run_template`

Purpose:

- Apply a saved Origin analysis or plotting template to an imported dataset.

Suggested input:

```json
{
  "type": "object",
  "properties": {
    "template_path": { "type": "string" },
    "project_name": { "type": "string" },
    "worksheet_name": { "type": "string" },
    "output_folder": { "type": "string" }
  },
  "required": ["template_path"],
  "additionalProperties": false
}
```

Suggested structured output:

```json
{
  "ok": true,
  "backend": "origin",
  "template_path": "C:/templates/uv_plot.otpu",
  "project_name": "run01",
  "generated_graphs": ["Graph1"],
  "generated_sheets": ["Results"],
  "artifacts": []
}
```

### `origin_export_graph`

Purpose:

- Export a named graph or the active graph to an image file.

Suggested input:

```json
{
  "type": "object",
  "properties": {
    "graph_name": { "type": "string" },
    "output_path": { "type": "string" },
    "format": {
      "type": "string",
      "enum": ["png", "svg", "pdf", "emf"]
    },
    "dpi": { "type": "integer", "minimum": 72, "maximum": 1200 }
  },
  "required": ["output_path", "format"],
  "additionalProperties": false
}
```

Suggested structured output:

```json
{
  "ok": true,
  "backend": "origin",
  "graph_name": "Graph1",
  "output_path": "C:/exports/run01.png",
  "format": "png",
  "dpi": 300
}
```

### `chemdraw_detect`

Purpose:

- Check whether ChemDraw is installed and report the support level available on
  the current host.

Suggested input:

```json
{
  "type": "object",
  "properties": {},
  "additionalProperties": false
}
```

Suggested structured output:

```json
{
  "ok": true,
  "backend": "chemdraw",
  "installed": true,
  "version": "25.5",
  "platform_support": "partial",
  "available_modes": ["file_io", "export"]
}
```

### `chemdraw_open_structure`

Purpose:

- Load a structure file into the ChemDraw workflow layer.
- This may use desktop ChemDraw, or a file-native fallback where appropriate.

Suggested input:

```json
{
  "type": "object",
  "properties": {
    "input_path": { "type": "string" },
    "input_format": {
      "type": "string",
      "enum": ["auto", "cdxml", "cdx", "mol", "sdf", "smiles"]
    }
  },
  "required": ["input_path"],
  "additionalProperties": false
}
```

Suggested structured output:

```json
{
  "ok": true,
  "backend": "chemdraw",
  "input_path": "C:/structures/example.mol",
  "resolved_format": "mol",
  "document_id": "doc-001"
}
```

### `chemdraw_export_cdxml`

Purpose:

- Export a loaded structure or source file to CDXML.

Suggested input:

```json
{
  "type": "object",
  "properties": {
    "document_id": { "type": "string" },
    "input_path": { "type": "string" },
    "output_path": { "type": "string" }
  },
  "required": ["output_path"],
  "additionalProperties": false
}
```

Suggested structured output:

```json
{
  "ok": true,
  "backend": "chemdraw",
  "output_path": "C:/exports/example.cdxml",
  "format": "cdxml"
}
```

### `chemdraw_convert_format`

Purpose:

- Convert structure data between supported chemistry formats.
- This is the main cross-platform ChemDraw-adjacent tool.

Suggested input:

```json
{
  "type": "object",
  "properties": {
    "input_path": { "type": "string" },
    "output_path": { "type": "string" },
    "input_format": { "type": "string" },
    "output_format": {
      "type": "string",
      "enum": ["cdxml", "mol", "sdf", "smiles", "svg", "png"]
    }
  },
  "required": ["input_path", "output_path", "output_format"],
  "additionalProperties": false
}
```

Suggested structured output:

```json
{
  "ok": true,
  "backend": "conversion",
  "input_path": "C:/structures/example.sdf",
  "output_path": "C:/exports/example.cdxml",
  "output_format": "cdxml",
  "warnings": []
}
```

## Error Handling

Tool errors should be explicit and structured. The server should prefer
recoverable diagnostics over silent failures.

Recommended fields:

- `ok: false`
- `error_code`
- `message`
- `details`
- `suggested_action`

Example:

```json
{
  "ok": false,
  "error_code": "ORIGIN_NOT_FOUND",
  "message": "Origin was not detected on this machine.",
  "suggested_action": "Install Origin or disable Origin tools in config."
}
```

## Backend Strategy

Preferred implementation order:

1. Official Origin automation path.
2. Stable file-native chemistry conversion path.
3. ChemDraw desktop integration where clearly supported.
4. GUI automation only as a fallback adapter.

This keeps the project useful even when desktop application automation varies
by platform or version.

## Security Boundary

The server should not expose:

- arbitrary shell execution
- arbitrary file deletion
- unrestricted mouse and keyboard automation
- unrestricted network access

Every tool should be narrow and typed. That will make both open source
maintenance and model behavior much safer.

## Recommended v0.1 Milestones

1. Implement a package skeleton and stdio entrypoint.
2. Implement `server_health`.
3. Implement `origin_detect`.
4. Stub the remaining tools with validated schemas and not-yet-implemented
   responses.
5. Add an installation checker for dependencies and licensed software.
