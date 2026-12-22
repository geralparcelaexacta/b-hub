"""Checks on shell commands Claude is about to run (called by the b-hub PreToolUse hook).

Three guardrails, all driven by the policy:
1. [guards].blocked_commands: hook bypasses (--no-verify, SKIP=...) and skipped or
   negatively filtered tests.
2. While the TDD lock is armed: commands that would change a test file
   (redirections, rm/mv/cp/tee/touch/truncate, sed -i/perl -i, git checkout/restore/rm/mv).
3. Before `gh pr create|ready|merge`: the review gate (review_gate.check).
Read-only commands (cat, grep, wc, git diff, ...) never match.
"""

from __future__ import annotations

import re
import shlex
from pathlib import Path

from test_guard import language_of

SEGMENT = re.compile(r"&&|\|\||;|\||\n")
REDIRECT = re.compile(r"(?<![0-9&<])>>?\s*([^\s;&|<>]+)")
ALL_ARGS = {"rm", "unlink", "truncate", "touch", "chmod", "shred", "mv", "tee"}
LAST_ARG = {"cp", "install", "ln"}
IN_PLACE = {"sed", "perl"}
GIT_MUTATING = {"checkout", "restore", "rm", "mv"}
PR_GATED = re.compile(r"\bgh\s+pr\s+(create|ready|merge)\b")


def blocked(command: str, policy: dict) -> str | None:
    for name, pattern in policy["guards"]["blocked_commands"].items():
        if re.search(pattern, command):
            return f"b-hub: command blocked by [guards].blocked_commands.{name}"
    return None


def _words(segment: str) -> list[str]:
    try:
        words = shlex.split(segment, posix=True)
    except ValueError:
        words = segment.split()
    while words and ("=" in words[0] and not words[0].startswith("-") or words[0] == "sudo"):
        words = words[1:]  # leading VAR=value and sudo
    return words


def _targets(segment: str) -> list[str]:
    """Paths a single command segment would write to or delete."""
    targets = [t for t in REDIRECT.findall(segment) if t != "/dev/null"]
    words = _words(REDIRECT.sub(" ", segment))
    if not words:
        return targets
    verb, args = Path(words[0]).name, [w for w in words[1:] if not w.startswith("-")]
    if verb in ALL_ARGS:
        targets += args
    elif verb in LAST_ARG and args:
        targets.append(args[-1])
    elif verb in IN_PLACE and any(
        w == "--in-place" or (w.startswith("-") and not w.startswith("--") and "i" in w)
        for w in words[1:]
    ):
        targets += args[1:] if verb == "sed" else args
    elif verb == "git" and len(words) > 1 and words[1] in GIT_MUTATING:
        targets += [w for w in words[2:] if not w.startswith("-")]
    return targets


def touched_tests(command: str, cwd: Path, root: Path, policy: dict) -> list[str]:
    hits = []
    for segment in SEGMENT.split(command):
        for target in _targets(segment):
            path = (cwd / target).resolve()
            try:
                rel = path.relative_to(root.resolve()).as_posix()
            except ValueError:
                continue
            is_dir = path.is_dir() or target.endswith("/")
            dir_hit = is_dir and any(
                (rel + "/").startswith(d) or f"/{d}" in rel + "/" for d in policy["tests"]["dirs"]
            )
            if dir_hit or language_of(rel, policy):
                hits.append(rel)
    return hits


def check_command(
    command: str, cwd: Path, root: Path, policy: dict, armed: bool
) -> tuple[str, str] | None:
    """(decision, reason) for the hook, or None to allow."""
    reason = blocked(command, policy)
    if reason:
        return "deny", reason
    if armed:
        hits = touched_tests(command, cwd, root, policy)
        if hits:
            return "deny", (
                f"b-hub: GREEN phase, test files are locked ({', '.join(hits)}). "
                "Fix the code, not the test."
            )
    if PR_GATED.search(command):
        from review_gate import check

        ok, message = check(root)
        if ok is None:
            return "ask", f"b-hub review gate: {message}"
        if not ok:
            return "deny", f"b-hub review gate: {message}"
    return None
