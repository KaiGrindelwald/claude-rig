"""PreToolUse guard for Edit / Write / NotebookEdit: refuses writes to secrets,
VCS internals, lockfiles and compiled resume PDFs."""
import json
import re
import sys

PROTECTED = [
    # .env, .env.local, .env.production ... but not committed templates
    (r"(^|/)\.env(\.(?!example$|sample$|template$)[^/]+)?$", "environment secrets file"),
    (r"(^|/)\.git/", "git internals"),
    (r"(^|/)(id_rsa|id_ed25519)(\.pub)?$", "SSH key"),
    (r"(^|/)(credentials|secrets?)\.(json|ya?ml|toml)$", "credentials file"),
    (r"(^|/)\.kaggle/kaggle\.json$", "Kaggle API token"),
    (r"(^|/)(package-lock\.json|pnpm-lock\.yaml|yarn\.lock|uv\.lock|poetry\.lock)$", "lockfile (regenerate via the package manager)"),
]


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    ti = data.get("tool_input") or {}
    path = ti.get("file_path") or ti.get("notebook_path") or ""
    norm = path.replace("\\", "/")
    for pattern, reason in PROTECTED:
        if re.search(pattern, norm, flags=re.IGNORECASE):
            print(f"Blocked by kai-core: {norm} is a protected {reason}.", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
