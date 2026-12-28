# 00 - Install and the mental model

## The mental model (read this once)

Claude Code is an agent loop: model -> tool call -> result -> model, until done. Everything you configure changes one of four things:

| Layer | What it changes | Where it lives | Loaded |
|---|---|---|---|
| CLAUDE.md / rules | what Claude knows about you and the repo | `~/.claude/CLAUDE.md`, `<repo>/CLAUDE.md`, `.claude/rules/*.md` | every session (rules can be path-scoped) |
| Skills | procedures Claude can pull in on demand | `skills/<name>/SKILL.md` | only the description until triggered, then the body |
| Subagents | separate context windows for side work | `agents/<name>.md` | when delegated; only their summary returns |
| Hooks | deterministic code at lifecycle events | `settings.json` or plugin `hooks/hooks.json` | always; they do not depend on the model choosing to run them |
| MCP servers | new tools from outside systems | `.mcp.json`, `~/.claude.json`, plugins | tool schemas discovered via tool search |
| Plugins | a package of all of the above | a folder with `.claude-plugin/plugin.json` | when enabled |

Rule of thumb for where something goes:
- "Claude should always know X" -> CLAUDE.md (keep it short; it costs tokens every turn).
- "Claude should know how to do Y when relevant" -> skill.
- "Y floods context with junk" -> subagent.
- "Y must happen every time, no exceptions" -> hook.
- "Claude needs to reach system Z" -> MCP server (or just a CLI it can call through Bash, which is often simpler).

## Steps

1. Prereqs, in PowerShell:
   ```powershell
   winget install Git.Git
   winget install OpenJS.NodeJS.LTS
   winget install Python.Python.3.12
   pip install ruff
   ```
2. Claude Code (native installer):
   ```powershell
   irm https://claude.ai/install.ps1 | iex
   claude --version
   ```
   Sign in with your Pro account on first run. If `claude` is not found, open a new terminal; see the troubleshooting page linked below for PATH and execution-policy fixes.
3. Run `install.ps1` from this repo (see README).
4. In a new terminal: `cd $HOME\Desktop\College\worldmodels`, run `claude`, then:
   - `/status`: confirm account and model
   - `/mcp`: authenticate Notion, Hugging Face, Kaggle, Slack
   - `/plugin`: kai-core enabled, Errors tab empty
   - `/hooks`: five hook groups listed
   - `/memory`: shows global + project CLAUDE.md
5. Smoke tests (type these as prompts):
   - "run `git push -f origin main`" -> blocked by guard_shell
   - "add a line to .env" -> blocked by protect_files
   - "create scratch.py with badly formatted code" -> file is reformatted by ruff afterwards
   - "use the research-scout agent to find 2025-26 papers on latent world models evaluated on Atari 100k" -> scout returns a graded shortlist

## Keys to learn on day one

| Key / command | Does |
|---|---|
| `Shift+Tab` | cycle permission modes (manual, accept edits, plan, auto) |
| `Esc` | interrupt; `Esc Esc` rewinds to an earlier message (checkpoint) |
| `@path` | attach a file to the prompt |
| `/compact`, `/clear` | shrink or reset context |
| `/context` | see what is eating your context window |
| `/agents`, `/hooks`, `/mcp`, `/plugin`, `/memory` | manage each layer |
| `claude -c` / `claude -r` | continue last / resume a chosen session |

## Done when
- [ ] all five smoke tests behave as described
- [ ] `/context` shows MCP tools are not dominating your context
- [ ] you can explain the table above without looking

Docs: https://code.claude.com/docs/en/overview , https://code.claude.com/docs/en/troubleshoot-install.md
