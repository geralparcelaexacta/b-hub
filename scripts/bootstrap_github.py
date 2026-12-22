"""One-time GitHub setup for b-hub in the current repo. Safe to re-run.

Creates the labels and the perpetual [BAU] / [LEARN] Hub issues (if missing), then
prints their numbers for the `issue:` field of docs/hubs/BAU.md and docs/hubs/LEARN.md.
Needs the GitHub CLI (`gh`), signed in. Works on Windows, macOS and Linux.

Usage: python3 <b-hub>/scripts/bootstrap_github.py      (Windows: py -3 ...)
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys

LABELS = [
    ("hub", "5319e7", "Strategic initiative with a living spec in docs/hubs/"),
    ("spoke", "0e8a16", "One PR executing one Hub Plan step"),
    ("band:1", "c2e0c6", "Mechanical / docs"),
    ("band:2", "fbca04", "Standard feature / fix"),
    ("band:3", "d93f0b", "High risk / cross-cutting / external boundary"),
    ("tests-approved", "b60205", "Human-only: allow a deliberate test change"),
]
PERPETUAL = [
    ("[BAU] Business as usual", "docs/hubs/BAU.md"),
    ("[LEARN] Experiments and spikes", "docs/hubs/LEARN.md"),
]


def gh(*args: str) -> str:
    out = subprocess.run(
        ["gh", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    return out.stdout.strip()


def find_or_create(title: str, doc: str) -> int:
    prefix = title.split(" ", 1)[0]
    found = json.loads(
        gh("issue", "list", "--label", "hub", "--state", "open", "--limit", "200",
           "--json", "number,title")
    )  # fmt: skip
    for issue in found:
        if issue["title"].startswith(prefix):
            return int(issue["number"])
    body = f"Perpetual umbrella Hub. Spec: `{doc}`. Every chore/experiment is a sub-issue."
    url = gh("issue", "create", "--label", "hub", "--title", title, "--body", body)
    return int(url.rstrip("/").rsplit("/", 1)[-1])


def main() -> int:
    if not shutil.which("gh"):
        print("GitHub CLI `gh` not found. Install it from https://cli.github.com", file=sys.stderr)
        return 2
    for name, color, description in LABELS:
        gh("label", "create", name, "--color", color, "--description", description, "--force")
        print(f"label {name}")
    for title, doc in PERPETUAL:
        number = find_or_create(title, doc)
        print(f"{title} -> #{number}  (set `issue: {number}` in {doc})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
