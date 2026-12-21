## Brief (plain language)
<!-- ≤ 8 lines, no jargon: what changed, why, what could go wrong, what you need to check. -->


Closes #<!-- spoke issue -->  ·  Hub: #<!-- hub issue -->  ·  Step <!-- N/K -->
**Band:** <!-- 1 / 2 / 3 -->  ·  **Human Review Level:** <!-- H1 / H2 / H3, from pre-merge-reviewer -->

<details><summary>Technical detail</summary>

### Proof
- Tests before → after: <!-- e.g. 354 passed → 361 passed -->
- Red-first evidence (failing assertion before the fix):
- Flake re-runs (Band 2/3): <!-- N/N green -->
- Definition-of-Done items covered:

### Verification
- pre-merge-reviewer: <!-- verdict, blockers fixed -->
- runtime-verifier (Band 3): <!-- flows checked, PASS/FAIL -->

### Plan sync
<!-- "none", or how the Hub Plan was updated for a detour -->

### Rollback (Band 3: required and rehearsed)
- [ ] Rollback rehearsed
```bash
git revert --no-edit <merge-sha>
```

</details>
