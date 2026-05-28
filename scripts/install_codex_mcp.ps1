param(
    [string]$ServerName = "chem-mcp",
    [string]$PythonExe = "python",
    [string]$CodexExe
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot

if (-not $CodexExe) {
    $codexCommand = Get-Command codex.exe -ErrorAction SilentlyContinue
    if ($codexCommand) {
        $CodexExe = $codexCommand.Source
    }
}

if (-not $CodexExe) {
    $fallback = Get-ChildItem "C:\Users\$env:USERNAME\AppData\Local\OpenAI\Codex\bin" -Recurse -Filter codex.exe -ErrorAction SilentlyContinue |
        Sort-Object FullName -Descending |
        Select-Object -First 1
    if ($fallback) {
        $CodexExe = $fallback.FullName
    }
}

if (-not $CodexExe -or -not (Test-Path $CodexExe)) {
    throw "Codex executable not found. Pass -CodexExe explicitly if Codex is installed in a custom location."
}

Write-Host "Installing chem-mcp in editable mode..."
& $PythonExe -m pip install -e $repoRoot

Write-Host "Refreshing Codex MCP registration..."
& $CodexExe mcp remove $ServerName 2>$null
& $CodexExe mcp add $ServerName -- $PythonExe -m chem_mcp.server

Write-Host "Registered MCP server:"
& $CodexExe mcp get $ServerName --json
