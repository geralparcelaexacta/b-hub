---
name: spoke
description: Execute exactly one step of a Hub plan (or one [BAU]/[LEARN] chore) as one PR. Use for /b-hub:spoke next|finish, or whenever code is about to change in a b-hub repo. Enforces WIP=1, plan redraw after each merge, overlap check, worktree isolation, hard TDD and independent review.
---

# Spoke: one step, one PR, one at a time

**Before anything else**, check that you are in a git repo with `.b-hub/policy.toml`. If not, run `/b-hub:init` (its Step 0 handles the no-repo case), then come back with the same arguments.
- **No orphans**: every Spoke is a sub-issue of a Hub, `[BAU]` or `[LEARN]`.
- **Superpowers**: run its skills for the craft, but execute **only this step**. Never the remaining plan.

**Python command.** The scripts below are written as `python3 …`. On Windows, use `py -3 …` (or `python …`) instead.

## next <hub-slug>: materialize exactly one step
1. **WIP**: list the Hub's open sub-issues. If one is open, resume it instead of starting another (limit `[wip].per_hub`; `[wip].perpetual_hub_limit` for `[BAU]`/`[LEARN]`).
2. **Redraw** (from Step 2 on): read what actually merged: the merged PR, `git log`, test counts, surprises. Redraw the remaining `[Step N+1..K]` in the Hub doc to fit reality (add, drop, split, reorder) and note it in the *Redraw log*. The redraw is the first commit of the new Spoke branch.
3. **Overlap**: `python3 .b-hub/scripts/overlap_check.py --hub <slug> <this step's target paths>`. On any overlap, stop and report it to the human.
4. **Issue**: `gh issue create --label spoke --label band:<N>`, with a brief on top and the step inside `<details>`. Link it as a sub-issue (see the hub skill).
5. **Route**: state the recommended model and effort from the step's `[routing]` score. If it differs from the current session, say so and let the human switch.
6. **Isolate**: run **superpowers:using-git-worktrees** with one worktree per Hub at `<worktrees_dir>/<slug>` and branch `spoke/<slug>-s<N>-<short>`. Work only there.

## Inner loop: hard-locked TDD
Run **superpowers:test-driven-development**, plus these rules:
1. **Baseline**: run `[commands].test` before any change and record the summary line for the PR.
2. **Red**: the new test must compile or import, run, and fail **on behaviour** (an assertion), not on a syntax, import or fixture error. Show the failure.
3. **Green**: change production code only. **Fix the code, not the test.** Never skip, xfail, focus, delete or loosen a test to go green. The b-hub hook asks the human if you try, and CI blocks it without `tests-approved`.
4. **Flakiness** (Band 2/3): re-run each new test `[bands.N].flake_reruns` times. It must pass every run.
5. **Detours**: if the implementation departs from the Plan step, update the Hub's Plan in the same PR and say so in the brief.
6. On a confusing failure, run **superpowers:systematic-debugging** before changing anything.

## finish
1. Run the full `[commands].test`, then `python3 .b-hub/scripts/test_guard.py --base <default-branch>`, then **superpowers:verification-before-completion**.
2. Run `[checklists.review]` and put it, ticked, in the PR. Then do an independent review per `[bands.N].verifiers`: dispatch the `pre-merge-reviewer` agent (Band 2+) and the `runtime-verifier` agent (Band 3). Fix blockers, then re-run that verifier.
3. Run **superpowers:finishing-a-development-branch** and choose **open a PR**, using `.github/pull_request_template.md`:
   - brief on top and `Closes #<spoke>`
   - Band label and the reviewer's Human Review Level (`[human_review]`). The merge is the human's gate in every Band
   - test counts before → after
   - Band 3: a one-command rollback, rehearsed, with its box ticked
4. After merge: `/b-hub:spoke next <slug>` (redraw first), or `/b-hub:hub close` when the Plan is done.
