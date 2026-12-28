"""Merge the rig's settings.json into an existing ~/.claude/settings.json.

Usage: python merge_settings.py <rig_settings.json> <target_settings.json> <claude_home>
- permission lists (allow/ask/deny/additionalDirectories) are unioned, order preserved
- dict keys (enabledPlugins, env, hooks, ...) are merged recursively; the rig wins on conflicts
- __CLAUDE_HOME__ is replaced with the forward-slash path of ~/.claude
Existing keys the rig doesn't mention are left untouched.
"""
import json
import sys
from pathlib import Path


def merge(base, new):
    if isinstance(base, dict) and isinstance(new, dict):
        out = dict(base)
        for k, v in new.items():
            out[k] = merge(base[k], v) if k in base else v
        return out
    if isinstance(base, list) and isinstance(new, list):
        return base + [x for x in new if x not in base]
    return new


def main() -> None:
    rig_path, target_path, claude_home = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
    home_fwd = claude_home.replace("\\", "/")
    rig = json.loads(Path(rig_path).read_text(encoding="utf-8").replace("__CLAUDE_HOME__", home_fwd))
    rig.pop("$schema", None)
    base = {}
    if target_path.exists() and target_path.read_text(encoding="utf-8").strip():
        base = json.loads(target_path.read_text(encoding="utf-8"))
    merged = merge(base, rig)
    merged.setdefault("$schema", "https://json.schemastore.org/claude-code-settings.json")
    target_path.write_text(json.dumps(merged, indent=2) + "\n", encoding="utf-8")
    print(f"merged settings -> {target_path}")


if __name__ == "__main__":
    main()
