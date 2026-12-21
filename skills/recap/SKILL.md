---
name: recap
description: RECAP shorthand. When the user types RECAP or /b-hub:recap, give a short status of the active Hub/Spoke and the next step. Read-only.
---

Read the active Hub docs (`docs/hubs/*.md`, status not `concluded`), their open Spokes (`gh issue list --label spoke --state open`), the current branch/worktree, and the last test run.

Reply in at most 8 lines:
- **Hub**: title, stage, Band
- **Spoke**: step N/K, branch, PR state
- **Done since last recap**
- **Blocked on / waiting for** (which human gate, if any)
- **Next action** (one line)
