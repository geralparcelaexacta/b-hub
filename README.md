# b-hub

Start here: [HUB_SPOKE_BLUEPRINT.md](HUB_SPOKE_BLUEPRINT.md) (what and why) · [SETUP.md](SETUP.md) (install and configure).

A thin **Hub-and-Spoke** workflow for Claude Code, layered on top of the [Superpowers](https://github.com/obra/superpowers) plugin.

- **Hub** = one initiative, one living spec (`docs/hubs/<slug>.md`: Intent → Spec → Plan → Conclusion) and one GitHub parent issue.
- **Spoke** = one step of the Hub's plan, delivered as one PR, as a sub-issue of the Hub.
- Chores live under a perpetual **[BAU]** Hub and experiments under **[LEARN]**, so nothing is an orphan.

Superpowers does the craft: brainstorming, plan writing, TDD, debugging, worktrees, review, finishing a branch. b-hub adds what Superpowers doesn't have:
- the Hub layer and GitHub ancestry
- **one step at a time** (WIP = 1), with the plan redrawn after every merge
- risk bands and model routing
- an overlap check
- independent read-only reviewers
- hard guards that don't rely on the model obeying prose

## Install (once per computer)

Inside Claude Code:

```
/plugin install superpowers@claude-plugins-official
```
```
/plugin install b-hub --marketplace geralparcelaexacta/b-hub
```

Choose **User** scope so both work in every project. On older Claude Code versions, use the two-step form:

```
/plugin marketplace add geralparcelaexacta/b-hub
```
```
/plugin install b-hub@b-hub
```

This repo is private, so your machine's git must be able to read it (e.g. `gh auth login`).

The same works from a terminal (Command Prompt, PowerShell, bash) without opening Claude Code. `user` scope is the default:

```
claude plugin marketplace add geralparcelaexacta/b-hub
```
```
claude plugin install b-hub@b-hub
```
```
claude plugin install superpowers@claude-plugins-official
```

### Windows

- **Git for Windows** (includes Git Bash): Claude Code runs b-hub's hook through Git Bash.
- **Python 3.11+**, from python.org or `winget install Python.Python.3.12`. The hook finds `python3`, `python` or `py -3` by itself. Where docs say `python3 …`, type `py -3 …`.
- **GitHub CLI** (`winget install GitHub.cli`), for the labels and issues and for `/b-hub:hub`.
- Files written by `init` always use LF line endings.

Without Python the hook is skipped instead of blocking you, but then nothing is guarded locally. CI still guards every PR.

## Set up a project (once per repo)

```
/b-hub:init
```

Started with no repository (say `/b-hub:hub <context>` in an empty session)? `init` first asks whether the work is for an existing repo or a new one, attaches or creates it, sets it up, and then resumes your original command.

Claude inspects the repo and proposes the test command, languages, protected paths and Band 3 paths. After you approve, it runs `scripts/init.py`, which writes:

| Path | Purpose |
|---|---|
| `.b-hub/policy.toml` | This repo's settings. Overrides `scripts/default-policy.toml`. |
| `docs/hubs/` | Hub template plus the `[BAU]` and `[LEARN]` Hub docs |
| `.github/` | PR and issue templates, plus the `b-hub-guard` workflow (checks out b-hub at a pinned commit) |
| `.pre-commit-config.yaml` | b-hub's hooks (test-weakening guard, protected paths), fetched from this repo at a pinned commit (`rev`) |

No b-hub code is copied into the project. Rerun `/b-hub:init` after an update to move the pin to the current `main`; repos set up before v0.6.0 are migrated (vendored `.b-hub/scripts/` removed).

Then (Claude offers these):
- `python3 <plugin-root>/scripts/bootstrap_github.py` creates the labels and the `[BAU]`/`[LEARN]` issues.
- Commit the scaffold.
- Optional, for teams: in GitHub settings, require the `b-hub-guard` check on the default branch.

## Use

| Command | What it does |
|---|---|
| `/b-hub:hub <context>` | New Hub: Intent → **gate** → Spec → Plan (gates per Band), with a self-check per stage. `--brainstorm` for interactive, `--quick` for a one-shot capture |
| `/b-hub:hub bau\|learn <context>` | A chore or experiment under a perpetual umbrella (Intent gate, then the Spoke's Plan gate) |
| `/b-hub:spoke next <hub>\|<issue#>` | Overlap check, sub-issue, worktree pod, Spoke plan and **model/effort gate** |
| `/b-hub:spoke finish` | Verify, independent review by Band, PR, **merge gate** |
| `/b-hub:spoke close` | After merge: tick the step, redraw the Plan, remove the pod |
| `/b-hub:hub <slug> close` | Conclusion & Learnings, 2x rule, toil harvest, cleanup |
| `/b-hub:hub promote <#>` / `demote <#>` | Fix a wrong size estimate |
| `CHATONLY` `CASTANET` `DEBRIEF` `RECAP` | Shorthands defined in `rules/base.md`, loaded into every session |


## What is enforced, not just asked

| Invariant | Claude hook (this plugin) | pre-commit | CI `b-hub-guard` |
|---|---|---|---|
| Protected paths untouched | deny | fail | — |
| No test weakening (skip, xfail, `.only`, fewer tests or assertions) | asks you | fail | fail unless a human adds `tests-approved` |
| PR closes a Spoke that has a parent Hub; WIP per Hub; exactly one Band label; Band 3 rollback ticked | — | — | fail |
| GREEN lock: no test-file edits while `tdd_lock.py` is armed (Edit/Write and shell commands) | deny | — | — |
| No hook bypass (`--no-verify`, `commit -n`, `SKIP=`, `core.hooksPath`) or skipped or negatively filtered tests (`-k "not …"`, `--deselect`, `-DskipTests`…) | deny | — | test guard |
| Generated files (`@generated`, `DO NOT EDIT`, `[guards].generated_paths`) | deny | — | — |
| No scratch/temp artifacts committed (`[guards].scratch_patterns`) | — | fail | — |
| Band 2/3 PR create/merge needs a fresh `REVIEW.md` ending in `READY TO MERGE` | deny (ask if no Band is recorded) | — | — |

The hook is silent in repos without `.b-hub/policy.toml`, so a user-wide install never interferes with other projects. The test guard knows Python (pytest, unittest), JavaScript/TypeScript (Jest, Vitest, Mocha), Go and Java/Kotlin (JUnit).

## Known limits (and the backstop)
- **Shell parsing is best-effort.** The hook reads redirections and common file commands. Writes hidden inside `python -c`, `patch` or `git apply` are not seen. Backstops: `tdd_lock.py check`, the test guard in pre-commit and CI, and reviewer Pass 3.
- **Git can't stop `--no-verify` itself**, because git hooks are exactly what it skips. The Claude hook blocks it for Claude, and CI re-runs the test guard on every PR.
- **The review gate guards Claude's `gh` commands only.** A human merging in the GitHub UI is not checked. Add a ruleset if you ever work in a team.

## Repo layout

```
.claude-plugin/   plugin.json + marketplace.json (this repo is its own marketplace)
skills/           hub, spoke, init
rules/base.md     always-on base rules, loaded by the SessionStart hook
agents/           test-debugger, pre-merge-reviewer, runtime-verifier (read-only)
hooks/            SessionStart (base rules) + PreToolUse guard
scripts/          policy, test_guard, protected_check, overlap_check, pr_guard, init, bootstrap_github
templates/        files init copies into a project
tests/            pytest suite for the scripts
```

Develop: `python3 -m pytest -q`. Validate: `claude plugin validate .`. Bump `version` in both `.claude-plugin/*.json` when releasing.
