---
name: spoke
description: Execute exactly one Spoke (one Plan step of a Hub, or one [BAU]/[LEARN] chore) as one PR in its own worktree pod. Use for /b-hub:spoke next|finish|close, or whenever code is about to change in a b-hub repo. Covers the WIP check, overlap check, isolation, the model/effort gate, the bridge to the inner TDD loop, and updating the Hub after merge.
---

# Spoke: one step, one PR, one pod

**Sources of truth**: `HUB_SPOKE_BLUEPRINT.md` and the policy (`<plugin-root>/scripts/default-policy.toml` merged with `.b-hub/policy.toml`). Below, `[x]` is a policy key. `<plugin-root>` is the path the base rules print as "b-hub plugin root". The gate, dual-layer and self-check rules in the hub skill apply here too.

**Before anything else**: you must be in a git repo with `.b-hub/policy.toml`. If not, run `/b-hub:init` (its Step 0 handles the no-repo case) and come back with the same arguments.

On Windows, write `py -3` where this says `python3`.

## Usage
```
/b-hub:spoke next <hub-slug>     next Plan step of a strategic Hub (gates: [gates].spoke_strategic)
/b-hub:spoke next <issue#>       a [BAU]/[LEARN] chore filed by /b-hub:hub bau|learn ([gates].spoke_perpetual)
/b-hub:spoke finish              verify, review, open the PR, then the merge gate
/b-hub:spoke close               after merge: update the Hub, redraw, remove the pod
```

## next: prepare, then pause
1. **Parent and WIP.** List the parent's open sub-issues.
   - If one is already open (limit `[wip].per_hub`, or `[wip].perpetual_hub_limit` for an umbrella), resume it instead.
   - **Strategic Hubs**: the Redraw log must have an entry for the last merged step. If it doesn't, do that redraw now (see `close`, step 2) before anything else.
2. **Overlap check**, before any edit:
   `python3 <plugin-root>/scripts/overlap_check.py --hub <slug> <target paths>`
   It compares other branches, worktrees and the `target_paths` of active Hubs. On any overlap, stop and report it: the human decides whether to wait, re-scope or go ahead.
3. **Issue.**
   - Strategic: `gh issue create --label <[labels].spoke> --label band:<N>`, then link it as a sub-issue of the Hub (REST commands are in the hub skill).
   - Perpetual: the issue already exists. Add the Band label.
4. **Pod (isolation tier `[isolation].required_tier`).** Run **superpowers:using-git-worktrees**:
   - Create the worktree at `<[structure].worktrees_dir>/<hub>-s<N>`, on branch `[structure].spoke_branch`, from the up-to-date default branch.
   - Then **verify**. All three must hold, or stop:
     - `git rev-parse --show-toplevel` is that pod path;
     - `git branch --show-current` is the Spoke branch, not the default branch;
     - `git status --porcelain` is empty.
   - From here on, edit only inside the pod. Record the Band there: `python3 <plugin-root>/scripts/review_gate.py band <N>`.
5. **Scratch plan** (Stage 3, scaled by Band), dual-layer, in the issue body:
   - the sections `[bands.N].scratch_plan` lists, as defined under `[tdd]` (files, order, risks, proof, stranger);
   - the first failing test (Band 2/3);
   - the routing: score each of `[routing].axes` with `[routing.rubric]`, take the highest score and map it to `[routing.score.N]`.
   - Perpetual chores: this is their whole Plan. Strategic Spokes: refine the Hub's step, don't repeat it.
6. Self-check `[checklists.spoke_plan]`.
7. **Plan gate: pause.** In the brief, recommend: *"Model **X**, effort **Y**, because <highest-scoring axis>."* If the current session differs, say how to switch (`/model`, effort setting). Wait for an approval word. If the human chooses another model or effort, record it in the issue and go on.

## Inner loop: spec-driven TDD, scaled by `[bands.N].tdd`
Run **superpowers:test-driven-development** inside the pod. b-hub adds the phases below.
- **Band 1** (`tdd = "suite"`): skip to REFACTOR & VERIFY. The existing suite must stay green.
- **Band 2/3** (`"red-green"`): run every phase.

`T` = `python3 <plugin-root>/scripts/tdd_lock.py`. On any long or confusing failure, dispatch the **test-debugger** agent with the command. Act on its `CLASS:` instead of reading raw logs, and run **superpowers:systematic-debugging** before changing code.

