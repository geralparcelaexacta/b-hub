# Setup

Each surface installs the two plugins once. Each project is then set up once with `/b-hub:init`.

## 1. Plugins: once per surface

**PC (CLI, desktop, VS Code):**
```
claude plugin marketplace add anthropics/claude-plugins-official
claude plugin install superpowers@claude-plugins-official
claude plugin marketplace add geralparcelaexacta/b-hub
claude plugin install b-hub@b-hub
```
Requirements:
- `git` and `gh` (`gh auth login`).
- Python 3.9+. On Windows, `py -3`.
- On Windows, Git for Windows as well, because the hooks run in Git Bash.

To update: `claude plugin update b-hub@b-hub`.

**Cloud sessions (claude.ai/code).** In the environment settings, open *Setup script* and add the same four commands, each ending in `|| true`. New sessions then install both plugins, whatever the repository.

**claude.ai chat.**
- Superpowers: add it from the plugin directory.
- b-hub: upload a zip of this repo, renamed `b-hub.plugin`, through *Save plugin*. Upload it again after each release.

## 2. Each project: once per repo
In a Claude Code session inside the repo (or with no repo: `init` will find or create one), run:
```
/b-hub:init
```
Claude proposes the test command, the protected paths and the Band 3 paths, then writes the scaffold. When it asks, let it run b-hub's `scripts/bootstrap_github.py`. That creates the labels and the [BAU]/[LEARN] issues, and writes their numbers into `docs/hubs/*.md`.

Then:
1. Commit the scaffold as a [BAU] chore.
2. In each clone, run `pip install pre-commit && pre-commit install`.

Rerun `/b-hub:init` after a b-hub update: it bumps the pinned b-hub version in the CI workflow and `.pre-commit-config.yaml`. Your `.b-hub/policy.toml` is kept. No b-hub code is copied into projects.

## 3. GitHub features reused (nothing to build)
- **Issues + sub-issues**: Hubs are parents and Spokes are children. Linked through the REST API; works with any `gh` version.
- **Labels**: `hub`, `spoke`, `band:1..3` and `tests-approved` (created by the bootstrap).
- **Actions**: `.github/workflows/b-hub-guard.yml` checks each PR. Actions must be enabled for the repo.
- **PR and issue templates**: under `.github/`.
- **Optional, for teams**: a ruleset that requires the `b-hub-guard` check on the default branch. Solo work doesn't need it, because the hook and pre-commit guard locally.

## 4. Configure
- **Per project**: edit `.b-hub/policy.toml` (any key from `scripts/default-policy.toml`). Tables merge key by key; a list replaces the whole default list.
- **Defaults and behaviour for every project**:
  - edit this repo: `scripts/default-policy.toml`, `rules/base.md`, `skills/`, `agents/`;
  - bump `version` in `.claude-plugin/plugin.json`, `marketplace.json` and `pyproject.toml`;
  - push, then tag `vX.Y.Z` and push the tag: projects' CI and pre-commit pin to it;
  - update each surface as in §1, and rerun `/b-hub:init` in projects to move their pin.

## 5. Verify
```
claude plugin validate .                        # in this repo: manifest, skills, agents, hooks
claude --plugin-dir . plugin details b-hub      # components and always-on token cost
```
In a new session:
- `/plugin` lists **b-hub** and **superpowers** as enabled.
- `/hooks` shows a b-hub **SessionStart** hook and a **PreToolUse** hook.
- Asking "what does CASTANET mean?" gets the definition from `rules/base.md`, with no file read.
- `/b-hub:hub` with no repo asks: existing or new repo?
