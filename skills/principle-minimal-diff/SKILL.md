---
name: principle-minimal-diff
description: "Apply to every change. The smallest diff that fully solves the problem, with no drive-by refactors in protocol or stack code."
disable-model-invocation: true
---

# Minimal diff

Reviewers of protocol code must read every line, and each changed line is a chance to change behavior on the wire or in a driver nobody tested.

- Change only what the goal needs. Rename, reformat, or restructure in a separate commit only when the human asked for it.
- Prefer deleting code to adding it. A fix that adds a layer, a flag, or a wrapper needs a reason that you can state.
- Do not add defensive checks for states that cannot happen. Fix the cause (see the **bug-fix** playbook).
- Keep the existing style of the file, even if you prefer another.
- After the change, read the whole diff once more and remove each hunk that the goal does not need.

**Evidence:** `git diff --stat`, and a one-line reason for each changed file.
