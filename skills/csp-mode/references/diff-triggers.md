# Diff triggers

Each row is a pattern that real libcsp bugs left in a diff, the check it calls for, and where it came from. Run the list on every diff that you write or review. Principles say how to think; this list says where to look.

## How to run it

1. Get the changed lines: `git diff -U0 <base> -- src include` (add the driver or application directories you touched).
2. For each row, search the added lines and the functions they sit in. The `grep` column is a start, not the whole test: read the function too.
3. For each row that matches, do the check, and keep the command and its output.
4. In the reply, write one line that starts with `triggers:`, listing each matched row and what its check showed: `triggers: <row> → <result>; <row> → <result>`. Write `triggers: none matched` when none did. Fixes and reviews use the same line.

A matched row is not a finding. It becomes one only when the check fails.

## Received bytes

| Trigger | grep | Check | Source |
| --- | --- | --- | --- |
| A header or field is read from received bytes | `frame_begin\|data32\[\|->length -\|sizeof\(\*?header\)` | The length is checked before the first read, against the size actually read. Feed every length from 0 to header size + 1 and run under ASan. | #963, #966 (PR #970); #1058 |
| `csp_id_strip()` is called, or a minimum frame length is checked | `csp_id_strip\|frame_length <\|HEADER_SIZE` | The return value is checked, and a rejected frame is freed and counted (`iface->frame`). Minimums use `csp_id_get_header_size()`, not a constant or `sizeof(uint32_t)`: the v2 header is 6 bytes, v1 is 4. Run both versions. | `csp_if_kiss.c` and `csp_if_udp.c` do it right; eval task `id2-short-frame` |
| A decoder checks room left in a buffer | `>= .*(size\|len\|MTU)\|> .*(size\|len\|MTU)` | Input that exactly fills the buffer is accepted, and one byte more is rejected. Test both. | #854 |
| A field shares storage with another field (`union`, reused member) | `union\|timestamp_rx\|cfpid\|last_used` | Writing one field does not clear another that a later stage still reads. Follow the field from the driver to the consumer. | #695, #708 (PR #710) |

## Packet ownership

| Trigger | grep | Check | Source |
| --- | --- | --- | --- |
| A branch frees a packet | `csp_buffer_free` | The branch returns, or sets the pointer to NULL, before any code that sends, queues, or reads the packet. Look at `break` and fall-through in `switch`. | e4000a21 (CSP_PS use after free) |
| A handler has an error or reject branch | `return .*ERR\|!= CSP_ERR_NONE\|default:` | Every path ends in exactly one of: free, send, queue, or hand-off. Count free buffers before and after many rejected requests. | eval task `cmp-leak` |
| A buffer is taken from the pool | `csp_buffer_get` | Stale data from the previous user cannot leak out: length and header fields are set before use. | #734 |

## Routing and configuration

| Trigger | grep | Check | Source |
| --- | --- | --- | --- |
| Code decides whether a packet is for this node | `id.dst ==\|csp_iflist_is_within_subnet\|is_broadcast\|== 0\b` | A packet from another interface with a reserved address (0 is loopback, the subnet broadcast) is dropped or handled as documented, and cannot loop. | #1055 (PR #1056) |
| The routing table is written or searched | `csp_rtable_set\|rtable_.*\[` | Insert up to the last slot, then look the route up and iterate. A write that reports success must be visible. | #1048 |
| Packets are forwarded between interfaces | `csp_send_direct\|via\|split` | Forwarding between two interfaces of the same type works when the route says so, and does not bounce back on the interface it came from. | #1053 |

## OS layer and drivers

| Trigger | grep | Check | Source |
| --- | --- | --- | --- |
| Queue or ring buffer arithmetic | `size\b.*/\|% .*size\|free.*=` | Units match: elements, not bytes. Fill to capacity and drain. | #707 |
| A driver TX path writes to a device | `write\(\|putc\|tx_func` | One write per frame, not per byte, unless the device needs it. Measure the gaps at a high baud rate if the change is about speed. | #1043 |

## Keeping the list honest

Add a row when a bug that a review missed had a visible trigger. Each row names a public source: an issue, a PR, a commit, or an eval task. Remove a row when its check has not caught anything for a long time and its grep matches mostly noise.
