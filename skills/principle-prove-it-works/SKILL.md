---
name: principle-prove-it-works
description: "Apply before declaring any task done. Verify against the real artifact (a test run, sanitizer output, traffic on a CSP network), not a proxy such as 'it compiles' or a self-report."
disable-model-invocation: true
---

# Prove it works

"It compiles" proves that it compiles. A claim that code works needs the output of a command that exercised it, from this session.

- Verify the real behavior: run the test, send the packet, read the counter. Proxies (file timestamps, earlier runs, the absence of errors in a log that you did not read) do not count.
- When a check fails, suspect the check before the system: wrong binary, stale build, wrong CSP version, or a lab built from another libcsp.
- A passing check shows that the outputs match, not that the fix is right. A fix that silences the symptom, hard-codes the expected value, or works around the cause can pass every check. Explain why the change removes the cause.
- Do not change a check so that it passes. A weakened assertion, a raised threshold, or a skipped test turns verification into a self-report. Report the check as wrong instead.
- Script the check when it will be repeated, so the human can rerun it.
- Say what was not verified. Unverified is acceptable. Unverified presented as verified is not.

The **verify** skill is the standard way to collect this evidence.
