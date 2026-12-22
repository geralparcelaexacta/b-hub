import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import init
from conftest import PLUGIN, git
from overlap_check import in_flight, overlaps
from policy import is_enabled, load_policy, merge, read_front_matter


# --- policy ---------------------------------------------------------------------
def test_merge_is_deep_and_replaces_lists():
    base = {"a": {"x": 1, "y": [1, 2]}, "b": 2}
    assert merge(base, {"a": {"y": [3]}, "c": 4}) == {"a": {"x": 1, "y": [3]}, "b": 2, "c": 4}


def test_repo_policy_overrides_defaults(repo):
    assert load_policy(repo)["guards"]["protected_paths"] == []
    (repo / ".b-hub").mkdir()
    (repo / ".b-hub/policy.toml").write_text('[guards]\nprotected_paths = ["data/"]\n')
    policy = load_policy(repo)
    assert policy["guards"]["protected_paths"] == ["data/"]
    assert policy["wip"]["per_hub"] == 1  # defaults survive
    assert is_enabled(repo)


def test_front_matter(tmp_path):
    doc = tmp_path / "hub.md"
    doc.write_text(
        "---\nhub: x\nstatus: plan          # intent | spec\ntarget_paths: [src/, tests/]\n"
        "extra:\n  - a\n  - 'b'\n---\nstatus: body\n"
    )
    assert read_front_matter(doc) == {
        "hub": "x",
        "status": "plan",
        "target_paths": ["src/", "tests/"],
        "extra": ["a", "b"],
    }


# --- overlap --------------------------------------------------------------------
@pytest.mark.parametrize(
    "a,b,expected",
    [
        ("src/core/x.py", "src/core/", True),
        ("src/core/", "src/core/x.py", True),
        ("src/db.py", "src/db.py", True),
        ("src/db.py", "src/db_utils.py", False),
        ("src/core_old.py", "src/core", False),
    ],
)
def test_overlaps(a, b, expected):
    assert overlaps(a, b) is expected


def test_in_flight_sees_branches_worktrees_and_active_hubs(repo, tmp_path):
    # another branch changing src/a.py
    git("checkout", "-qb", "spoke/other-s1-x", cwd=repo)
    (repo / "src").mkdir()
    (repo / "src/a.py").write_text("1\n")
    git("add", ".", cwd=repo)
    git("commit", "-qm", "a", cwd=repo)
    git("checkout", "-q", "main", cwd=repo)
    # a branch of the Hub we're working on: not an overlap
    git("branch", "spoke/mine-s1-y", "spoke/other-s1-x", cwd=repo)
    # a worktree with an uncommitted edit
    wt = tmp_path / "wt"
    git("worktree", "add", "-q", "--detach", str(wt), cwd=repo)
    (wt / "README.md").write_text("changed\n")
    # an active and a concluded Hub doc
    hubs = repo / "docs/hubs"
    hubs.mkdir(parents=True)
    (hubs / "active.md").write_text("---\nhub: active\nstatus: plan\ntarget_paths: [lib/]\n---\n")
    (hubs / "done.md").write_text("---\nhub: done\nstatus: concluded\ntarget_paths: [old/]\n---\n")

    sources = in_flight(repo, "main", hub="mine")
    assert sources["branch spoke/other-s1-x"] == ["src/a.py"]
    assert not any("mine" in s for s in sources)
    assert sources["worktree wt"] == ["README.md"]
    assert sources["hub active"] == ["lib/"]
    assert "hub done" not in sources


# --- init -----------------------------------------------------------------------
def run_init(repo, *extra):
    return init.main(
        ["--target", str(repo), "--test-cmd", "pytest -q", "--languages", "python",
         "--protected", "data/", "legacy/", "--band3", "src/db.py", *extra]
    )  # fmt: skip


REV = "0123456789abcdef0123456789abcdef01234567"


@pytest.fixture(autouse=True)
def pinned_rev(monkeypatch):
    monkeypatch.setenv("B_HUB_REV", REV)


