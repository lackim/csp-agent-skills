---
name: principle-public-api
description: "Apply to any change under include/csp/, or to a type, macro, constant, or build option that users compile against. Public headers are a contract with existing software, including software in orbit."
disable-model-invocation: true
---

# Public API

Users compile flight software against `include/csp/`. They upgrade rarely and cannot always recompile everything.

- **Classify each change:** additive (new function or option), source-breaking (renamed or changed signature, changed macro value), or ABI-breaking (struct layout, enum values, function pointer types, sizes).
- **Prefer additive changes.** Add a function next to the old one rather than changing the old signature.
- **Do not change** the meaning of an existing option, return code, or flag without saying so in the commit and the changelog.
- **Configuration** (`csp_autoconfig.h`, CMake, Meson, and waf options) is API too. Keep the three build systems in step.

**Evidence:** the list of changed public symbols with their class. Run `abi-compliance-checker` when it is available, or predict the result of the upstream ABI CI job.
