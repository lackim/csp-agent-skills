---
name: principle-call-context
description: "Apply to any function that may run in an ISR, driver RX thread, router task, or user task, or that takes a lock or blocks. Know each function's context, blocking behavior, and thread safety before you change it."
disable-model-invocation: true
---

# Call context

The same libcsp function can run on bare FreeRTOS from an interrupt and on Linux from a pthread. Code that is correct in one context deadlocks or corrupts memory in another.

Before you change or call a function, write down:

- **Context.** Is it called from an ISR, a driver RX thread, the router task (`csp_route_work()`), or an application task? Find the callers, and do not guess.
- **Blocking.** Does it wait on a queue, semaphore, or mutex, or sleep? A blocking call is forbidden in an ISR and suspect in the router task, because a blocked router stalls every connection.
- **Thread safety.** Which shared state does it touch (connection table, routing table, interface list, buffer pool), and what protects that state?

Rules:

- From an ISR, use only `_isr` variants (`csp_buffer_get_isr()`, `csp_buffer_free_isr()`, `csp_qfifo_write()` with `pxTaskWoken`), and do not print.
- Do not add a lock without stating the lock order with respect to the locks that already exist.
- Do not add blocking work to the router path. Hand it to a task or queue.

**Evidence:** the caller list with contexts, and for concurrency changes a ThreadSanitizer run (`-fsanitize=thread`) of a POSIX build under load.
