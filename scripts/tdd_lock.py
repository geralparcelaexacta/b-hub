#!/usr/bin/env python3
"""TDD test-file lock for one Spoke pod (state lives in the pod's git dir, never committed).

  arm      at VALID_RED: snapshot every test file (red_baseline.diff + hashes) and lock
           test files; the b-hub hook then denies Edit/Write on them ("fix the code, not the test")
  disarm   at REFACTOR & VERIFY: remove the lock (the snapshot stays for review)
  status   armed | disarmed | no baseline
  check    RED-diff integrity: list test files changed since the snapshot (exit 1 if any)

Usage: python3 <b-hub>/scripts/tdd_lock.py arm|disarm|status|check      (Windows: py -3)
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from policy import load_policy, repo_root  # noqa: E402
from test_guard import language_of  # noqa: E402


def git(root: Path, *args: str) -> str:
    out = subprocess.run(
        ["git", "-c", "core.quotepath=off", *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=root, check=True,
    )  # fmt: skip
    return out.stdout


def state_dir(root: Path) -> Path:
    """<git dir>/b-hub: per worktree, so each pod has its own lock."""
    return Path(git(root, "rev-parse", "--absolute-git-dir").strip()) / "b-hub"


def paths(root: Path) -> tuple[Path, Path, Path]:
    tdd = load_policy(root)["tdd"]
    base = state_dir(root)
    return base / tdd["lock_file"], base / tdd["baseline_file"], base / "red_baseline.json"


def test_files(root: Path, policy: dict) -> list[str]:
    files = git(root, "ls-files", "--cached", "--others", "--exclude-standard").splitlines()
    return sorted(f for f in files if language_of(f, policy) and (root / f).is_file())


def hashes(root: Path, files: list[str]) -> dict[str, str]:
    return {f: hashlib.sha256((root / f).read_bytes()).hexdigest() for f in files}


def is_armed(root: Path) -> bool:
    try:
        return paths(root)[0].exists()
    except (subprocess.CalledProcessError, KeyError):
        return False


def arm(root: Path) -> int:
    policy = load_policy(root)
    lock, diff_file, snap = paths(root)
    lock.parent.mkdir(parents=True, exist_ok=True)
    files = test_files(root, policy)
    tracked = set(git(root, "ls-files").splitlines())
    diff = git(root, "diff", "HEAD", "--", *[f for f in files if f in tracked]) if files else ""
    for f in (f for f in files if f not in tracked):  # new test files: show them whole
        body = (root / f).read_text(encoding="utf-8", errors="replace")
        diff += f"--- /dev/null\n+++ b/{f}\n" + "".join(f"+{ln}\n" for ln in body.splitlines())
    diff_file.write_text(diff, encoding="utf-8", newline="\n")
    snap.write_text(json.dumps(hashes(root, files), indent=1), encoding="utf-8")
    lock.write_text("armed\n", encoding="utf-8")
    print(f"armed: {len(files)} test file(s) locked; RED snapshot at {diff_file}")
    return 0


def disarm(root: Path) -> int:
    lock = paths(root)[0]
    lock.unlink(missing_ok=True)
    print("disarmed: test files editable again (snapshot kept for review)")
    return 0


def check(root: Path) -> int:
    _, diff_file, snap = paths(root)
    if not snap.exists():
        print("no RED baseline: tdd_lock.py arm was never run in this pod")
        return 2
    before = json.loads(snap.read_text(encoding="utf-8"))
    now = hashes(root, test_files(root, load_policy(root)))
    changed = sorted(
        [f"modified {f}" for f in before if f in now and now[f] != before[f]]
        + [f"deleted  {f}" for f in before if f not in now]
        + [f"added    {f}" for f in now if f not in before]
    )
    if not changed:
        print(f"RED-diff intact: no test file changed since VALID_RED ({diff_file})")
        return 0
    print("Test files changed after VALID_RED (each needs a reason in the PR):")
    print("\n".join(f"  - {c}" for c in changed))
    return 1


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1 or argv[0] not in {"arm", "disarm", "status", "check"}:
        print(__doc__)
        return 2
    root = repo_root()
    cmd = argv[0]
    if cmd == "status":
        snap = paths(root)[2]
        print("armed" if is_armed(root) else "disarmed" if snap.exists() else "no baseline")
        return 0
    return {"arm": arm, "disarm": disarm, "check": check}[cmd](root)


if __name__ == "__main__":
    sys.exit(main())
