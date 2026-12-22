"""Every policy key cited as `[table].key` in skills, agents and rules must exist."""

import re

from conftest import PLUGIN
from policy import load_policy

REF = re.compile(r"\[([a-z][a-z0-9_.N]*)\](?:\.([a-z_]+))?")
DOCS = [*PLUGIN.glob("skills/*/SKILL.md"), *PLUGIN.glob("agents/*.md"), PLUGIN / "rules/base.md"]


def resolve(policy: dict, table: str, key: str | None) -> bool:
    for band in ("1", "2", "3") if ".N" in table or table.endswith(".N") else (None,):
        node = policy
        parts = table.replace("N", band).split(".") if band else table.split(".")
        for part in parts + ([key] if key else []):
            if not isinstance(node, dict) or part not in node:
                break
            node = node[part]
        else:
            return True
    return False


def test_every_cited_policy_key_exists(tmp_path):
    policy = load_policy(tmp_path)
    missing = []
    for doc in DOCS:
        for n, line in enumerate(doc.read_text(encoding="utf-8").splitlines(), 1):
            for table, key in REF.findall(line):
                if table in {"x"} or table.startswith("step"):
                    continue
                if not resolve(policy, table, key or None):
                    missing.append(
                        f"{doc.relative_to(PLUGIN)}:{n} [{table}]{'.' + key if key else ''}"
                    )
    assert not missing, "\n".join(missing)
