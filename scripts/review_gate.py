#!/usr/bin/env python3
"""Review gate for one Spoke pod (state in <git-dir>/b-hub/, never committed).

  band N   record the Spoke's Band (spoke next)
  record   after saving the reviewer's REVIEW.md there: fingerprint the reviewed state
  check    for Bands in [review].gate_bands: REVIEW.md exists, its last line is
           [review].verdicts[0] (READY TO MERGE), and nothing changed since `record`

The b-hub hook runs `check` before `gh pr create|ready|merge`.
Usage: python3 <b-hub>/scripts/review_gate.py band N | record | check      (Windows: py -3)
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from policy import load_policy, repo_root  # noqa: E402
from tdd_lock import git, state_dir  # noqa: E402


def fingerprint(root: Path) -> dict[str, str]:
    """HEAD plus every uncommitted change, so any later edit makes the review stale."""
    h = hashlib.sha256(git(root, "diff", "HEAD", "--binary").encode())
    for f in sorted(git(root, "ls-files", "--others", "--exclude-standard").splitlines()):
        h.update(f.encode() + (root / f).read_bytes() if (root / f).is_file() else b"")
    return {"head": git(root, "rev-parse", "HEAD").strip(), "worktree": h.hexdigest()}


def verdict(report: Path) -> str:
    lines = [ln.strip() for ln in report.read_text(encoding="utf-8").splitlines() if ln.strip()]
    return lines[-1] if lines else ""


def check(root: Path) -> tuple[bool | None, str]:
    """(True, why) passes, (False, why) blocks, (None, why) is unknown: the hook asks."""
    policy = load_policy(root)["review"]
    state = state_dir(root)
    band_file = state / "band"
    if not band_file.exists():
        return None, "no Band recorded for this pod (review_gate.py band N at spoke next)"
    band = int(band_file.read_text().strip())
    if band not in policy["gate_bands"]:
        return True, f"Band {band}: no review gate"
    report = state / policy["report_file"]
    if not report.exists():
        return False, f"Band {band}: {policy['report_file']} is missing; run the pre-merge-reviewer"
    got, ok = verdict(report), policy["verdicts"][0]
    if got != ok:
        return False, f"Band {band}: {policy['report_file']} ends in '{got}', not '{ok}'"
    stamp = state / "review.json"
    if not stamp.exists() or json.loads(stamp.read_text()) != fingerprint(root):
        return False, f"Band {band}: {policy['report_file']} is stale (changes after the review)"
    return True, f"Band {band}: review is fresh and {ok}"


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    root = repo_root()
    state = state_dir(root)
    if argv[:1] == ["band"] and len(argv) == 2 and argv[1] in {"1", "2", "3"}:
        state.mkdir(parents=True, exist_ok=True)
        (state / "band").write_text(argv[1] + "\n")
        print(f"Band {argv[1]} recorded")
        return 0
    if argv == ["record"]:
        report = state / load_policy(root)["review"]["report_file"]
        if not report.exists():
            print(f"save the reviewer's reply as {report} first")
            return 1
        (state / "review.json").write_text(json.dumps(fingerprint(root)))
        print(f"review recorded at {git(root, 'rev-parse', '--short', 'HEAD').strip()}")
        return 0
    if argv == ["check"]:
        ok, message = check(root)
        print(message)
        return 0 if ok else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