def test_init_scaffolds_lean_repo(repo, capsys):
    assert run_init(repo) == 0
    for rel in [
        ".b-hub/policy.toml",
        "docs/hubs/_template.md",
        "docs/hubs/BAU.md",
        "docs/hubs/LEARN.md",
        ".github/pull_request_template.md",
        ".github/ISSUE_TEMPLATE/hub.yml",
        ".github/workflows/b-hub-guard.yml",
        ".pre-commit-config.yaml",
    ]:
        assert (repo / rel).exists(), rel
    for rel in [".b-hub/scripts", ".b-hub/VERSION", ".claude/settings.json"]:
        assert not (repo / rel).exists(), rel
    policy = load_policy(repo)
    assert policy["guards"]["protected_paths"] == ["data/", "legacy/"]
    assert policy["bands"]["3"]["trigger_paths"] == ["src/db.py"]
    assert policy["commands"]["test"] == "pytest -q"
    assert ".claude/worktrees/" in (repo / ".gitignore").read_text()
    rev = REV
    workflow = (repo / ".github/workflows/b-hub-guard.yml").read_text()
    assert f"repository: {init.MARKETPLACE}" in workflow and f"ref: {rev}" in workflow
    precommit = (repo / ".pre-commit-config.yaml").read_text()
    assert f"repo: https://github.com/{init.MARKETPLACE}\n    rev: {rev}" in precommit
    assert "b-hub-test-guard" in precommit and "b-hub-protected-paths" in precommit


def test_init_is_idempotent_and_preserves_user_files(repo, capsys):
    (repo / ".claude").mkdir()
    (repo / ".claude/settings.json").write_text('{"permissions": {"allow": ["Bash(ls)"]}}')
    (repo / ".pre-commit-config.yaml").write_text("repos:\n  - repo: https://x\n    rev: v1\n")
    (repo / ".github").mkdir()
    (repo / ".github/pull_request_template.md").write_text("mine\n")
    run_init(repo)
    capsys.readouterr()
    run_init(repo)
    second = capsys.readouterr().out
    assert (repo / ".github/pull_request_template.md").read_text() == "mine\n"
    assert (
        repo / ".claude/settings.json"
    ).read_text() == '{"permissions": {"allow": ["Bash(ls)"]}}'
    text = (repo / ".pre-commit-config.yaml").read_text()
    assert text.startswith("repos:\n  - repo: https://x\n    rev: v1\n")
    assert text.count("b-hub-test-guard") == 1
    assert "kept     .pre-commit-config.yaml" in second
    assert "kept     .github/workflows/b-hub-guard.yml" in second


def test_init_migrates_a_vendored_repo(repo, capsys):
    (repo / ".b-hub/scripts").mkdir(parents=True)
    (repo / ".b-hub/scripts/policy.py").write_text("# old\n")
    (repo / ".b-hub/VERSION").write_text("0.2.0\n")
    (repo / ".pre-commit-config.yaml").write_text(
        "repos:\n  - repo: https://x\n    rev: v1\n" + init.legacy_block(True)
    )
    (repo / ".github/workflows").mkdir(parents=True)
    (repo / ".github/workflows/b-hub-guard.yml").write_text(
        "run: python .b-hub/scripts/pr_guard.py\n"
    )
    run_init(repo)
    out = capsys.readouterr().out
    assert not (repo / ".b-hub/scripts").exists() and not (repo / ".b-hub/VERSION").exists()
    assert "removed  .b-hub/scripts/" in out
    text = (repo / ".pre-commit-config.yaml").read_text()
    assert ".b-hub/scripts" not in text and "repo: https://x" in text
    assert f"rev: {REV}" in text
    assert (
        ".b-hub-tool/scripts/pr_guard.py"
        in (repo / ".github/workflows/b-hub-guard.yml").read_text()
    )


def test_init_bumps_the_pinned_rev(repo):
    run_init(repo)
    path = repo / ".pre-commit-config.yaml"
    path.write_text(path.read_text().replace(f"rev: {REV}", "rev: v0.1.0"))
    run_init(repo)
    assert f"rev: {REV}" in path.read_text() and "v0.1.0" not in path.read_text()


