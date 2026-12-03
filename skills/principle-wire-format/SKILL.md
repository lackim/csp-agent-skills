---
name: principle-wire-format
description: "Apply to anything that changes bytes on the wire: CSP ID/header packing (v1 or v2), CRC32, HMAC, RDP, SFP, or interface framing (KISS, CAN fragmentation, ZMQ). A wire change is a protocol change, not a refactor."
disable-model-invocation: true
---

# Wire format

Peers that you cannot update read the bytes you send: ground stations, other subsystems, and spacecraft in orbit. A change that alters one bit of the encoded output is a protocol change, whatever the diff looks like.

- **Name it.** If the encoded bytes for any input change, use the **protocol-change** playbook.
- **Both versions.** CSP v1 (32-bit header, 5-bit addresses) and v2 (48-bit header, 14-bit addresses) share most code. A change in shared code must be tested on both.
- **Integrity coverage.** CRC32 and HMAC cover specific bytes. Moving a field into or out of their coverage changes interoperability.
- **Golden bytes.** Assert exact encoded bytes for reference packets, not only round trips. A round trip passes when encoder and decoder are wrong in the same way.
- **Untrusted input.** Every length and field read from the wire is validated before use.

**Evidence:** golden byte tests for v1 and v2 that are green before and after (or changed on purpose and explained), and traffic exchanged between the old and new builds where they must interoperate.
