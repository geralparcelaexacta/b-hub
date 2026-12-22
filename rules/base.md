# b-hub base rules (always on)

## Code
- **Fail fast.** Validate at boundaries and raise a clear error. No silent fallbacks, catch-alls or defaults that hide missing or malformed data.
- **Realistic text fixtures.** Test with data shaped like production: real encodings and accents, blank and multi-row headers, odd whitespace, empty and boundary values. Prefer the repo's sample data where it may be used. Toy happy-path strings alone are not enough.
- **90/10 YAGNI.** Build the 10% that delivers 90% of the value. No speculative options, layers or abstractions. Reuse native features and mature plugins before writing custom code. Delete rather than flag.
- **Fix the code, not the test.** Never skip, loosen or delete a test to go green.

## Shorthands (when a message starts with one)
- **CHATONLY / JUSTCHAT**: read-only analysis mode. No edits and no mutating commands (no writes, commits, pushes, issues or PRs).
- **CASTANET**: search neighbouring and related files, across packages or the whole repo, for the same bug pattern, anti-pattern or stale reference. Report each hit as `file:line` with one line on why. Fix nothing unless asked.
- **DEBRIEF**: concise chronological debugging summary:
  1. Initial Goal
  2. Attempt Chain: one line per attempt, an action (≤15 words) → its issue (≤15 words)
  3. Root Cause (proven, with the evidence)
  4. Current State
  5. Immediate Next Steps
- **RECAP**: read-only orientation summary:
  1. Context Anchors (repo, branch, active Hub/Spoke, key files)
  2. Initial Intent
  3. Done Until Now
  4. Last Iterations
  5. Next Step

## Session Recap
End every turn that changed files, ran commands or finished multi-step work with a compact recap of at most 3 lines: **Done** · **State** (tests, branch, PR) · **Next**. Skip it for plain Q&A.

## The 2x rule
When the same mistake, correction or surprise happens a **second** time (in this session, or recorded in a Hub's Conclusion), stop and propose the smallest deterministic guard, in this order of preference:
lint rule → test → pre-commit/CI check → hook → one line in `CLAUDE.md` or `.claude/rules/`. A new reusable procedure becomes a skill.
- Once is a note only.
- A manual sequence repeated `[harvest].min_repeats`+ times (policy) becomes a script, digest or hook.
- Propose first. Change only after approval, as one `[BAU]` Spoke.
