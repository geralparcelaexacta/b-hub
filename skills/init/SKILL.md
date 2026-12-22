---
name: init
description: Set up b-hub in the current repository (policy, guard scripts, Hub docs, GitHub templates and CI guard, pre-commit hook, plugin settings, labels and [BAU]/[LEARN] issues). Use when the user runs /b-hub:init, a b-hub command finds no .b-hub/policy.toml, or a b-hub command runs with no git repository (it first finds and attaches, or creates, the right repo).
---

# Init: set up b-hub in this repo

The scaffolder is `scripts/init.py` in this plugin. The plugin root is two directories above this skill's base directory, which is shown when the skill loads. If it isn't shown, find it:
`find ~/.claude/plugins -path '*b-hub*/scripts/init.py' | head -1`

**Python command.** The scripts below are written as `python3 …`. On Windows, use `py -3 …` (or `python …`) instead.

## Step 0: no repository yet
Run `git rev-parse --show-toplevel`. If it succeeds, skip to step 1. If it fails, there is no repo here. Keep the command and context the human first typed (for example `/b-hub:hub <context>`), so you can resume them at the end without asking again.
1. **Ask once**, in one message: is this for an **existing** repository or a **new** one? Recommend one, and name the likeliest existing repo from the context:
   - Cloud session (you have `list_repos` / `add_repo`): `list_repos` with a query drawn from the context.
   - Local: `find . -maxdepth 2 -name .git`, plus any folder the human names.
2. **Existing**:
   - Cloud: `add_repo`, clone it as its result says, `register_repo_root`, then `cd` into it.
   - Local: `cd` into the folder, or `git clone <url>` and `cd`.
3. **New**: propose a short name from the context, and ask the stack (language, test framework) as part of the same message.
   - Cloud: `offer_new_repository` with that name, then end the turn. When the human says it exists, `add_repo`, clone, `register_repo_root`, `cd`.
   - Local (ask first): `git init -b main`, commit a one-line README, then `gh repo create <name> --private --source . --push`.
   - An empty repo has no test or lint command yet. Pass the stack's usual ones, or leave them empty and fill `[commands]` in `.b-hub/policy.toml` once code exists.
4. If the repo has no `.b-hub/policy.toml`, run steps 1–6 below. Then **resume the original command with its original context**.

## Steps
1. **Inspect the repo**, read-only:
   - languages and test framework
   - the test and lint commands (README, CLAUDE.md, package.json, pyproject, Makefile, CI)
   - folders that must never be edited (frozen legacy code, real data, generated files)
   - high-blast-radius paths for Band 3 (DB schema and migrations, money or core algorithms, external formats and APIs, auth, deletion or reset paths)
2. **Propose the values** in one message, with your reasoning: `--test-cmd`, `--lint-cmd`, `--languages` (python, javascript, go, java), `--protected`, `--band3`. Wait for approval or edits.
3. **Run** from the repo root:
   `python3 <plugin-root>/scripts/init.py --target . --test-cmd "<cmd>" --lint-cmd "<cmd>" --languages <...> --protected <...> --band3 <...>`
   Show the created / kept / updated report. Existing files are kept; rerun with `--force` only if the human asks.
4. **GitHub** (ask first; it creates labels and two issues): `python3 <plugin-root>/scripts/bootstrap_github.py`. Put the printed issue numbers into the `issue:` fields of `docs/hubs/BAU.md` and `docs/hubs/LEARN.md`.
5. **Tell the human** what is left for them:
   - Commit the scaffold. It's a `[BAU]` chore.
   - Optional, for teams: in GitHub settings, require the `b-hub-guard` check on the default branch.
   - Each clone: `pip install pre-commit && pre-commit install`. The hooks are fetched from the b-hub repo at the pinned commit (`rev`).
   - Nothing of b-hub's code lives in the repo: only `.b-hub/policy.toml`, `docs/hubs/`, `.github/` and `.pre-commit-config.yaml`. Rerunning init after a b-hub update moves the pin to b-hub's current `main` (and migrates repos set up before v0.6.0).
6. Suggest a first `/b-hub:hub <context>`.
