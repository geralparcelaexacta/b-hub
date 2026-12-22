---
name: hub
description: Kick off and steer a strategic Hub — one living spec per multi-PR initiative (Intent -> Spec -> Plan -> Conclusion), tracked as a GitHub parent issue. Use when the user runs /b-hub:hub with context, starts an initiative bigger than one PR, or asks to close, promote or demote a Hub. Single-PR work is a Spoke (/b-hub:spoke) under a Hub, [BAU] or [LEARN].
---

# Hub: one living spec per initiative

The text after the command is the **kickoff context**. Subcommands: `new` (default), `spec`, `plan`, `close`, `promote <spoke#>`, `demote <hub#>`.

**Before anything else**:
- **No git repo here** (`git rev-parse --show-toplevel` fails): run `/b-hub:init` from its Step 0. It finds or creates the repo, sets it up, then comes back here with the same context.
- **Repo without `.b-hub/policy.toml`**: say the repo isn't set up and offer `/b-hub:init`.
Policy is `.b-hub/scripts/default-policy.toml` merged with `.b-hub/policy.toml`. The template is `docs/hubs/_template.md`.

**Python command.** The scripts below are written as `python3 …`. On Windows, use `py -3 …` (or `python …`) instead.

State lives in two places:
- The **Hub doc** `docs/hubs/<slug>.md` holds the spec. It changes through PRs.
- The **GitHub issue** labelled `hub` holds status. Spokes are its sub-issues.

**Superpowers ownership.** This skill orchestrates; Superpowers does the craft. Where they conflict, these rules win:
- Everything goes into **this one Hub doc**, not into `docs/superpowers/specs|plans/`.
- Ask **2–3 questions at once, each with a recommended default**, not one at a time.
- The Plan is **executed one step per PR** via `/b-hub:spoke`, not all at once.

If Superpowers isn't installed, follow the same stages using the instructions here.

**Gates and self-checks.** Before leaving a stage, run its `[checklists.<stage>]` and show it ticked in the brief. A stage stops for the human only if it is in `[gates].always` or in the Hub's `[bands.N].gates`. Otherwise, continue after the self-check.

## new <context>: Intent  →  gate: intent (always)
1. Inspect first: the README, docs, and the code and tests the context touches. Never ask what the repo answers.
2. Run **superpowers:brainstorming** for understanding and approaches. Ask at most `[intent].max_questions` sharp questions in **one** message, each with a recommended default. Then stop and wait.
3. Fill **Intent** in plain language with **zero file paths or code symbols**: problem, desired outcome, affected users/systems, constraints, open questions.
4. Create the doc (`status: intent`) and the issue, then record the issue number in the front matter:
   `gh issue create --label hub --title "[HUB] <title>" --body-file <brief.md>`
5. **Gate (intent)**: the human approves the Intent.

## spec: The Pair  →  gate: spec (if the Band lists it)
Fill **Spec**:
- Definition of Done as testable bullets.
- `target_paths` in the front matter.
- Resolved questions.
- Risk Band with reasoning. Any path in `[bands.3].trigger_paths` forces Band 3.

**Escalate contradictions before coding.** If the Intent conflicts with repo conventions (CLAUDE.md, AGENTS.md), documented design, or existing behaviour or tests, list it under *Escalations* and stop. Set `status: spec`.
**Gate (spec)** if `[bands.N].gates` lists it. Otherwise continue to `plan`.

## plan  →  gate: plan (if the Band lists it)
Run **superpowers:writing-plans** with these additions, writing into the Hub doc's Plan:
- Files that change.
- The full horizon `[Step 1]..[Step K]` with open numbering. Each step is one PR with its own quantifiable proof.
- **3-Question Risk Interrogation**: What could break? Riskiest step? Rejected alternatives, and why?
- **Model routing**: score the 4 `[routing].axes` 1–3, then recommend model and effort.
- **Stranger Clarity Check**: reread as a fresh session with no chat history. Every step must be executable from this doc and the repo alone.

Set `status: plan`. **Gate (plan)** if the Band lists it (show Spec and Plan together). Then run `/b-hub:spoke next <slug>`.

## close: Conclusion
After the last Spoke merges:
1. Fill **Conclusion**: what shipped, measured proof, deviations from the Plan, follow-ups (new Hubs or BAU issues), 2x-rule candidates.
2. Set `status: concluded`.
3. `git worktree remove <worktrees_dir>/<slug>` and delete its merged branches.
4. Close the issue.
5. Apply the 2x rule (base rules) to the Conclusion's follow-ups and candidates.

## promote <spoke#> / demote <hub#>
- **Promote** (a Spoke outgrew one PR): run `new` reusing what's known, re-parent the Spoke under the new Hub as `[Step 1]`, and update the old Hub's Plan.
- **Demote** (a Hub fits in one PR): re-parent its issue under `[BAU]` or `[LEARN]`, swap the `hub` label for `spoke`, and set the doc to `status: concluded` with "demoted to #N".

## GitHub sub-issues (REST; works with any gh version)
- Link: `gh api repos/{owner}/{repo}/issues/<HUB>/sub_issues -F sub_issue_id=$(gh api repos/{owner}/{repo}/issues/<SPOKE> --jq .id)`
- Unlink: `gh api -X DELETE repos/{owner}/{repo}/issues/<HUB>/sub_issue -F sub_issue_id=<id>`
- List: `gh api repos/{owner}/{repo}/issues/<HUB>/sub_issues --jq '.[] | [.number,.state,.title] | @tsv'`

## Gate texts (every gate, issue and PR)
- Start with a **plain-language brief** (≤ 8 lines, no jargon): what, why, risk, and what the human must decide.
- Put all technical detail inside `<details><summary>Technical detail</summary>…</details>`.
- **Stay in step**: ask for a gate once, don't re-ask, and don't start the next stage early.
