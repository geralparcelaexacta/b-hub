#!/usr/bin/env python3
"""b-hub PreToolUse guard for Edit/Write/MultiEdit and Bash.

Active only in repos that opted in (have .b-hub/policy.toml); silent elsewhere.
Bash: see scripts/command_guard.py (blocked commands, TDD lock, review gate).
- deny: writes to [guards].protected_paths
- deny: edits to generated files ([guards].generated_markers / generated_paths)
- deny: edits to test files while the pod's TDD lock is armed (GREEN phase)
- ask:  edits to test files that look like test weakening (the human decides)
"""

from __future__ import annotations

import json
import os
import sys
from fnmatch import fnmatch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


def decide(decision: str, reason: str) -> None:
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": decision,
                    "permissionDecisionReason": reason,
                }
            }
        )
    )
    sys.exit(0)


def new_content(tool: str, data: dict, old: str) -> str | None:
    if tool == "Write":
        return data.get("content", "")
    if tool == "Edit":
        return old.replace(data.get("old_string", ""), data.get("new_string", ""))
    if tool == "MultiEdit":
        new = old
        for e in data.get("edits", []):
            new = new.replace(e.get("old_string", ""), e.get("new_string", ""))
        return new
    return None


def main() -> None:
    try:
        from command_guard import check_command
        from policy import is_enabled, load_policy, repo_root
        from tdd_lock import is_armed
        from test_guard import analyze_texts, language_of
    except Exception:  # missing tomllib/tomli etc.: never block the user's work
        return

    event = json.load(sys.stdin)
    tool, data = event.get("tool_name", ""), event.get("tool_input", {})
    if tool == "Bash":
        cwd = Path(event.get("cwd") or os.getcwd())
        root = repo_root(cwd)
        if is_enabled(root):
            result = check_command(
                data.get("command", ""), cwd, root, load_policy(root), is_armed(root)
            )
            if result:
                decide(*result)
        return
    raw = data.get("file_path")
    if not raw:
        return
    path = Path(raw)
    if not path.is_absolute():
        path = Path(event.get("cwd") or os.getcwd()) / path

    # The repo that owns the file (works inside worktrees too).
    parent = (
        path.parent if path.parent.exists() else Path(os.environ.get("CLAUDE_PROJECT_DIR", "."))
    )
    root = repo_root(parent)
    if not is_enabled(root):
        return
    try:
        rel = path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return

    policy = load_policy(root)
    for protected in policy["guards"]["protected_paths"]:
        if rel.startswith(protected):
            decide("deny", f"b-hub: {protected} is protected (.b-hub/policy.toml [guards]).")
    guards = policy["guards"]
    head = (
        path.read_text(encoding="utf-8", errors="replace").splitlines()[:5] if path.exists() else []
    )
    if any(fnmatch(rel, g) for g in guards["generated_paths"]) or any(
        marker in line for line in head for marker in guards["generated_markers"]
    ):
        decide("deny", f"b-hub: {rel} is generated. Change its source or generator instead.")

    lang = language_of(rel, policy)
    if not lang:
        return
    if is_armed(root):
        decide(
            "deny",
            f"b-hub: GREEN phase, test files are locked ({rel}). Fix the code, not the test. "
            "If the test itself is wrong, stop and tell the human; the lock is disarmed only "
            "at REFACTOR & VERIFY (tdd_lock.py disarm).",
        )
    old = path.read_text(encoding="utf-8") if path.exists() else ""
    new = new_content(tool, data, old)
    if new is None:
        return
    allowed = tuple(policy["tests"]["allowed_skip_conditions"])
    findings = analyze_texts(old, new, lang, allowed)
    if findings:
        decide(
            "ask",
            "b-hub: possible test weakening (fix the code, not the test): " + "; ".join(findings),
        )


if __name__ == "__main__":
    main()