1. **Baseline**: run `[commands].test` before any change. Keep its summary line for the PR.
2. **VALID_RED**:
   1. Write the test(s) for the step's behaviour.
   2. Run them. They must compile or import, run, and fail on `[tdd].red_must_fail_on` (an assertion), not on a syntax, import, collection or fixture error. Show the failing lines.
   3. Then run `T arm`. It snapshots `[tdd].baseline_file` and locks every test file.
3. **GREEN**: write the minimal fail-fast implementation in production code only.
   - **The lock**: the b-hub hook **denies** Edit/Write on test files while it is armed. If a test is genuinely wrong, stop and tell the human. Never disarm the lock to get around it.
   - **Plan-Code sync**: if reality diverges from the scratch plan, update the plan (the Hub doc, or the issue for a chore) in the same branch, and say so in the brief.
   - **Flakiness**: re-run each newly added test `[bands.N].flake_reruns` times in a row. Every run must pass. A failure goes to the test-debugger.
4. **REFACTOR & VERIFY**:
   1. Run `T disarm`, then refactor with the suite green.
   2. Run the full `[commands].test` and `[commands].lint`, plus the build if the project has one.
   3. Run `T check`. Explain every test change made after VALID_RED in the PR.
   4. Continue to `finish` for independent verification.

## finish: verify, review, PR, merge gate
1. Run the full `[commands].test`, then `python3 <plugin-root>/scripts/test_guard.py --base <default-branch>`, then **superpowers:verification-before-completion**. Commit everything: the review fingerprints this exact state.
2. Self-check `[checklists.review]`.
3. **Independent verification**: dispatch each agent in `[bands.N].verifiers`. They are read-only, with fresh context. Every dispatch prompt (verifiers and test-debugger) names `<plugin-root>`, the pod path, the Hub slug and the Band.
   - **pre-merge-reviewer**: save its reply as `<git-dir>/b-hub/` `[review].report_file`, run `python3 <plugin-root>/scripts/review_gate.py record`, and put the report in the PR body. For `[review].gate_bands` the hook **denies** `gh pr create|ready|merge` unless that report ends in `[review].verdicts[0]` and nothing changed since `record`. Any later edit means review again.
     - Its last line must be one of `[review].verdicts`.
     - On `CHANGES REQUIRED`, fix the issues and dispatch it again.
   - **runtime-verifier** (Band 3): its last line must be one of `[agents.runtime_verifier].tokens`.
     - On `BEHAVIOR MISMATCH`, fix the issues and dispatch it again.
4. Run **superpowers:finishing-a-development-branch** and choose **open a PR**, using `.github/pull_request_template.md`:
   - brief, then `Closes #<spoke>`;
   - Band label;
   - the reviewer's REVIEW.md: its brief, its Human Review Level, and the Guided Diff Walkthrough for H2/H3;
   - test counts before → after;
   - the ticked review checklist;
   - Band 3 only: `[bands.3].rollback`, rehearsed.
5. **Merge gate.** Ask once for the review at the given H level: H1 is a brief sign-off, H2 means following the walkthrough, H3 is peer review. Merge only on an approval word: `gh pr merge <#> --squash --delete-branch`, or the human merges it.

## close: after the merge
1. **Confirm**: `gh pr view <#> --json state,mergeCommit` shows `MERGED`.
2. **Update the parent** (mandatory). Commit only under `docs/hubs/`, using `[structure].hub_doc_updates`.
   - **Strategic**:
     - tick `[Step N]` with its proof (PR number, test counts);
     - **redraw** `[Step N+1..K]` from what actually merged (add, drop, split or reorder);
     - add one line to the Redraw log: "after Step N: changed … because …".
   - **[LEARN]**: add the finding to `LEARN.md`, one line.
   - **[BAU]**: nothing beyond the closed issue.
3. **Clean up the pod**. Run these from the main checkout:
   1. `git worktree remove <pod>`
   2. `git branch -D <branch>`. Squash merges need `-D`.
   3. `git pull`
   4. If the remote branch survived, run `git push origin --delete <branch>`. If that is refused, tell the human.
4. **Next**:
   - steps left: `/b-hub:spoke next <slug>`;
   - Plan done: `/b-hub:hub <slug> close`;
   - painful Spoke: apply the 2x rule now; don't wait for the Hub to close.
