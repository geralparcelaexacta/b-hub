"""Refuse changes that weaken tests to go green: "fix the code, not the test".

In test files (by name pattern or test dir), per language, flags:
  - a new unconditional skip / xfail / focus (.only)
  - a new conditional skip whose condition is not an allowed one (policy)
  - fewer test functions than before
  - fewer assertions than before

Usage:
  python3 <b-hub>/scripts/test_guard.py --staged           # pre-commit
  python3 <b-hub>/scripts/test_guard.py --base origin/main  # CI / before a PR
Exit 1 with findings. In CI a human may override with the `tests-approved` label.
"""

from __future__ import annotations

import argparse
import difflib
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from policy import load_policy, repo_root  # noqa: E402


@dataclass(frozen=True)
class Lang:
    exts: tuple[str, ...]
    name: re.Pattern
    skip: re.Pattern  # always a finding
    cond_skip: re.Pattern  # a finding unless an allowed condition is nearby
    test: re.Pattern
    assertion: re.Pattern


# Patterns are anchored at line start so marker names inside strings are ignored.
LANGS: dict[str, Lang] = {
    "python": Lang(
        exts=(".py",),
        name=re.compile(r"(^|/)(test_[^/]*|[^/]*_test)\.py$"),
        skip=re.compile(
            r"^\s*(?:@|pytestmark\s*=.*?)pytest\.mark\.(?:skip|xfail)\b"
            r"|^\s*pytest\.(?:skip|xfail)\("
            r"|^\s*@unittest\.(?:skip|expectedFailure)\b"
        ),
        cond_skip=re.compile(
            r"^\s*(?:@|pytestmark\s*=.*?)pytest\.mark\.skipif\b|^\s*@unittest\.skip(?:If|Unless)\b"
        ),
        test=re.compile(r"^\s*(?:async\s+)?def\s+test_"),
        assertion=re.compile(r"\bassert\b|\bself\.assert\w+\(|pytest\.raises\(|pytest\.approx\("),
    ),
    "javascript": Lang(
        exts=(".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts"),
        name=re.compile(r"\.(test|spec)\.[cm]?[jt]sx?$"),
        skip=re.compile(
            r"^\s*(?:x(?:it|test|describe)\s*\("
            r"|(?:it|test|describe)\.(?:skip|todo|only|failing)\b)"
        ),
        cond_skip=re.compile(r"^\s*(?:it|test|describe)\.(?:skipIf|runIf)\b"),
        test=re.compile(r"^\s*(?:it|test)(?:\.each\b.*?)?\s*\("),
        assertion=re.compile(r"\bexpect\s*\(|\bassert(?:\.\w+)?\s*\("),
    ),
    "go": Lang(
        exts=(".go",),
        name=re.compile(r"_test\.go$"),
        skip=re.compile(r"(?!)"),  # Go skips are always conditional statements
        cond_skip=re.compile(r"^\s*t\.Skip(?:Now|f)?\("),
        test=re.compile(r"^func\s+Test\w*\s*\("),
        assertion=re.compile(
            r"\bt\.(?:Error|Errorf|Fatal|Fatalf|Fail|FailNow)\(|\b(?:assert|require)\.\w+\("
        ),
    ),
    "java": Lang(
        exts=(".java", ".kt"),
        name=re.compile(r"(Test|Tests|IT)\.(java|kt)$"),
        skip=re.compile(r"^\s*@(?:Disabled|Ignore)\b"),
        cond_skip=re.compile(r"^\s*@(?:Disabled|Enabled)If\w*\b|^\s*assume\w*\s*\("),
        test=re.compile(r"^\s*@(?:Test|ParameterizedTest|RepeatedTest)\b"),
        assertion=re.compile(r"\bassert\w*\s*\(|\bverify\s*\("),
    ),
}
COMMENT = re.compile(r"^\s*(#|//|\*|/\*)")


