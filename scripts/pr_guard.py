"""CI guard for pull requests: the hard invariants of the b-hub workflow.

1. No orphans: a code PR closes a Spoke issue that is a sub-issue of a Hub.
   A PR that only touches the Hub docs dir references a `hub` issue instead.
2. WIP: the parent Hub has at most `wip.per_hub` open Spokes
   (`wip.perpetual_hub_limit` for [BAU]/[LEARN]).
3. Exactly one Band label. Band 3 needs a ticked "Rollback rehearsed" box.
4. No test weakening, unless a human added the `tests-approved` label.

Runs in GitHub Actions (needs GH_TOKEN, GITHUB_EVENT_PATH, GITHUB_REPOSITORY).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_guard  # noqa: E402
from policy import load_policy, repo_root  # noqa: E402

CLOSES = re.compile(r"(?i)\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s+#(\d+)")
REFS = re.compile(r"#(\d+)")
QUERY = """
query($o: String!, $r: String!, $n: Int!) {
  repository(owner: $o, name: $r) {
    issue(number: $n) {
      labels(first: 20) { nodes { name } }
      parent {
        number title
        subIssues(first: 100) { nodes { number state } }
      }
    }
  }
}"""


def issue(owner: str, repo: str, number: int) -> dict | None:
    out = subprocess.run(
        ["gh", "api", "graphql", "-H", "GraphQL-Features: sub_issues", "-f", f"query={QUERY}",
         "-F", f"o={owner}", "-F", f"r={repo}", "-F", f"n={number}"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
    )  # fmt: skip
    if out.returncode != 0:
        return None
    return json.loads(out.stdout)["data"]["repository"]["issue"]


def changed_files(base: str) -> list[str]:
    out = subprocess.run(
        ["git", "-c", "core.quotepath=off", "diff", "--name-only", f"{base}...HEAD"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    return out.stdout.split()


def main() -> int:
    policy = load_policy(repo_root())
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    pr = event["pull_request"]
    body = pr.get("body") or ""
    labels = {lb["name"] for lb in pr["labels"]}
    owner, repo = os.environ["GITHUB_REPOSITORY"].split("/")
    base = f"origin/{pr['base']['ref']}"
    errors: list[str] = []

    # 3. Band
    bands = labels & set(policy["labels"]["bands"])
    if len(bands) != 1:
        errors.append(
            f"Add exactly one Band label {policy['labels']['bands']} (found {sorted(bands)})."
        )
    if policy["labels"]["bands"][-1] in bands and not re.search(
        r"(?i)-\s*\[x\]\s*rollback rehearsed", body
    ):
        errors.append("Band 3: tick '- [x] Rollback rehearsed' after running the rollback once.")

    # 1 + 2. Ancestry and WIP
    files = changed_files(base)
    hubs_dir = policy["structure"]["hubs_dir"].rstrip("/") + "/"
    docs_only = bool(files) and all(f.startswith(hubs_dir) for f in files)
    if docs_only:
        refs = [issue(owner, repo, int(n)) for n in REFS.findall(body)]
        hub_label = {"name": policy["labels"]["hub"]}
        if not any(i and hub_label in i["labels"]["nodes"] for i in refs):
            errors.append("Hub-doc PR: reference its Hub issue (e.g. 'Refs #12').")
    else:
        closes = CLOSES.findall(body)
        if not closes:
            errors.append("No orphans: the PR body must say 'Closes #<spoke issue>'.")
        for n in closes:
            info = issue(owner, repo, int(n))
            if info is None:
                errors.append(f"#{n}: could not read issue (sub-issues API).")
                continue
            parent = info["parent"]
            if not parent:
                errors.append(f"#{n} is an orphan: make it a sub-issue of a Hub, [BAU] or [LEARN].")
                continue
            perpetual = any(
                parent["title"].startswith(p) for p in policy["structure"]["perpetual_hubs"]
            )
            limit = policy["wip"]["perpetual_hub_limit" if perpetual else "per_hub"]
            open_spokes = [
                s["number"] for s in parent["subIssues"]["nodes"] if s["state"] == "OPEN"
            ]
            if len(open_spokes) > limit:
                errors.append(
                    f"WIP: Hub #{parent['number']} has {len(open_spokes)} open Spokes "
                    f"{open_spokes} (limit {limit}). Finish one before starting another."
                )

    # 4. Tests
    if policy["labels"]["tests_approved"] not in labels:
        if test_guard.main(["--base", base]) != 0:
            errors.append("Test-weakening guard failed (see above).")

    for e in errors:
        print(f"::error::{e}")
    if not errors:
        print("Workflow guard: all invariants hold.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
