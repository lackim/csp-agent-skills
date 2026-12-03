---
name: how
description: Explain how a part of libcsp or CSP-based code actually works, from the source rather than from memory. Covers the router, connections, buffer pool, RDP, SFP, routing table, interfaces, and the OS layer. Use for "how does X work", "where does this packet go", "who frees this buffer", or walkthroughs before changing code.
---

# How

Answer from the code in this checkout. libcsp changed a lot between 1.x and 2.x, so knowledge from memory is a hypothesis to check, not an answer.

1. **Scope it.** Restate the question as a path or an owner: "the path of an incoming v2 packet from the ZMQ interface to `csp_read()`", or "who owns the packet after `csp_send()` returns". If the scope is ambiguous, state your interpretation and go on.
2. **Trace the code.** Start at the public entry point (`include/csp/`) or the interface RX callback, and follow the calls. For each hop, record:
   - the function and its `file:line`;
   - the execution context (ISR, driver RX thread, router task, or caller's task);
   - who owns each `csp_packet_t` at that point, and where it is freed on success and on error;
   - any queue, lock, or blocking call;
   - any build option that changes the path (`#if CSP_USE_RDP`, `CSP_USE_HMAC`, `CSP_USE_RTABLE`, ...).
3. **Check what differs between CSP versions** where the path depends on it (`csp_conf.version`, `csp_id_*`).
4. **Write the explanation:**
   - **Overview**: two or three sentences.
   - **Call path**: the numbered hops from step 2.
   - **Ownership and context**: a table of hop, context, and buffer owner.
   - **Gotchas**: surprises that a person changing this code must know.
   - **Where things live**: the files with a one-line role each.

Every claim cites `file:line`. Mark anything that you inferred and did not read as **inferred**.