def test_init_refuses_non_repo(tmp_path):
    assert init.main(["--target", str(tmp_path)]) == 2


def test_plugin_scripts_guard_a_lean_repo(repo):
    run_init(repo)
    (repo / "tests").mkdir()
    (repo / "tests/test_a.py").write_text("def test_a():\n    assert 1\n")
    git("add", ".", cwd=repo)
    git("commit", "-qm", "scaffold", cwd=repo)
    (repo / "tests/test_a.py").write_text(
        "import pytest\n\n@pytest.mark.skip\ndef test_a():\n    pass\n"
    )
    git("add", ".", cwd=repo)
    out = subprocess.run(
        [sys.executable, str(PLUGIN / "scripts/test_guard.py"), "--staged"],
        cwd=repo, capture_output=True, text=True,
    )  # fmt: skip
    assert out.returncode == 1
    assert "[python] new skip" in out.stdout and "assertion(s) removed" in out.stdout


# --- hook -----------------------------------------------------------------------
def hook(payload, project):
    out = subprocess.run(
        [sys.executable, str(PLUGIN / "hooks/guard.py")],
        input=json.dumps(payload), capture_output=True, text=True, check=True,
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(project)},
    )  # fmt: skip
    return json.loads(out.stdout)["hookSpecificOutput"] if out.stdout.strip() else None


def test_hook_is_silent_in_repos_without_b_hub(repo):
    (repo / "data").mkdir()
    assert (
        hook({"tool_name": "Write", "tool_input": {"file_path": str(repo / "data/x")}}, repo)
        is None
    )


def test_hook_denies_protected_and_asks_on_weakening(repo):
    run_init(repo)
    (repo / "data").mkdir()
    denied = hook(
        {"tool_name": "Write", "tool_input": {"file_path": str(repo / "data/x.csv")}}, repo
    )
    assert denied["permissionDecision"] == "deny"

    (repo / "tests").mkdir()
    test_file = repo / "tests/test_a.py"
    test_file.write_text("def test_a():\n    assert f() == 1\n")
    edit = {
        "file_path": str(test_file),
        "old_string": "    assert f() == 1",
        "new_string": "    f()",
    }
    asked = hook({"tool_name": "Edit", "tool_input": edit}, repo)
    assert asked["permissionDecision"] == "ask" and "assertion" in asked["permissionDecisionReason"]

    add = {"file_path": str(test_file), "old_string": "    assert f() == 1",
           "new_string": "    assert f() == 1\n    assert g() == 2"}  # fmt: skip
    assert hook({"tool_name": "Edit", "tool_input": add}, repo) is None
    src = {"file_path": str(repo / "src.py"), "content": "x = 1\n"}
    assert hook({"tool_name": "Write", "tool_input": src}, repo) is None


def test_protected_check_only_fails_on_changes_to_protected_paths(repo):
    run_init(repo)
    (repo / "legacy").mkdir()
    (repo / "legacy/old.py").write_text("x = 1\n")
    git("add", ".", cwd=repo)
    git("commit", "-qm", "base", cwd=repo)

    def check():
        return subprocess.run(
            [sys.executable, str(PLUGIN / "scripts/protected_check.py"), "--staged"],
            cwd=repo, capture_output=True, text=True,
        )  # fmt: skip

    assert check().returncode == 0  # existing protected files are fine
    (repo / "legacy/old.py").write_text("x = 2\n")
    git("add", ".", cwd=repo)
    out = check()
    assert out.returncode == 1 and "legacy/old.py" in out.stdout


# --- Windows-friendliness ---------------------------------------------------------
def test_init_writes_lf_and_hooks_use_their_own_python(repo):
    run_init(repo)
    for rel in [".b-hub/policy.toml", ".pre-commit-config.yaml", "docs/hubs/BAU.md"]:
        assert b"\r\n" not in (repo / rel).read_bytes(), rel
    hooks = (PLUGIN / ".pre-commit-hooks.yaml").read_text()
    assert hooks.count("language: python") == 2 and "language: system" not in hooks


