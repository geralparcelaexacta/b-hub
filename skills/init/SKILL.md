---
name: init
description: Set up b-hub in the current repository (policy, guard scripts, Hub docs, GitHub templates and CI guard, pre-commit hook, plugin settings, labels and [BAU]/[LEARN] issues). Use when the user runs /b-hub:init or a b-hub command finds no .b-hub/policy.toml.
---

# Init: set up b-hub in this repo

The scaffolder is `scripts/init.py` in this plugin. The plugin root is two directories above this skill's base directory, which is shown when the skill loads. If it isn't shown, find it:
`find ~/.claude/plugins -path '*b-hub*/scripts/init.py' | head -1`

**Python command.** The scripts below are written as `python3 …`. On Windows, use `py -3 …` (or `python …`) instead.

1. **Inspect the repo**, read-only:
   - languages and test framework
   - the test and lint commands (README, CLAUDE.md, package.json, pyproject, Makefile, CI)
   - folders that must never be edited (frozen legacy code, real data, generated files)
   - high-blast-radius paths for Band 3 (DB schema and migrations, money or core algorithms, external formats and APIs, auth, deletion or reset paths)
2. **Propose the values** in one message, with your reasoning: `--test-cmd`, `--lint-cmd`, `--languages` (python, javascript, go, java), `--protected`, `--band3`. Wait for approval or edits.
3. **Run** from the repo root:
   `python3 <plugin-root>/scripts/init.py --target . --test-cmd "<cmd>" --lint-cmd "<cmd>" --languages <...> --protected <...> --band3 <...>`
   Show the created / kept / updated report. Existing files are kept; rerun with `--force` only if the human asks.
4. **GitHub** (ask first; it creates labels and two issues): `python3 .b-hub/scripts/bootstrap_github.py`. Put the printed issue numbers into the `issue:` fields of `docs/hubs/BAU.md` and `docs/hubs/LEARN.md`.
5. **Tell the human** what is left for them:
   - Commit the scaffold. It's a `[BAU]` chore.
   - In GitHub settings, require the `b-hub-guard` check on the default branch.
   - Each clone: `pip install pre-commit && pre-commit install`.
6. Suggest a first `/b-hub:hub <context>`.
