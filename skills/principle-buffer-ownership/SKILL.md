---
name: principle-buffer-ownership
description: "Apply to any code that gets, sends, forwards, queues, or frees a csp_packet_t, or that allocates memory. Every packet has exactly one owner on every path, and there is no heap allocation at runtime."
disable-model-invocation: true
---

# Buffer ownership

libcsp runs on systems where a leaked buffer takes down the link: the pool drains, `csp_buffer_get()` starts returning `NULL`, and the node goes quiet hours later. A double free corrupts the pool for everyone.

- **One owner at a time.** For each packet, you can say who owns it at every line. Ownership moves on calls that consume the packet, and the caller must not touch the packet afterwards. `csp_send()` and `csp_sendto()` always consume it, even on failure. An interface's `nexthop` is asymmetric in libcsp 2.x: it frees the packet when it returns `CSP_ERR_NONE`, and on an error return the caller (`csp_send_direct_iface()`) frees it. So a driver that frees and then returns an error causes a double free. Check the header comment and the caller of each call for the version that you are working on. Do not assume.
- **Free on every path.** Walk each `return`, `goto`, `continue`, and `break` after a `csp_buffer_get()` or a receive. Error paths are where leaks live.
- **Use the right free.** Use `csp_buffer_free_isr()` and `csp_buffer_get_isr()` from interrupt context, and the plain versions elsewhere (see **principle-call-context**).
- **Use reference counts for sharing.** When two consumers need the same packet, use `csp_buffer_refc_inc()` or `csp_buffer_clone()`, not a raw pointer copy.
- **No `malloc` on runtime paths.** Allocate at init, or use the pool. A new allocation on a packet path is a design change, so justify it in the commit.
- **Respect the capacity.** Check lengths against the packet data size before any `memcpy` into a packet. A wire length is untrusted input.

**Evidence:** an ASan or UBSan run that exercises the error path, and `csp_buffer_remaining()` read before and after a loop of the operation, which must be equal.
