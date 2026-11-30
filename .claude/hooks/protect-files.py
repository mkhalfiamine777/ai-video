#!/usr/bin/env python3
"""PreToolUse hook: stop Claude from editing secrets and lock files.

Exit 2 blocks the tool call (the stderr message goes back to Claude); exit 0 allows it.
"""
import json
import os
import sys

PROTECTED = {"package-lock.json", "frontend/package-lock.json", "cloud/go.sum"}


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0  # never block on bad input

    tool_input = data.get("tool_input") or {}
    path = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not path:
        return 0

    root = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
    abs_path = os.path.realpath(os.path.join(root, path))
    rel = os.path.relpath(abs_path, os.path.realpath(root)).replace(os.sep, "/")
    name = os.path.basename(abs_path)

    is_env = (name == ".env" or name.endswith(".env") or name.startswith(".env.")) \
        and name != ".env.example"

    if is_env or rel in PROTECTED:
        print(
            f"Blocked: {rel} is protected (secrets / lock file). "
            "Edit .env by hand; update lock files via npm install or go mod tidy.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
