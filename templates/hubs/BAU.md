---
hub: bau
issue: <#>
status: executing       # perpetual, never concluded
band: 1
target_paths: []
---

# [BAU] Business as usual

> **Brief:** the perpetual umbrella for routine chores (dependency bumps, small fixes, docs, workflow/config tweaks, 2x-rule fixes from /debrief). Each chore is one Spoke (a sub-issue of the [BAU] issue) and one PR. Nothing is an orphan.

Rules
- A chore that turns out to need more than one PR is **promoted** to its own Hub (`/hub promote`).
- Band is set per Spoke, not here. A Band 3 chore gets full Band 3 ceremony.
- Up to `wip.perpetual_hub_limit` chores may be open at once, but only if their paths do not overlap.
