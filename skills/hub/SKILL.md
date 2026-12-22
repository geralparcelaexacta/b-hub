---
name: hub
description: Outer loop of b-hub. Kick off, capture (--quick), steer and close a strategic Hub (Intent -> Spec -> Plan -> Conclusion & Learnings), file [BAU]/[LEARN] chores, and convert between Spoke and Hub. Use for /b-hub:hub with context, for any initiative bigger than one PR, or to close, promote or demote. One-PR work is a Spoke (/b-hub:spoke).
---

# Hub: the outer loop

**Sources of truth.** Read them, don't restate them:
- `HUB_SPOKE_BLUEPRINT.md` (plugin root): model and invariants.
- Policy: `<plugin-root>/scripts/default-policy.toml` merged with `.b-hub/policy.toml`. Below, `[x]` means a policy key. `<plugin-root>` is the path the base rules print as "b-hub plugin root".
- `docs/hubs/_template.md`: the Hub doc.

**Before anything else**:
- No git repo: run `/b-hub:init` from its Step 0, then come back with the same arguments.
- No `.b-hub/policy.toml`: offer `/b-hub:init`.

On Windows, write `py -3` where this says `python3`.

## Usage
```
/b-hub:hub <context>                    new strategic Hub, sharp questions
/b-hub:hub --brainstorm <context>       new Hub, interactive brainstorming instead of questions
/b-hub:hub --quick <context>            one-shot capture, no questions, parked at Intent
/b-hub:hub bau|learn <context>          a chore or experiment under a perpetual umbrella
/b-hub:hub <slug> [spec|plan|close]     resume or advance a Hub
/b-hub:hub promote <spoke#> | demote <hub#>
```

## Rules on every stage
1. **Inspect before asking.** Read the README, docs, CLAUDE.md/AGENTS.md, and the code and tests the context touches. Never ask what the repo answers.
2. **Self-check.** Before leaving a stage, run its `[checklists.<stage>]`. Show each id ticked, or `waive <id>: <reason>`. An unticked item with no waiver blocks the stage.
3. **Gates.** A stage stops for the human only if `[gates].hub` or the Hub's `[bands.N].hub_gates` lists it. A gate passes only on one of `[gates].approval_words`. Anything else is feedback: revise and ask **once** more. Never re-ask unprompted, and never start the next stage early.
4. **Dual layer.** Every review text after Intent (Spec, Plan, gate messages, issue bodies, PRs) opens with a plain-language brief of at most 8 lines: what, why, risk, and the decision needed. All technical detail goes inside `<details><summary>Technical detail</summary>…</details>`.
5. **One doc.** Superpowers output goes into this Hub doc, not into `docs/superpowers/`. Its plans run one step per PR via `/b-hub:spoke`, never all at once.
6. **Hub doc writes** (status, ticks, redraws, conclusion) are commits touching only `docs/hubs/`. Commit them as `[structure].hub_doc_updates` says.

## 1. Intent
1. Inspect (rule 1).
2. Clarify, by mode:
   - **Default**: one message with 2 to `[intent].max_questions` sharp questions, each with a *Recommended:* default. Stop and wait.
   - **--brainstorm**: run **superpowers:brainstorming** interactively, but cap it at the same number of questions per message.
   - **--quick**: no questions. Turn each open point into an assumption with its default, marked *Assumed*.
3. Write Intent in **plain language, zero file paths or code symbols**: problem, desired outcome, who/what is affected, constraints, open questions or assumptions.
4. Create the doc from the template (`status: intent`) and the issue:
   `gh issue create --label <[labels].hub> --title "[HUB] <title>" --body-file <brief.md>`
   Record the issue number in the doc's front matter.
5. Self-check `[checklists.intent]`, then the **intent gate**.
   - **--quick** stops here: "Captured as #N. Resume with `/b-hub:hub <slug>`." No gate is asked.

## 2. Spec ("The Pair")
The human's Intent is paired with a testable Spec.
- Definition of Done as testable bullets.
- `target_paths` in the front matter.
- Resolved questions.
- Risk Band with reasoning. Any path in `[bands.3].trigger_paths` forces Band 3.
- **Escalations**: contradictions with repo conventions, documented design, or existing behaviour or tests. List them and stop before any code.