def launcher(payload, project, path=None):
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(project)}
    if path is not None:
        env["PATH"] = path
    bash = shutil.which("bash") or "/bin/bash"
    return subprocess.run(
        [bash, str(PLUGIN / "hooks/guard")],
        input=json.dumps(payload), capture_output=True, text=True, env=env,
    )  # fmt: skip


def test_launcher_runs_the_guard(repo):
    run_init(repo)
    out = launcher({"tool_name": "Write", "tool_input": {"file_path": str(repo / "data/x")}}, repo)
    assert out.returncode == 0
    assert json.loads(out.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX PATH semantics")
def test_launcher_without_python_never_blocks(repo, tmp_path):
    run_init(repo)
    empty = tmp_path / "empty-bin"
    empty.mkdir()
    out = launcher({"tool_name": "Write", "tool_input": {"file_path": "x"}}, repo, path=str(empty))
    assert out.returncode == 0 and out.stdout == ""


def test_hooks_json_forces_bash_shell():
    hook = json.loads((PLUGIN / "hooks/hooks.json").read_text())["hooks"]["PreToolUse"][0]
    assert hook["hooks"][0]["shell"] == "bash"
    assert hook["hooks"][0]["command"].startswith("bash ")


# --- bootstrap_github with a fake gh ---------------------------------------------
FAKE_GH = """\
import json, os, sys
log = os.environ["FAKE_GH_LOG"]
with open(log, "a") as fh:
    fh.write(json.dumps(sys.argv[1:]) + "\\n")
if sys.argv[1:3] == ["issue", "list"]:
    print(json.dumps([{"number": 7, "title": "[BAU] Business as usual"}]))
elif sys.argv[1:3] == ["issue", "create"]:
    print("https://github.com/o/r/issues/12")
"""


@pytest.mark.skipif(sys.platform == "win32", reason="fake gh is a POSIX shim")
def test_bootstrap_creates_labels_and_only_missing_issues(tmp_path):
    bindir = tmp_path / "bin"
    bindir.mkdir()
    (bindir / "fake_gh.py").write_text(FAKE_GH)
    shim = bindir / "gh"
    shim.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{bindir / "fake_gh.py"}" "$@"\n')
    shim.chmod(0o755)
    log = tmp_path / "calls.log"
    env = {
        **os.environ,
        "PATH": f"{bindir}{os.pathsep}{os.environ['PATH']}",
        "FAKE_GH_LOG": str(log),
    }
    out = subprocess.run(
        [sys.executable, str(PLUGIN / "scripts/bootstrap_github.py")],
        env=env, capture_output=True, text=True, check=True,
    )  # fmt: skip
    calls = [json.loads(line) for line in log.read_text().splitlines()]
    assert sum(c[:2] == ["label", "create"] for c in calls) == 6
    creates = [c for c in calls if c[:2] == ["issue", "create"]]
    assert len(creates) == 1 and "[LEARN] Experiments and spikes" in creates[0]
    assert "#7" in out.stdout and "#12" in out.stdout


# --- non-ASCII paths (Windows decodes git output as cp1252 unless told otherwise) ----
def test_every_subprocess_call_decodes_utf8():
    import ast

    for path in [*(PLUGIN / "scripts").glob("*.py"), PLUGIN / "hooks/guard.py"]:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "run":
                kw = {k.arg: k.value for k in node.keywords}
                if "text" in kw:
                    enc = kw.get("encoding")
                    assert (
                        isinstance(enc, ast.Constant) and enc.value == "utf-8"
                    ), f"{path.name}:{node.lineno} decodes with the locale encoding"


def test_guards_work_in_an_accented_folder_with_accented_files(tmp_path):
    root = tmp_path / "Reconciliação"
    root.mkdir()
    git("init", "-q", "-b", "main", cwd=root)
    git("config", "user.email", "t@t", cwd=root)
    git("config", "user.name", "t", cwd=root)
    assert init.main(["--target", str(root), "--protected", "legacy/"]) == 0
    (root / "legacy").mkdir()
    (root / "legacy/conciliação.py").write_text("x = 1\n", encoding="utf-8")
    git("add", ".", cwd=root)
    git("commit", "-qm", "base", cwd=root)
    (root / "legacy/conciliação.py").write_text("x = 2\n", encoding="utf-8")
    git("add", ".", cwd=root)
    out = subprocess.run(
        [sys.executable, str(PLUGIN / "scripts/protected_check.py"), "--staged"],
        cwd=root, capture_output=True, text=True, encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},  # Windows pipes default to cp1252
    )  # fmt: skip
    assert out.returncode == 1 and "legacy/conciliação.py" in out.stdout


