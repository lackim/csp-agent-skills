# Protocol change

A change to bytes on the wire changes the protocol, even when the diff looks like a refactor. Spacecraft already in orbit will not be updated. Read the **wire-format** and **public-api** principles before step 1.

1. **Write the impact statement first.** Before any code, write down:
   - which bytes change: header fields, flags, CRC32 or HMAC coverage, RDP fields, framing;
   - which CSP versions are affected (v1, v2, or both);
   - whether a peer running the old code still interoperates, and in which direction;
   - which build options gate it (`CSP_USE_RDP`, `CSP_USE_HMAC`, `CSP_FIXUP_V1_ZMQ_LITTLE_ENDIAN`, ...);
   - whether a public type, macro, or function signature changes.

   If the statement says "breaks interoperability" and the task did not ask for that, stop and ask the human.
2. **Capture the current bytes.** Write a test or a small program that encodes a known packet and asserts the exact bytes, for v1 and v2. It passes before your change. This is the golden reference.
3. **Make the change.** Apply **minimal-diff**. Keep wire structs and bit packing explicit, and avoid compiler-dependent layout (see **portability**).
4. **Update the golden bytes on purpose.** The test from step 2 now fails where you meant it to fail, and only there. Update it and explain each changed byte in the test or commit message.
5. **Prove compatibility.** Exchange traffic between old and new code where the impact statement says they must interoperate. Use a build of the parent commit as the old side. Run it on v1 and v2. When csp-lab is available, use it for both versions (see the **verify** skill).
6. **Check the API and ABI.** If anything under `include/csp/` changed, list each change and say whether it breaks source or binary compatibility. libcsp CI runs an ABI checker on pull requests, so predict its result.
7. **Verify.** Run `references/diff-triggers.md` on the diff, then the **verify** skill with both CSP versions.
8. **Document.** Put the impact statement in the commit body. Note any option or default that users must change.

**Reply:** the impact statement, the old and new bytes for a reference packet on each version, the compatibility evidence, and the **verify** report.
