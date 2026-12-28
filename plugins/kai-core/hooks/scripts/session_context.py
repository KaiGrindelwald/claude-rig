"""SessionStart (startup|compact): inject a compact snapshot of repo state.

Stdout on SessionStart is added to Claude's context as plain text, so this keeps
the output short: branch, dirty file count, last 5 commits, and whether a GPU-heavy
project should be run on Colab instead of locally.
"""
import json
import os
import subprocess
import sys


def git(args, cwd):
    try:
        r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=5)
        return r.stdout.strip() if r.returncode == 0 else ""
    except Exception:
        return ""


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except Exception:
        data = {}
    cwd = data.get("cwd") or os.getcwd()
    branch = git(["rev-parse", "--abbrev-ref", "HEAD"], cwd)
    if not branch:
        return 0  # not a repo: say nothing
    dirty = git(["status", "--porcelain"], cwd)
    n_dirty = len([line for line in dirty.splitlines() if line.strip()])
    log = git(["log", "--oneline", "-5"], cwd)
    out = [f"[repo] branch={branch} uncommitted_files={n_dirty}"]
    if log:
        out.append("[repo] recent commits:\n" + log)
    heavy = any(os.path.exists(os.path.join(cwd, f)) for f in ("train.py", "configs", "run_all.sh"))
    if heavy:
        out.append("[env] Training code detected. The local machine is for editing; long or GPU runs go to Colab/cluster.")
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