def language_of(path: str, policy: dict) -> str | None:
    """The language of a test file, or None if the path is not a test file."""
    if any(path.startswith(x) for x in policy["tests"].get("exclude", [".b-hub/"])):
        return None
    enabled = policy["tests"]["languages"]
    for lang in enabled:
        spec = LANGS.get(lang)
        if not spec or not path.endswith(spec.exts):
            continue
        in_dir = (
            any(path.startswith(d) or f"/{d}" in path for d in policy["tests"]["dirs"])
            or "src/test/" in path
        )
        if in_dir or spec.name.search(path):
            return lang
    return None


def analyze(added: list[str], removed: list[str], lang: str, allowed=(".exists()",)) -> list[str]:
    spec = LANGS[lang]
    added = [ln for ln in added if not COMMENT.match(ln)]
    removed = [ln for ln in removed if not COMMENT.match(ln)]
    findings: list[str] = []
    for i, line in enumerate(added):
        if spec.skip.search(line):
            findings.append(f"new skip/xfail/focus: {line.strip()}")
        elif spec.cond_skip.search(line):
            window = " ".join(added[max(0, i - 3) : i + 4])
            if not any(m in window for m in allowed):
                findings.append(
                    f"new conditional skip without an allowed condition: {line.strip()}"
                )

    def count(pattern: re.Pattern, lines: list[str]) -> int:
        return sum(1 for ln in lines if pattern.search(ln))

    tests_delta = count(spec.test, added) - count(spec.test, removed)
    if tests_delta < 0:
        findings.append(f"{-tests_delta} test(s) removed")
    asserts_delta = count(spec.assertion, added) - count(spec.assertion, removed)
    if asserts_delta < 0:
        findings.append(f"{-asserts_delta} assertion(s) removed")
    return findings


def analyze_texts(old: str, new: str, lang: str, allowed=(".exists()",)) -> list[str]:
    added, removed = [], []
    for line in difflib.ndiff(old.splitlines(), new.splitlines()):
        if line.startswith("+ "):
            added.append(line[2:])
        elif line.startswith("- "):
            removed.append(line[2:])
    return analyze(added, removed, lang, allowed)


def split_diff(diff: str) -> dict[str, tuple[list[str], list[str]]]:
    """Unified diff -> {path: (added, removed)}."""
    files: dict[str, tuple[list[str], list[str]]] = {}
    old_path = current = None
    for line in diff.splitlines():
        if line.startswith("--- "):
            old_path = line[6:] if line.startswith("--- a/") else None
        elif line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else old_path
            files.setdefault(current, ([], []))
        elif current is None:
            continue
        elif line.startswith("+"):
            files[current][0].append(line[1:])
        elif line.startswith("-"):
            files[current][1].append(line[1:])
    return files


def analyze_diff(diff: str, policy: dict) -> list[str]:
    by_lang: dict[str, tuple[list[str], list[str]]] = {}
    for path, (added, removed) in split_diff(diff).items():
        lang = language_of(path, policy)
        if lang:
            bucket = by_lang.setdefault(lang, ([], []))
            bucket[0].extend(added)
            bucket[1].extend(removed)
    allowed = tuple(policy["tests"]["allowed_skip_conditions"])
    findings = []
    for lang, (added, removed) in sorted(by_lang.items()):
        findings += [f"[{lang}] {f}" for f in analyze(added, removed, lang, allowed)]
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--staged", action="store_true")
    group.add_argument("--base")
    args = parser.parse_args(argv)

    root = repo_root()
    cmd = ["git", "-c", "core.quotepath=off", "diff", "-U0", "--no-color"]
    cmd += ["--cached"] if args.staged else [f"{args.base}...HEAD"]
    diff = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
        cwd=root,
    )
    findings = analyze_diff(diff.stdout, load_policy(root))
    if findings:
        print("Test-weakening guard: fix the code, not the test.")
        for f in findings:
            print(f"  - {f}")
        print("If the test itself is wrong, explain why in the PR; a human adds `tests-approved`.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
