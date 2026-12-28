"""PostToolUse: after Claude edits a .py file, run ruff format + ruff check --fix on it.

Silent no-op if ruff isn't installed or the file isn't Python. Lint findings that
ruff can't auto-fix are fed back to Claude (exit 2 on PostToolUse shows stderr to
the model without undoing the edit), capped so it doesn't flood context.
"""
import json
import shutil
import subprocess
import sys


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    path = (data.get("tool_input") or {}).get("file_path") or ""
    if not path.endswith((".py", ".pyi")):
        return 0
    ruff = shutil.which("ruff")
    if not ruff:
        return 0
    subprocess.run([ruff, "format", "--quiet", path], capture_output=True)
    res = subprocess.run(
        [ruff, "check", "--fix", "--quiet", "--output-format", "concise", path],
        capture_output=True, text=True,
    )
    remaining = (res.stdout or "").strip()
    if res.returncode != 0 and remaining:
        lines = remaining.splitlines()
        print("ruff found issues it could not auto-fix:\n" + "\n".join(lines[:20]), file=sys.stderr)
        if len(lines) > 20:
            print(f"... and {len(lines) - 20} more", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
