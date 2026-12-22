"""Before starting a Spoke: do its target paths overlap other in-flight work?

Checks the given paths (files or directory prefixes) against:
  1. files changed on other local/remote branches (vs --base)
  2. uncommitted changes in other git worktrees
  3. target_paths of other active (not concluded) Hub docs

Usage: python3 <b-hub>/scripts/overlap_check.py [--hub SLUG] [--base origin/main] PATH...
Exit 1 if any overlap is found (report it to the human before starting).
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from policy import default_branch, load_policy, read_front_matter, repo_root  # noqa: E402


def git(*args: str, cwd: Path | None = None) -> list[str] | None:
    out = subprocess.run(
        ["git", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=cwd,
        check=False,
    )
    return out.stdout.splitlines() if out.returncode == 0 else None


def overlaps(a: str, b: str) -> bool:
    a, b = a.strip("/"), b.strip("/")
    return a == b or a.startswith(b + "/") or b.startswith(a + "/")


def in_flight(root: Path, base: str, hub: str | None) -> dict[str, list[str]]:
    sources: dict[str, list[str]] = {}
    current = (git("branch", "--show-current", cwd=root) or [""])[0]
    base_short = base.split("/")[-1]
    for ref in (
        git("for-each-ref", "--format=%(refname:short)", "refs/heads", "refs/remotes", cwd=root)
        or []
    ):
        name = ref.removeprefix("origin/")
        if name in {current, base_short, "HEAD", "origin"} or ref == base:
            continue
        if hub and re.search(rf"(^|/){re.escape(hub)}-s\d", name):  # this Hub's own Spokes
            continue
        files = git("-c", "core.quotepath=off", "diff", "--name-only", f"{base}...{ref}", cwd=root)
        sources[f"branch {ref}"] = files if files is not None else ["<unknown: shallow clone?>"]

    for line in git("worktree", "list", "--porcelain", cwd=root) or []:
        if line.startswith("worktree "):
            wt = Path(line.removeprefix("worktree "))
            if wt.resolve() == root.resolve():
                continue
            status = git("status", "--porcelain", cwd=wt) or []
            sources[f"worktree {wt.name}"] = [s[3:] for s in status]

    policy = load_policy(root)
    for doc in sorted((root / policy["structure"]["hubs_dir"]).glob("*.md")):
        if doc.name.startswith("_"):
            continue
        meta = read_front_matter(doc)
        if meta.get("status") == "concluded" or (hub and meta.get("hub") == hub):
            continue
        targets = meta.get("target_paths") or []
        if targets:
            sources[f"hub {meta.get('hub', doc.stem)}"] = targets
    return sources


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("paths", nargs="+")
    parser.add_argument("--hub", help="this Spoke's Hub slug (its own work is not an overlap)")
    parser.add_argument("--base", help="default: origin's default branch")
    args = parser.parse_args(argv)

    root = repo_root()
    base = args.base or default_branch(root)
    hits = []
    for source, files in in_flight(root, base, args.hub).items():
        for f in files:
            for p in args.paths:
                if f.startswith("<unknown") or overlaps(f, p):
                    hits.append((source, f, p))
    if not hits:
        print("No overlap with in-flight branches, worktrees or active Hubs.")
        return 0
    print("Overlap found (resolve with the human before starting this Spoke):")
    for source, f, p in hits:
        print(f"  - {source}: {f}  <->  {p}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
