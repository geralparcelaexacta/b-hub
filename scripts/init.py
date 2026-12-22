"""Scaffold b-hub into a target repo. Idempotent: existing files are kept unless --force.

Writes (lean: the guard scripts are never copied into the repo):
  .b-hub/policy.toml            repo overrides of the plugin's scripts/default-policy.toml
  docs/hubs/                    Hub template + perpetual [BAU] / [LEARN] Hub docs
  .github/                      PR + issue templates; b-hub-guard workflow pinned to a b-hub commit
  .pre-commit-config.yaml       b-hub hooks fetched from the b-hub repo, pinned to the same commit
The pin is b-hub's main as published when init runs (override with B_HUB_REV).
  .gitignore                    Spoke worktree pods
Migrates repos set up before v0.6.0: removes .b-hub/scripts/ and .b-hub/VERSION and swaps the
old local pre-commit block for the pinned remote one.

Usage (Windows: `py -3` instead of `python3`):
  python3 <plugin>/scripts/init.py --target . --test-cmd "python -m pytest -q" \
      --languages python --protected old_code/ data/ --band3 app/core/db.py
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
TEMPLATES = PLUGIN / "templates"
MARKETPLACE = "geralparcelaexacta/b-hub"
WORKFLOW = Path("workflows") / "b-hub-guard.yml"  # plugin-owned: refreshed on every run
REV_LINE = re.compile(r"(repo: https://github\.com/[^\s]+/b-hub\s*\n\s*rev:\s*)(\S+)")


def pin(marketplace: str) -> str:
    """The commit projects pin to: b-hub's main as published now (B_HUB_REV overrides)."""
    if os.environ.get("B_HUB_REV"):
        return os.environ["B_HUB_REV"]
    out = subprocess.run(
        ["git", "ls-remote", f"https://github.com/{marketplace}", "refs/heads/main"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=False, timeout=60,
    )  # fmt: skip
    sha = out.stdout.split()[0] if out.returncode == 0 and out.stdout.strip() else ""
    if not sha:
        raise SystemExit(f"Could not read the current commit of {marketplace}; set B_HUB_REV.")
    return sha


def save(path: Path, text: str) -> None:
    """Write with LF line endings on every OS (Path.write_text would emit CRLF on Windows)."""
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


class Report:
    def __init__(self) -> None:
        self.lines: list[str] = []

    def add(self, status: str, path: str) -> None:
        self.lines.append(f"{status:<8} {path}")


def toml_list(items: list[str]) -> str:
    return "[" + ", ".join(json.dumps(i) for i in items) + "]"


def policy_text(args: argparse.Namespace) -> str:
    return f"""# b-hub policy for this repo. Overrides keys of the plugin's default-policy.toml
# (in the b-hub plugin). Edit freely; tables merge key by key, lists replace.

[commands]
test = {json.dumps(args.test_cmd)}
lint = {json.dumps(args.lint_cmd)}

[tests]
languages = {toml_list(args.languages)}

[guards]
protected_paths = {toml_list(args.protected)}

[bands.3]
trigger_paths = {toml_list(args.band3)}
"""


def write(path: Path, text: str, force: bool, rep: Report, root: Path) -> None:
    rel = path.relative_to(root).as_posix()
    if path.exists() and (not force or path.read_text(encoding="utf-8") == text):
        rep.add("kept", rel)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    existed = path.exists()
    save(path, text)
    rep.add("updated" if existed else "created", rel)


def copy(src: Path, dst: Path, force: bool, rep: Report, root: Path) -> None:
    write(dst, src.read_text(encoding="utf-8"), force, rep, root)


def legacy_block(protected: bool) -> str:
    """The local pre-commit block written by init before v0.6.0 (it ran vendored scripts)."""
    dep = """        additional_dependencies: ["tomli; python_version < '3.11'"]\n"""
    block = (
        "  - repo: local\n    hooks:\n      - id: b-hub-test-guard\n"
        '        name: "b-hub: fix the code, not the test"\n'
        "        entry: python .b-hub/scripts/test_guard.py --staged\n"
        "        language: python\n" + dep + "        pass_filenames: false\n"
    )
    if protected:
        block += (
            "      - id: b-hub-protected-paths\n"
            '        name: "b-hub: protected paths (.b-hub/policy.toml)"\n'
            "        entry: python .b-hub/scripts/protected_check.py --staged\n"
            "        language: python\n" + dep + "        pass_filenames: false\n"
        )
    return block


def precommit_block(marketplace: str, rev: str) -> str:
    return (
        f"  - repo: https://github.com/{marketplace}\n    rev: {rev}\n    hooks:\n"
        "      - id: b-hub-test-guard\n      - id: b-hub-protected-paths\n"
    )


def merge_precommit(root: Path, marketplace: str, rev: str, rep: Report) -> None:
    path = root / ".pre-commit-config.yaml"
    if not path.exists():
        header = "# Install once per clone: pip install pre-commit && pre-commit install\nrepos:\n"
        save(path, header + precommit_block(marketplace, rev))
        rep.add("created", ".pre-commit-config.yaml")
        return
    text = path.read_text(encoding="utf-8")
    new = text
    for legacy in (legacy_block(True), legacy_block(False)):
        new = new.replace(legacy, "")
    if REV_LINE.search(new):
        new = REV_LINE.sub(lambda m: m.group(1) + rev, new)
    else:
        new = (new if new.endswith("\n") else new + "\n") + precommit_block(marketplace, rev)
    if new == text:
        rep.add("kept", ".pre-commit-config.yaml")
        return
    save(path, new)
    rep.add("updated", ".pre-commit-config.yaml")


def remove_legacy(root: Path, rep: Report) -> None:
    for rel in (".b-hub/scripts", ".b-hub/VERSION"):
        path = root / rel
        if path.is_dir():
            shutil.rmtree(path)
            rep.add("removed", rel + "/")
        elif path.exists():
            path.unlink()
            rep.add("removed", rel)


def merge_gitignore(root: Path, rep: Report) -> None:
    path = root / ".gitignore"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    if ".claude/worktrees/" in text:
        rep.add("kept", ".gitignore")
        return
    sep = "" if not text or text.endswith("\n") else "\n"
    save(path, text + sep + "\n# b-hub: Spoke worktree pods\n.claude/worktrees/\n")
    rep.add("updated" if text else "created", ".gitignore")


def run(args: argparse.Namespace) -> Report:
    root = Path(args.target).resolve()
    rep = Report()
    rev = pin(args.marketplace)
    write(root / ".b-hub" / "policy.toml", policy_text(args), args.force, rep, root)
    remove_legacy(root, rep)

    for src in sorted((TEMPLATES / "hubs").glob("*.md")):
        copy(src, root / "docs" / "hubs" / src.name, args.force, rep, root)
    for src in sorted((TEMPLATES / "github").rglob("*")):
        if not src.is_file():
            continue
        rel = src.relative_to(TEMPLATES / "github")
        text = src.read_text(encoding="utf-8")
        text = text.replace("__B_HUB_REPO__", args.marketplace)
        text = text.replace("__B_HUB_REF__", rev)
        write(root / ".github" / rel, text, args.force or rel == WORKFLOW, rep, root)

    merge_precommit(root, args.marketplace, rev, rep)
    merge_gitignore(root, rep)
    return rep


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--target", default=".")
    parser.add_argument("--test-cmd", default="")
    parser.add_argument("--lint-cmd", default="")
    parser.add_argument("--languages", nargs="*", default=["python", "javascript", "go", "java"])
    parser.add_argument("--protected", nargs="*", default=[])
    parser.add_argument("--band3", nargs="*", default=[], help="paths that force Band 3")
    parser.add_argument("--marketplace", default=MARKETPLACE, help="owner/repo of b-hub")
    parser.add_argument("--force", action="store_true", help="overwrite existing templates")
    args = parser.parse_args(argv)
    if not (Path(args.target) / ".git").exists():
        print(f"{args.target} is not the root of a git repository.", file=sys.stderr)
        return 2
    rep = run(args)
    print("\n".join(rep.lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
