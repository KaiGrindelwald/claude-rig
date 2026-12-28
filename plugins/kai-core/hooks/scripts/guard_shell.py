"""PreToolUse guard for Bash / PowerShell tool calls.

Reads the hook JSON on stdin, blocks (exit 2, reason on stderr) commands that are
destructive or irreversible. Exit 0 = no opinion; normal permission flow applies.
Deliberately conservative: a false block costs one retry, a false allow can cost a repo.
"""
import json
import re
import sys

RULES = [
    # (regex, reason)
    (r"\brm\s+(-[a-zA-Z]*r[a-zA-Z]*f|-[a-zA-Z]*f[a-zA-Z]*r)\s+(/|~|\$HOME|[A-Za-z]:)[\\/]?(\s|$)",
     "recursive force delete of a root/home path"),
    (r"\brm\s+-[a-zA-Z]*r[a-zA-Z]*\s+.*(\.git)(\s|/|$)", "deleting a .git directory"),
    (r"Remove-Item\b.*-Recurse\b.*(\s|^)(C:\\|~|\$env:USERPROFILE|\$HOME)(\\)?(\s|$)",
     "recursive Remove-Item on a drive root or home folder"),
    (r"\bgit\s+push\b.*(--force\b|-f\b)(?!-with-lease)", "force push (use --force-with-lease if you really mean it)"),
    (r"\bgit\s+push\b.*\s\+\S", "force push via a +refspec"),
    (r"\bgit\s+reset\s+--hard\b", "git reset --hard discards work; stash or branch first"),
    (r"\bgit\s+clean\s+-[a-zA-Z]*f", "git clean -f deletes untracked files"),
    (r"\b(curl|wget|iwr|Invoke-WebRequest)\b[^|]*\|\s*(sh|bash|zsh|iex|Invoke-Expression|python)\b",
     "piping a download straight into an interpreter"),
    (r"\b(mkfs|diskpart|format\s+[A-Za-z]:)", "disk formatting"),
    (r":\(\)\s*\{\s*:\|:&\s*\};:", "fork bomb"),
    (r"\b(shutdown|Stop-Computer|Restart-Computer)\b", "shutting down the machine"),
    (r"\b(cat|type|Get-Content)\b[^\n]*(\.env(?![.\w-])|\.env\.(?!example\b|sample\b|template\b)\w+|id_rsa|id_ed25519|credentials\.json|\.kaggle[\\/]kaggle\.json)",
     "printing a secrets file into the transcript"),
]


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0  # never brick the session on malformed input
    cmd = (data.get("tool_input") or {}).get("command") or ""
    for pattern, reason in RULES:
        if re.search(pattern, cmd, flags=re.IGNORECASE):
            print(f"Blocked by kai-core guard: {reason}. Command: {cmd[:200]}", file=sys.stderr)
            print("If this is intentional, ask the user to run it themselves.", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
