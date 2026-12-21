"""Scaffold b-hub into a target repo. Idempotent: existing files are kept unless --force.

Writes:
  .b-hub/policy.toml            repo overrides of scripts/default-policy.toml
  .b-hub/scripts/               vendored guard scripts (CI and pre-commit run these)
  docs/hubs/                    Hub template + perpetual [BAU] / [LEARN] Hub docs
  .github/                      PR + issue templates, b-hub-guard workflow
  .claude/settings.json         enables b-hub + Superpowers for every session in this repo
  .pre-commit-config.yaml       local hooks: test guard, protected paths
  .gitignore                    per-Hub worktrees

Usage (Windows: `py -3` instead of `python3`):
  python3 <plugin>/scripts/init.py --target . --test-cmd "python -m pytest -q" \
      --languages python --protected old_code/ data/ --band3 app/core/db.py
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
TEMPLATES = PLUGIN / "templates"
VENDORED = [
    "policy.py",
    "test_guard.py",
    "overlap_check.py",
    "pr_guard.py",
    "protected_check.py",
    "bootstrap_github.py",
    "default-policy.toml",
]
MARKETPLACE = "geralparcelaexacta/b-hub"
PRECOMMIT_MARK = "b-hub-test-guard"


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
# (vendored at .b-hub/scripts/default-policy.toml). Edit freely.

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
    if path.exists() and not force:
        rep.add("kept", rel)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    existed = path.exists()
    save(path, text)
    rep.add("updated" if existed else "created", rel)


def copy(src: Path, dst: Path, force: bool, rep: Report, root: Path) -> None:
    write(dst, src.read_text(encoding="utf-8"), force, rep, root)


def merge_settings(root: Path, rep: Report, marketplace: str) -> None:
    path = root / ".claude" / "settings.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    before = json.dumps(data, sort_keys=True)
    data.setdefault("extraKnownMarketplaces", {}).setdefault(
        "b-hub", {"source": {"source": "github", "repo": marketplace}}
    )
    enabled = data.setdefault("enabledPlugins", {})
    enabled.setdefault("b-hub@b-hub", True)
    enabled.setdefault("superpowers@claude-plugins-official", True)
    if json.dumps(data, sort_keys=True) == before:
        rep.add("kept", ".claude/settings.json")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    existed = path.exists()
    save(path, json.dumps(data, indent=2) + "\n")
    rep.add("updated" if existed else "created", ".claude/settings.json")


def precommit_block(protected: list[str]) -> str:
    block = f"""  - repo: local
    hooks:
      - id: {PRECOMMIT_MARK}
        name: "b-hub: fix the code, not the test"
        entry: python .b-hub/scripts/test_guard.py --staged
        language: python
        additional_dependencies: ["tomli; python_version < '3.11'"]
        pass_filenames: false
"""
    if protected:
        block += """      - id: b-hub-protected-paths
        name: "b-hub: protected paths (.b-hub/policy.toml)"
        entry: python .b-hub/scripts/protected_check.py --staged
        language: python
        additional_dependencies: ["tomli; python_version < '3.11'"]
        pass_filenames: false
"""
    return block


def merge_precommit(root: Path, protected: list[str], rep: Report) -> None:
    path = root / ".pre-commit-config.yaml"
    if path.exists():
        text = path.read_text(encoding="utf-8")
        if PRECOMMIT_MARK in text:
            rep.add("kept", ".pre-commit-config.yaml")
            return
        if not text.endswith("\n"):
            text += "\n"
        save(path, text + precommit_block(protected))
        rep.add("updated", ".pre-commit-config.yaml")
    else:
        header = "# Install once per clone: pip install pre-commit && pre-commit install\nrepos:\n"
        save(path, header + precommit_block(protected))
        rep.add("created", ".pre-commit-config.yaml")


def merge_gitignore(root: Path, rep: Report) -> None:
    path = root / ".gitignore"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    if ".claude/worktrees/" in text:
        rep.add("kept", ".gitignore")
        return
    sep = "" if not text or text.endswith("\n") else "\n"
    save(path, text + sep + "\n# b-hub: per-Hub worktrees\n.claude/worktrees/\n")
    rep.add("updated" if text else "created", ".gitignore")


def run(args: argparse.Namespace) -> Report:
    root = Path(args.target).resolve()
    rep = Report()
    write(root / ".b-hub" / "policy.toml", policy_text(args), args.force, rep, root)
    for name in VENDORED:  # always refresh: the plugin owns these
        copy(PLUGIN / "scripts" / name, root / ".b-hub" / "scripts" / name, True, rep, root)
    version = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text())["version"]
    write(root / ".b-hub" / "VERSION", version + "\n", True, rep, root)

    for src in sorted((TEMPLATES / "hubs").glob("*.md")):
        copy(src, root / "docs" / "hubs" / src.name, args.force, rep, root)
    for src in sorted((TEMPLATES / "github").rglob("*")):
        if src.is_file():
            dst = root / ".github" / src.relative_to(TEMPLATES / "github")
            copy(src, dst, args.force, rep, root)

    merge_settings(root, rep, args.marketplace)
    merge_precommit(root, args.protected, rep)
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
