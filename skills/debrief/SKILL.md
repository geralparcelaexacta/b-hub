---
name: debrief
description: DEBRIEF shorthand (Stage 6 compounding). Run at /b-hub:hub close, after a painful Spoke, or when the user types DEBRIEF. Applies the 2x rule and harvests repeated toil.
---

1. **What went wrong or slow?** Draw on this session, the Hub's Conclusion, review findings and CI failures.
2. **2x rule**: for anything that happened **twice** (here or in an earlier Hub's Conclusion), propose the smallest deterministic fix, in this order of preference:
   a lint rule → a test → a pre-commit/CI check → a hook → **one line** in `CLAUDE.md` or `.claude/rules/`.
   For a new reusable procedure, use **superpowers:writing-skills**.
   Prose is the last resort. Things that happened once: note them only.
3. **Toil harvest**: any manual sequence run 3+ times becomes a script in `scripts/`, a scheduled GitHub Action / digest, or a hook. Propose it with its trigger.
4. Output a short table: issue → occurrences → proposed fix → file. Make no changes until the human picks. Then do them as one `[BAU]` Spoke.
