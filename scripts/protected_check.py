"""Fail if staged changes (or changes since --base) touch [guards].protected_paths.

Existing protected files are fine; only modifying, adding or deleting them fails.
Usage: python3 <b-hub>/scripts/protected_check.py --staged | --base origin/main
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from policy import load_policy, repo_root  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--staged", action="store_true")
    group.add_argument("--base")
    args = parser.parse_args(argv)

    root = repo_root()
    protected = load_policy(root)["guards"]["protected_paths"]
    cmd = ["git", "-c", "core.quotepath=off", "diff", "--name-only"]
    cmd += ["--cached"] if args.staged else [f"{args.base}...HEAD"]
    changed = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
        cwd=root,
    )
    hits = [f for f in changed.stdout.split() if any(f.startswith(p) for p in protected)]
    if hits:
        print("These paths are protected by .b-hub/policy.toml [guards]:")
        print("\n".join(f"  - {f}" for f in hits))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
