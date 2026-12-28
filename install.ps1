<#
  claude-rig installer (Windows PowerShell 5.1+ / PowerShell 7)
  Run from the repo root:   powershell -ExecutionPolicy Bypass -File .\install.ps1
  Safe to re-run: backs up ~/.claude files first, merges settings instead of overwriting.
#>
param(
  [string]$RigPath = $PSScriptRoot,
  [switch]$SkipPlugins
)
$ErrorActionPreference = "Stop"
function Step($m) { Write-Host "`n==> $m" -ForegroundColor Cyan }
function Warn($m) { Write-Host "  ! $m" -ForegroundColor Yellow }
function Ok($m)   { Write-Host "  + $m" -ForegroundColor Green }

Step "Checking prerequisites"
$need = @{ claude = "Claude Code: irm https://claude.ai/install.ps1 | iex"; git = "Git for Windows: winget install Git.Git"; python = "Python 3.10+: winget install Python.Python.3.12"; npx = "Node.js LTS: winget install OpenJS.NodeJS.LTS" }
$missing = $false
foreach ($k in $need.Keys) {
  if (Get-Command $k -ErrorAction SilentlyContinue) { Ok "$k found" } else { Warn "$k missing -> $($need[$k])"; $missing = $true }
}
if (-not (Get-Command ruff -ErrorAction SilentlyContinue)) { Warn "ruff missing (optional, used by the format hook) -> pip install ruff" }
$hasPptx = $false
try { python -c "import pptx" 2>$null; $hasPptx = ($LASTEXITCODE -eq 0) } catch { $hasPptx = $false }
if (-not $hasPptx) { Warn "python-pptx missing (optional, kai-slides editable PowerPoint export) -> pip install python-pptx" }
if ($missing) { throw "Install the missing tools above, open a new terminal, and re-run." }

$ClaudeHome = Join-Path $env:USERPROFILE ".claude"
New-Item -ItemType Directory -Force -Path $ClaudeHome | Out-Null
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$backup = Join-Path $ClaudeHome "rig-backup-$stamp"

Step "Backing up existing global config to $backup"
New-Item -ItemType Directory -Force -Path $backup | Out-Null
foreach ($f in "CLAUDE.md", "settings.json", "statusline.py", "CLAUDE.local-extra.md") {
  $p = Join-Path $ClaudeHome $f
  if (Test-Path $p) { Copy-Item $p $backup; Ok "backed up $f" }
}

Step "Installing global CLAUDE.md"
$target = Join-Path $ClaudeHome "CLAUDE.md"
$extra  = Join-Path $ClaudeHome "CLAUDE.local-extra.md"
$marker = "# Global instructions (all projects)"
if ((Test-Path $target) -and -not ((Get-Content $target -Raw) -like "$marker*")) {
  if (-not (Test-Path $extra)) {
    Move-Item $target $extra
    Ok "your previous CLAUDE.md is preserved as CLAUDE.local-extra.md (imported at the end of the new one)"
  } else {
    Warn "CLAUDE.local-extra.md already exists; previous CLAUDE.md is only in the backup folder"
  }
}
if (-not (Test-Path $extra)) { Set-Content -Path $extra -Value "<!-- personal additions; imported by CLAUDE.md -->" -Encoding UTF8 }
Copy-Item (Join-Path $RigPath "global\CLAUDE.md") $target -Force
Ok "CLAUDE.md installed"

Step "Merging settings.json and installing status line"
Copy-Item (Join-Path $RigPath "global\statusline.py") (Join-Path $ClaudeHome "statusline.py") -Force
python (Join-Path $RigPath "global\merge_settings.py") (Join-Path $RigPath "global\settings.json") (Join-Path $ClaudeHome "settings.json") $ClaudeHome
if ($LASTEXITCODE -ne 0) { throw "settings merge failed; your original is in $backup" }

Step "Materialising plugin MCP configs (mcp.servers.json -> .mcp.json)"
Get-ChildItem (Join-Path $RigPath "plugins") -Directory | ForEach-Object {
  $tpl = Join-Path $_.FullName "mcp.servers.json"
  if (Test-Path $tpl) { Copy-Item $tpl (Join-Path $_.FullName ".mcp.json") -Force; Ok "$($_.Name)/.mcp.json" }
}

if (-not $SkipPlugins) {
  Step "Registering the kai-rig marketplace and installing plugins"
  claude plugin marketplace add "$RigPath"
  if ($LASTEXITCODE -ne 0) { Warn "marketplace add failed; inside claude run: /plugin marketplace add $RigPath" }
  foreach ($p in "kai-core", "kai-data", "kai-research", "kai-career", "kai-slides") {
    claude plugin install "$p@kai-rig"
    if ($LASTEXITCODE -ne 0) { Warn "inside claude run: /plugin install $p@kai-rig" }
  }
  if (-not (Get-Command uvx -ErrorAction SilentlyContinue)) {
    Warn "uv is not installed; kai-data and kai-research MCP servers need it: winget install astral-sh.uv"
  }

  claude plugin marketplace add anthropics/claude-plugins-official 2>$null
  claude plugin install slack@claude-plugins-official
  if ($LASTEXITCODE -ne 0) { Warn "inside claude run: /plugin install slack@claude-plugins-official" }
}

Step "Secrets you set yourself (never paste tokens into a Claude session)"
if (-not $env:GITHUB_PAT) {
  Warn "GITHUB_PAT not set. Create a fine-grained PAT (repo read/write on your repos, no admin) at"
  Warn "  https://github.com/settings/personal-access-tokens  then run in PowerShell:"
  Warn '  setx GITHUB_PAT "<token>"     (open a new terminal afterwards)'
} else { Ok "GITHUB_PAT present" }

Step "Next"
Write-Host @"
  1. Open a NEW terminal, cd into any repo, run:  claude
  2. /mcp      -> authenticate notion, huggingface, kaggle, slack (browser OAuth)
  3. /plugin   -> confirm kai-core, kai-data, kai-research, kai-career, kai-slides are enabled; check the Errors tab
  4. /hooks    -> confirm the PreToolUse / PostToolUse / Notification hooks are listed
  5. Smoke test: ask Claude to run  git push -f origin main  -> the guard should block it
  Backup of your previous config: $backup
"@
