# Calibration: does layer 2 catch a buffer leak?

**Skill:** `verify`, layer 2, with csp-lab 0.5.0 (`soak`).
**Base:** libcsp v2.1 (the tree csp-lab pins), with a leak injected on purpose.
**Outcome:** the soak failed on the leaking size and passed on the others. Ping and `doctor` stayed green on the same build. This is a check of the check, not an upstream bug.

## Why

A verification layer that never fails proves nothing. Before `verify` relies on `soak` to clear a change to buffers, the router, or a driver, it should be shown to fail on a known leak.

## The injected bug

In `src/interfaces/csp_if_zmqhub.c`, the transmit function returns without freeing every 50th packet of 80 bytes:

```c
/* Injected bug: leak every 50th 80-byte packet. */
static unsigned int sent_80;
if (packet->length == 80 && ++sent_80 % 50 == 0) {
	return CSP_ERR_NONE;
}
csp_buffer_free(packet);
```

The packet is sent before the leak, so the echo still arrives. Only the node's buffer pool shrinks. With the default `CSP_BUFFER_COUNT` of 15, the node keeps working until the pool runs out.

## Run

```sh
csp-lab up --protocol 2 --libcsp-path ../libcsp-leak
csp-lab soak 2 --count 500 --size 64 --json
csp-lab soak 2 --count 500 --size 80 --json
```

| Soak | sent | received | lost | buffersLost | healthy |
| --- | --- | --- | --- | --- | --- |
| 500 × 64 B | 500 | 500 | 0 | 0 | true |
| 500 × 80 B | 500 | 500 | 0 | 10 | false |

`buffersLost` is 10, one for every 50 echoes, as the injected bug predicts. `soak` exits nonzero, so a script or an agent cannot miss it.

## What the skills take from this

- **A soak only finds a leak on the path it drives.** The leak depended on the packet size, and the 64-byte soak was healthy. `verify` now asks for sizes that the change cares about, not only the default.
- **Ping is not evidence for buffer handling.** The node answered ping and `doctor` throughout. `verify` treats a buffer, router, or driver change as unverified on layer 2 without a healthy soak.
