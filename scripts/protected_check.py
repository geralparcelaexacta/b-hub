"""Fail if staged changes (or changes since --base) touch [guards].protected_paths
or add scratch/temp artifacts ([guards].scratch_patterns).

Existing protected files are fine; only modifying, adding or deleting them fails.
Deleting a scratch file is fine; adding or changing one fails.
Usage: python3 <b-hub>/scripts/protected_check.py --staged | --base origin/main
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from fnmatch import fnmatch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from policy import load_policy, repo_root  # noqa: E402


def git_names(root: Path, *args: str) -> list[str]:
    out = subprocess.run(
        ["git", "-c", "core.quotepath=off", "diff", "--name-only", *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=True, cwd=root,
    )  # fmt: skip
    return out.stdout.splitlines()


def is_scratch(path: str, patterns: list[str]) -> bool:
    return any(fnmatch(path, p) or fnmatch(path.rsplit("/", 1)[-1], p) for p in patterns)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--staged", action="store_true")
    group.add_argument("--base")
    args = parser.parse_args(argv)

    root = repo_root()
    guards = load_policy(root)["guards"]
    scope = ["--cached"] if args.staged else [f"{args.base}...HEAD"]
    status = 0
    hits = [
        f
        for f in git_names(root, *scope)
        if any(f.startswith(p) for p in guards["protected_paths"])
    ]
    if hits:
        print("These paths are protected by .b-hub/policy.toml [guards]:")
        print("\n".join(f"  - {f}" for f in hits))
        status = 1
    added = git_names(root, "--diff-filter=ACMR", *scope)
    scratch = [f for f in added if is_scratch(f, guards["scratch_patterns"])]
    if scratch:
        print("Scratch/temp artifacts must not be committed ([guards].scratch_patterns):")
        print("\n".join(f"  - {f}" for f in scratch))
        status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())
