---
hub: <slug>
issue: <#>
status: intent          # intent | spec | plan | executing | concluded
band: <1|2|3>
target_paths: []        # filled at Spec; read by .b-hub/scripts/overlap_check.py
---

# <Title>

> **Brief for the human (plain language, ≤ 8 lines):** what this is, why now, how risky, what you need to decide next.

## 1. Intent
_Plain language only: no file paths, no code names._
- **Problem:**
- **Desired outcome:**
- **Who/what is affected:**
- **Constraints:**
- **Open questions** (≤ 3, each with a recommended default):
  1. … — *Recommended:* …

<details><summary>2. Spec (the Pair)</summary>

- **Definition of Done** (each item testable):
  - [ ] …
- **Target paths:** mirror `target_paths` above.
- **Resolved questions:** Q → answer.
- **Escalations** (policy/design contradictions, raised before any code):
- **Risk Band:** N, because … (Band 3 trigger paths are in `.b-hub/policy.toml`)

</details>

<details><summary>3. Plan</summary>

- **Files that change:**
- **Model routing:** reasoning depth _/3, blast radius _/3, tool-loop intensity _/3, verification strictness _/3 → model/effort
- **3-Question Risk Interrogation**
  - What could break?
  - Riskiest step?
  - Rejected alternatives (and why)?
- **Steps** (each one is one Spoke/PR; redrawn after every merge)
  - [ ] **[Step 1]** … — proof: …
  - [ ] **[Step 2]** … — proof: …
- **Stranger Clarity Check:** [ ] a fresh session with no chat history could execute the next step from this doc and the repo alone.
- **Redraw log:** after Step N merged, changed … because …

</details>

## 4. Conclusion & Learnings
> **Brief:** what shipped and what we learned (plain language, ≤ 8 lines).

<details><summary>Technical detail</summary>

- **Shipped vs DoD** (measured proof):
- **Deviations from Plan** (and why):
- **Follow-ups** (new Hubs, [BAU]/[LEARN] issues):
- **Learnings / 2x-rule candidates:**
- **Toil harvest** (candidate → occurrences → kind → trigger → file):
- **Self-check:** C1 … C5 (or `waive <id>: <reason>`)

</details>
