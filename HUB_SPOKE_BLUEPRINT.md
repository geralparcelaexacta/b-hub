# Hub-and-Spoke Blueprint

Shared memory for fresh chats: what this workflow is, what it is built on, and what never changes. Details live in the files linked here; change those, not this summary, unless a decision changes.

## Model
- **Hub**: one multi-PR initiative. One living doc `docs/hubs/<slug>.md` (Intent → Spec → Plan → Conclusion) and one GitHub parent issue labelled `hub`.
- **Spoke**: one Plan step, which is one branch, one worktree, one PR and one sub-issue of its Hub.
- **[BAU]** (routine chores) and **[LEARN]** (experiments) are perpetual Hubs. Small work goes under them, so no Spoke is an orphan.
- **Promote / demote**: a Spoke that outgrows one PR becomes a Hub, and a Hub that fits in one PR becomes a Spoke.

## Lifecycle
```
/b-hub:hub <context>   Intent ──gate──► Spec ─(gate?)─► Plan ─(gate?)─►
/b-hub:spoke next      redraw · overlap check · issue · route · worktree · TDD
/b-hub:spoke finish    tests + guard · review checklist · verifiers · PR ──merge gate──►
                       (repeat per step)
/b-hub:hub close       Conclusion · cleanup · 2x rule
```
The Intent gate and the merge gate always apply. Other gates depend on the Band, and each stage runs its own self-check (see Policy).

## Stack (adopted, not built)
| Need | Tool |
|---|---|
| Harness | Claude Code: PC (CLI, desktop, VS Code), claude.ai/code cloud sessions, claude.ai chat |
| Craft skills (brainstorm, plans, TDD, debugging, worktrees, review, finish branch) | **Superpowers** plugin (`superpowers@claude-plugins-official`) |
| Orchestration (Hubs, Spokes, gates, Bands, guards) | **b-hub** plugin (this repo, its own marketplace) |
| Tracking | GitHub issues + sub-issues, labels, PRs, Actions (`gh` CLI) |
| Isolation | git worktrees (`.claude/worktrees/<hub>`) |
| Local guards | Claude Code hooks + pre-commit |
| Personal config versioning | a private repo with `sync.py` for `~/.claude` (settings, CLAUDE.md, skills) |

## Layout
```
b-hub (plugin)                          each project (written by /b-hub:init)
├── HUB_SPOKE_BLUEPRINT.md  this file   ├── .b-hub/policy.toml      repo overrides
├── SETUP.md                install       ├── .b-hub/scripts/         vendored guards for CI/pre-commit
├── rules/base.md           always-on     ├── docs/hubs/              BAU.md, LEARN.md, <hub>.md
├── scripts/default-policy.toml  POLICY   ├── .github/                PR + issue templates, b-hub-guard.yml
├── skills/ hub, spoke, init              ├── .claude/settings.json   enables both plugins
├── agents/ pre-merge-reviewer,           └── .pre-commit-config.yaml
│          runtime-verifier (read-only)
├── hooks/  SessionStart (rules), PreToolUse (guard)
├── scripts/ policy, test_guard, protected_check, overlap_check, pr_guard, init, bootstrap_github
└── templates/  files init copies
```

## Policy (single source)
`scripts/default-policy.toml`, merged key by key with a repo's `.b-hub/policy.toml`. It holds:
- **Risk Bands 1/2/3**: gates, tests, verifiers, flake reruns, rollback, Band 3 trigger paths.
- **Stage self-check checklists**: intent, spec, plan, review.
- **Routing rubric**: 4 axes scored 1–3 → model and effort.
- **Human review levels**: H1 brief sign-off · H2 guided diff walkthrough · H3 peer review.
- WIP limits, protected paths, the test-guard config and labels.

## Base rules (always on)
`rules/base.md`, injected by the plugin's SessionStart hook in every session where b-hub is enabled. It covers:
- fail-fast code, realistic fixtures and 90/10 YAGNI;
- the shorthands CHATONLY/JUSTCHAT, CASTANET, DEBRIEF and RECAP;
- the end-of-turn Session Recap;
- the 2x rule.

## Non-negotiable invariants
1. **WIP = 1** open Spoke per Hub (up to 3 independent chores under [BAU]/[LEARN]).
2. **One step = one PR.** The remaining Plan is redrawn from what actually merged before each new Spoke.
3. **No orphans.** Every Spoke is a sub-issue of a Hub, [BAU] or [LEARN].
4. **Intent is plain language**: no file paths or code symbols, and at most 3 questions, each with a recommended default.
5. **Hard TDD.** The test fails on behaviour first. Fix the code, not the test. Weakening a test needs the human (hook "ask", CI label `tests-approved`).
6. **Protected paths are never edited.** The hook denies them and pre-commit/CI check them again.
7. **Overlap check before every Spoke.** Stop on a conflict with another branch, worktree or active Hub.
8. **Independent, read-only verifiers** by Band. The author never reviews their own Spoke.
9. **Every gate text** opens with a plain brief (≤ 8 lines), with detail inside `<details>`. Ask once; no nagging.
10. **Escalate contradictions before coding.** Never silently code around repo conventions.
11. **Deterministic over prose.** A repeat mistake becomes a lint rule, test, check or hook (2x rule) before it becomes a line of text.
12. **Adopt before build.** Superpowers and native features first; b-hub stays a thin delta.
