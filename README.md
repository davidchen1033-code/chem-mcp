# chem-mcp

`chem-mcp` is a local, open source MCP server for chemistry workflows.

The project is designed to let Claude, Codex, and other MCP clients use
installed desktop software such as Origin and ChemDraw through a stable,
tool-based interface instead of brittle ad hoc automation.

## Scope

The first target is a Windows-first local MCP server with `stdio` transport.
That keeps deployment simple for end users who already have licensed desktop
software on their own machine.

## Goals

- Provide a clean MCP tool surface for common chemistry tasks.
- Prefer official or stable software interfaces over GUI clicking.
- Return structured results that are easy for LLM clients to reason about.
- Make local deployment simple enough for non-engineers to follow.
- Keep platform support explicit instead of promising false parity.

## Non-goals for v0.1

- Remote multi-user hosting.
- Full desktop control of arbitrary applications.
- Linux support.
- Feature parity across all Origin and ChemDraw versions.
- Unrestricted script execution from the model.

## Support Matrix

| Platform | Origin tools | ChemDraw tools | Status |
| --- | --- | --- | --- |
| Windows | Yes | Yes | Tier 1 |
| macOS | No | Partial, file-focused | Tier 2 |
| Linux | No | No | Unsupported |

Notes:

- Origin is Windows software and its practical automation paths are
  Windows-centric.
- ChemDraw desktop exists on macOS, but automation and feature parity should
  not be assumed to match Windows.
- Cross-platform chemistry file conversion can still be supported through
  libraries such as Open Babel or RDKit where appropriate.

## Codex Integration Goal

The primary usability target is:

- install the package locally
- run one registration command
- immediately see `chem-mcp` in Codex as a local MCP server

Codex already supports local stdio MCP servers through `codex mcp add`, so the
project should optimize for that path first.

## Architecture

```text
User
  ->
Claude / Codex / other MCP client
  ->
chem-mcp (local stdio server)
  ->
tool adapters
  ->
Origin COM / Origin Python API / ChemDraw integration / file converters
  ->
exported graphs, structure files, analysis results
```

The MCP server is the adapter layer. It should not expose raw system access by
default. Instead, it should provide a small set of stable, high-value tools.

## Why `stdio` first

- Best fit for local desktop software.
- No extra web server, port, TLS, or reverse proxy required.
- Easier for end users to deploy on a personal workstation.
- Keeps the trust boundary local to the machine that owns the licensed tools.

HTTP can be added later if the project grows into a shared lab service.

## One-Command Codex Setup

The intended setup flow for a local user is:

```powershell
python -m pip install -e .
codex mcp add chem-mcp -- python -m chem_mcp.server
```

If PowerShell blocks the `codex` shim on a Windows machine, use the packaged
binary path instead:

```powershell
& (Get-Command codex.exe).Source mcp add chem-mcp -- python -m chem_mcp.server
```

If the user wants a repeatable helper, the repository includes:

```powershell
.\scripts\install_codex_mcp.ps1
```

That script installs the package in editable mode, refreshes the Codex MCP
registration, and prints the resulting config with `codex mcp get`.

After registration, the user can verify the server is visible with:

```powershell
codex mcp list
```

## First Release Plan

The first release should stay narrow:

1. Implement the MCP lifecycle and a small tool catalog.
2. Ship Windows support first.
3. Make Origin the first fully supported backend.
4. Treat ChemDraw support as file-first, then desktop-assisted where stable.
5. Add a `doctor` command before broadening tool coverage.

## Initial Tool Set

These are the recommended v0.1 tools:

- `server_health`
- `origin_detect`
- `origin_import_file`
- `origin_run_template`
- `origin_export_graph`
- `chemdraw_detect`
- `chemdraw_open_structure`
- `chemdraw_export_cdxml`
- `chemdraw_convert_format`

Detailed contracts for these tools live in
[docs/minimal-protocol.md](/F:/code/chem_mcp/docs/minimal-protocol.md).

Current implementation status:

- `origin_detect`: implemented through Origin COM discovery on Windows
- `origin_import_file`: implemented for local CSV, TXT, DAT, and XLSX import
- `origin_import_file`: `project_name` is kept as a backward-compatible alias for `book_name`
- remaining tools: still stubbed until their backend drivers are added

## Repository Plan

```text
chem-mcp/
  README.md
  docs/
    minimal-protocol.md
  scripts/
    install_codex_mcp.ps1
  pyproject.toml
  src/
    chem_mcp/
      __init__.py
      server.py
      tools.py
```

## Next Steps

- Implement real backend drivers behind the current stub tools.
- Keep `initialize`, `tools/list`, and `tools/call` stable as public surface.
- Replace stub detection with actual Origin and ChemDraw discovery logic.
- Add Origin detection before any file import or export logic.
- Keep all GUI automation behind explicit backend adapters.