# --- TDD lock (VALID_RED -> GREEN -> REFACTOR) -------------------------------------
def tdd(repo, cmd):
    return subprocess.run(
        [sys.executable, str(PLUGIN / "scripts/tdd_lock.py"), cmd],
        cwd=repo, capture_output=True, text=True, encoding="utf-8",
    )  # fmt: skip


def test_tdd_lock_denies_test_edits_only_while_armed_and_checks_red_diff(repo):
    run_init(repo)
    (repo / "tests").mkdir()
    test_file = repo / "tests/test_a.py"
    test_file.write_text("def test_a():\n    assert f() == 1\n")
    git("add", ".", cwd=repo)
    git("commit", "-qm", "base", cwd=repo)
    (repo / "tests/test_new.py").write_text("def test_new():\n    assert g() == 2\n")
    assert tdd(repo, "status").stdout.strip() == "no baseline"

    assert tdd(repo, "arm").returncode == 0
    git_dir = Path(git("rev-parse", "--absolute-git-dir", cwd=repo).stdout.strip())
    assert "+++ b/tests/test_new.py" in (git_dir / "b-hub/red_baseline.diff").read_text()
    assert tdd(repo, "status").stdout.strip() == "armed"
    add = {"file_path": str(test_file), "old_string": "== 1", "new_string": "== 1  # x"}
    denied = hook({"tool_name": "Edit", "tool_input": add}, repo)
    assert denied["permissionDecision"] == "deny" and "GREEN" in denied["permissionDecisionReason"]
    src = {"file_path": str(repo / "src.py"), "content": "def f():\n    return 1\n"}
    assert hook({"tool_name": "Write", "tool_input": src}, repo) is None  # code stays editable
    assert tdd(repo, "check").returncode == 0

    assert tdd(repo, "disarm").returncode == 0
    assert tdd(repo, "status").stdout.strip() == "disarmed"
    assert hook({"tool_name": "Edit", "tool_input": add}, repo) is None
    test_file.write_text("def test_a():\n    assert f() == 1  # refactored\n")
    out = tdd(repo, "check")
    assert out.returncode == 1 and "modified tests/test_a.py" in out.stdout


def test_tdd_lock_is_per_worktree_pod(repo):
    run_init(repo)
    (repo / "tests").mkdir()
    (repo / "tests/test_a.py").write_text("def test_a():\n    assert 1\n")
    git("add", ".", cwd=repo)
    git("commit", "-qm", "base", cwd=repo)
    pod = repo / ".claude/worktrees/hub-s1"
    git("worktree", "add", "-q", str(pod), "-b", "spoke/hub-s1-x", cwd=repo)
    assert tdd(pod, "arm").returncode == 0
    assert tdd(pod, "status").stdout.strip() == "armed"
    assert tdd(repo, "status").stdout.strip() == "no baseline"  # main checkout unaffected
    edit = {"file_path": str(pod / "tests/test_a.py"), "content": "def test_a():\n    pass\n"}
    assert hook({"tool_name": "Write", "tool_input": edit}, pod)["permissionDecision"] == "deny"
    main_edit = {
        "file_path": str(repo / "tests/test_a.py"),
        "content": "def test_a():\n    assert 2\n",
    }
    assert hook({"tool_name": "Write", "tool_input": main_edit}, repo) is None
