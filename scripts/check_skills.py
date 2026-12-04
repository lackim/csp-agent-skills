#!/usr/bin/env python3
"""Check that every skill registers and every cross-reference resolves."""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
errors: list[str] = []

names = set()
for skill in sorted(SKILLS.glob("*/SKILL.md")):
    text = skill.read_text(encoding="utf-8")
    match = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if match is None:
        errors.append(f"{skill}: missing YAML frontmatter")
        continue
    fields = dict(
        line.split(":", 1) for line in match.group(1).splitlines() if ":" in line
    )
    name = fields.get("name", "").strip()
    if name != skill.parent.name:
        errors.append(f"{skill}: name {name!r} does not match folder {skill.parent.name!r}")
    if not fields.get("description", "").strip():
        errors.append(f"{skill}: empty description")
    names.add(skill.parent.name)

documents = list(SKILLS.glob("**/*.md"))
for document in documents:
    text = document.read_text(encoding="utf-8")
    for playbook in re.findall(r"`playbooks/([a-z0-9-]+\.md)`", text):
        if not (SKILLS / "csp-mode" / "playbooks" / playbook).is_file():
            errors.append(f"{document}: unknown playbook {playbook}")
    for reference in re.findall(r"`references/([a-z0-9-]+\.md)`", text):
        if not (SKILLS / "csp-mode" / "references" / reference).is_file():
            errors.append(f"{document}: unknown reference {reference}")
    for principle in re.findall(r"\*\*(principle-[a-z0-9-]+)\*\*", text):
        if principle not in names:
            errors.append(f"{document}: unknown skill {principle}")

router = (SKILLS / "csp-mode" / "SKILL.md").read_text(encoding="utf-8")
for principle in re.findall(r"^- \*\*([a-z0-9-]+)\*\*:", router, re.M):
    if f"principle-{principle}" not in names:
        errors.append(f"csp-mode: principle {principle} has no principle-{principle} skill")
for playbook in (SKILLS / "csp-mode" / "playbooks").glob("*.md"):
    if f"`playbooks/{playbook.name}`" not in router:
        errors.append(f"csp-mode: playbook {playbook.name} is not routed")

for error in errors:
    print(error, file=sys.stderr)
print(f"{len(names)} skills checked, {len(errors)} problems")
sys.exit(1 if errors else 0)