Set `status: spec`. Self-check `[checklists.spec]`. Gate it only if `[bands.N].hub_gates` lists `spec`.

## 3. Plan (WIP = 1)
Run **superpowers:writing-plans**, writing into the doc's Plan section, with these additions:
- The files that change.
- The horizon `[Step 1]..[Step K]` with open numbering. Each step is one Spoke and one PR, with its own measurable proof.
- The 3-question risk interrogation: what could break, the riskiest step, rejected alternatives.
- Routing for each step: score the `[routing].axes` with `[routing.rubric]`, then map to `[routing.score.N]`.
- Stranger Clarity Check.

Set `status: plan`. Self-check `[checklists.plan]`. Gate it if the Band lists `plan`, showing Spec and Plan together. Then set `status: executing` and hand over: `/b-hub:spoke next <slug>`.

Only `[wip].per_hub` Spokes are open per Hub at a time. **After every Spoke merges, the Plan is redrawn.** `/b-hub:spoke close` does this, and it is mandatory before the next Spoke starts.

## 4. Conclusion & Learnings (`close`)
Run this when the last step has merged, or when the Hub is stopped early.
1. **Conclusion**: what shipped against the DoD, with measured proof; deviations from the Plan and why; follow-ups filed as new Hubs or [BAU]/[LEARN] chores.
2. **Learnings**: apply the 2x rule (base rules) to this Hub's review findings, CI failures, redraw log and detours.
3. **Stage 6, toil harvest.** Scan the Hub's history for manual sequences repeated `[harvest].min_repeats`+ times. Propose each as one of `[harvest].kinds`, with its trigger (schedule, event or file pattern). Output a table: candidate → occurrences → kind → trigger → file. Nothing changes until the human picks; picked items become [BAU] chores.
4. Clean up: `git worktree list`, then remove any worktree left under `[structure].worktrees_dir` for this Hub; delete merged branches locally and on origin.
5. Self-check `[checklists.conclusion]`. Set `status: concluded` and close the issue.

## Perpetual umbrellas: `bau` / `learn`
`[BAU]` is for routine chores and fixes, `[LEARN]` for experiments and upskilling. They have no per-initiative Hub doc, so each chore is a **perpetual Spoke** with its own lightweight flow (`[gates].spoke_perpetual`):
1. **Intent**: plain language, as in stage 1, written in the issue body.
   - `gh issue create --label <[labels].spoke> --title "<title>" --body-file <brief.md>`
   - Link it as a sub-issue of the [BAU]/[LEARN] issue. The numbers are in `docs/hubs/BAU.md` / `LEARN.md`.
   - Self-check `[checklists.intent]`. **Intent gate.**
2. Hand over to `/b-hub:spoke next <issue#>`. That writes the Plan, runs the **plan gate**, then executes.

`--quick bau|learn <context>` files the issue with assumptions and stops, with no gate.
`[wip].perpetual_hub_limit` caps the open chores under each umbrella.

## Conversion
- **promote <spoke#>**: the Spoke outgrew one PR.
  1. Run stage 1 reusing what is known; the questions cover only the gaps.
  2. Re-parent the Spoke under the new Hub as `[Step 1]`.
  3. Remove the step from its old Hub's Plan and note it in that Hub's redraw log.
- **demote <hub#>**: the Hub fits in one PR.
  1. Re-parent its issue under [BAU] or [LEARN] and swap `[labels].hub` for `[labels].spoke`.
  2. Set the doc to `status: concluded` with "demoted to #N".
  3. Continue with `/b-hub:spoke next <issue#>`.

## GitHub sub-issues (REST; works with any gh version)
- Link: `gh api repos/{owner}/{repo}/issues/<PARENT>/sub_issues -F sub_issue_id=$(gh api repos/{owner}/{repo}/issues/<CHILD> --jq .id)`
- Unlink: `gh api -X DELETE repos/{owner}/{repo}/issues/<PARENT>/sub_issue -F sub_issue_id=<id>`
- List: `gh api repos/{owner}/{repo}/issues/<PARENT>/sub_issues --jq '.[] | [.number,.state,.title] | @tsv'`
