"""Claude Code status line: model | repo:branch* | context % | session cost.

Claude Code pipes a JSON blob on stdin and shows the first line of stdout.
Every field is read defensively so a schema change degrades to blanks, not a crash.
"""
import json
import os
import subprocess
import sys


def g(d, *keys, default=None):
    for k in keys:
        if not isinstance(d, dict):
            return default
        d = d.get(k)
    return d if d is not None else default


def main() -> None:
    try:
        data = json.load(sys.stdin)
    except Exception:
        data = {}
    model = g(data, "model", "display_name", default="?")
    cwd = g(data, "workspace", "current_dir", default=None) or g(data, "cwd", default=os.getcwd())
    repo = os.path.basename(str(cwd).rstrip("\\/"))
    branch = ""
    try:
        r = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=cwd,
                           capture_output=True, text=True, timeout=2)
        if r.returncode == 0:
            branch = r.stdout.strip()
            d = subprocess.run(["git", "status", "--porcelain"], cwd=cwd,
                               capture_output=True, text=True, timeout=2)
            if d.stdout.strip():
                branch += "*"
    except Exception:
        pass
    parts = [model, f"{repo}:{branch}" if branch else repo]
    used = g(data, "context_window", "used_percentage")
    if isinstance(used, (int, float)):
        parts.append(f"ctx {used:.0f}%")
    cost = g(data, "cost", "total_cost_usd")
    if isinstance(cost, (int, float)) and cost > 0:
        parts.append(f"${cost:.2f}")
    print(" | ".join(parts))


if __name__ == "__main__":
    main()
