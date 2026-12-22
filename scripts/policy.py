"""Load the b-hub policy and parse Hub doc front matter.

Policy = scripts/default-policy.toml (shipped next to this file) deep-merged with the
repo's .b-hub/policy.toml when present.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python < 3.11
    import tomli as tomllib  # type: ignore[no-redef]

HERE = Path(__file__).resolve().parent
REPO_POLICY = Path(".b-hub") / "policy.toml"


def repo_root(start: Path | None = None) -> Path:
    out = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        cwd=start,
    )
    return Path(out.stdout.strip()) if out.returncode == 0 else (start or Path.cwd())


def merge(base: dict, override: dict) -> dict:
    out = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = merge(out[key], value)
        else:
            out[key] = value
    return out


def load_policy(root: Path | None = None) -> dict:
    with open(HERE / "default-policy.toml", "rb") as fh:
        policy = tomllib.load(fh)
    repo_file = (root or repo_root()) / REPO_POLICY
    if repo_file.exists():
        with open(repo_file, "rb") as fh:
            policy = merge(policy, tomllib.load(fh))
    return policy


def is_enabled(root: Path) -> bool:
    """A repo opts in to b-hub guards by having .b-hub/policy.toml."""
    return (root / REPO_POLICY).exists()


def read_front_matter(path: Path) -> dict:
    """Minimal YAML-ish front matter: `key: value`, `key: [a, b]`, or `key:` + `  - item`.
    Trailing ` # comments` are stripped."""
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    meta: dict = {}
    current_list: list | None = None
    for line in lines[1:]:
        if line.strip() == "---":
            break
        stripped = line.strip()
        if current_list is not None and stripped.startswith("- "):
            current_list.append(stripped[2:].strip().strip("\"'"))
            continue
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        key, value = key.strip(), value.split(" #", 1)[0].strip()
        if value.startswith("[") and value.endswith("]"):
            items = [v.strip().strip("\"'") for v in value[1:-1].split(",")]
            meta[key] = [v for v in items if v]
            current_list = None
        elif value == "":
            meta[key] = current_list = []
        else:
            meta[key] = value.strip("\"'")
            current_list = None
    return meta


def default_branch(root: Path) -> str:
    """origin's default branch as `origin/<name>`, falling back to origin/main."""
    out = subprocess.run(
        ["git", "symbolic-ref", "--short", "refs/remotes/origin/HEAD"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        cwd=root,
    )
    return out.stdout.strip() if out.returncode == 0 else "origin/main"
