# libcsp 1.x

Read this when the checkout is libcsp 1.x. Much flight software still runs it, and code written from 2.x knowledge will not build or will misbehave there. Check every item against the checkout: it was written from v1.6 and the `libcsp-1` branch.

## Recognize it

- No `CMakeLists.txt` or `meson.build` at the root, only `wscript` and `waf`.
- `include/csp/csp.h` declares `int csp_init(const csp_conf_t * conf)` and `csp_route_start_task()`.
- Logging is `csp_log_info()`, `csp_log_warn()`, and so on, not `csp_print()`.
- Addresses are `uint8_t` with 5 bits used (0–31). Only the CSP v1 header exists.

## API differences that change code

| Topic | 1.x | 2.x |
| --- | --- | --- |
| Init | `csp_conf_get_defaults(&conf); conf.address = a; csp_init(&conf);` then `csp_route_start_task(stack, prio)` | `csp_conf.version = …; csp_init();` then call `csp_route_work()` from your own task |
| Socket | `csp_socket_t *s = csp_socket(opts);` | caller owns `csp_socket_t s = {0};` and passes `&s` |
| Send | `int csp_send(conn, packet, timeout)`: returns 1 on success. On 0 the caller still owns and must free the packet | `void csp_send(conn, packet)`: always consumes the packet |
| Service handler | `csp_service_handler(conn, packet)` | `csp_service_handler(packet)` |
| Routing | `csp_rtable_set(dest, mask, ifc, via)` with `uint8_t`; `CSP_DEFAULT_ROUTE` | `uint16_t` addresses and netmask; default interface via `is_default` |
| Node address | set once in `csp_conf_t` | per interface (`iface->addr`) |
| Crypto | HMAC-SHA1, XTEA (`--enable-xtea`) | HMAC-SHA1; XTEA removed |

The `csp_send` row is the one that leaks or double-frees: apply **principle-buffer-ownership** to every call site you port in either direction.

When you port code between 1.x and 2.x, port what the source does, read from the source, not what you expect it to do. Where you are unsure how the original behaves (an error return, a timeout, who frees a packet), read the code or test it, and list it as unverified until you have. Keep the original's tests and port them with the same assertions. A port that needs a weaker assertion to pass has changed behavior.

## Build

```sh
./waf configure --with-os=posix --enable-if-zmqhub --enable-crc32 --enable-hmac --enable-rdp --enable-examples --with-driver-usart=linux
./waf build
```

- Features are off unless enabled. Without `--enable-hmac`, an HMAC packet fails even between two 1.x nodes.
- The v1.6 tag fails on recent GCC (`-Waddress` in `csp_debug.h`). The `libcsp-1` branch carries the fix. Prefer the branch head to `-Wno-error`.
- `--enable-examples` links the USART driver, so it needs `--with-driver-usart=linux`.
- There is no `unittests/` directory. Layer 1 of **verify** is the strict build, static analysis, and the `examples/csp_server_client` loopback.
- Layer 2 of **verify** cannot build a 1.x checkout. csp-lab 0.6.0 and newer run a 1.x node in a mixed lab (`up --protocol 1 --legacy-node 3`), but only from the `libcsp-1` branch at the commit csp-lab pins. That shows how upstream 1.x talks to 2.x, which helps when a 1.x change must stay compatible with 2.x peers, but it does not run your change. Report layer 2 as **not run (libcsp 1.x checkout)**.

## Talking to 2.x

A 1.x node and a 2.x node built with `csp_conf.version = 1` interoperate on the CSP v1 wire format. Over ZMQ on a little-endian host this was measured in both directions with csp-lab: ping, CRC32, HMAC, echo, RDP, SFP, `CSP_BUF_FREE`, and CMP `IF_STATS`. Two conditions:

- 2.x must keep `CSP_FIXUP_V1_ZMQ_LITTLE_ENDIAN` on (the default). 1.x copies the CSP ID to ZMQ in host byte order. With the option off, the two cannot talk.
- Routing through a `via` node over ZMQ differs, and was measured with two hubs and a router node between them:
  - The first byte of a ZMQ frame is the hub's subscription filter. 1.x writes the route's `via` address there and subscribes only to frames that start with its own address. 2.x always writes the packet's destination (its ZMQ driver ignores `via`, also on `develop`) and subscribes to every frame.
  - A 2.x router forwards for any mix of 1.x and 2.x nodes. It also forwards traffic that no route sent to it, because it sees every frame on the hub.
  - A 1.x router works only when every node on the path is 1.x. A 2.x sender, or a 2.x node replying, writes the final destination into the first byte, so the 1.x router never receives the frame.
  - This is by design in 2.x, not an oversight to fix. [PR #738](https://github.com/libcsp/libcsp/pull/738) restored the first byte for 1.x compatibility with the destination only. In [#937](https://github.com/libcsp/libcsp/issues/937) a maintainer calls `via` deprecated: 2.x routes by segment and netmask, and only the router between segments listens to everything. Plan mixed networks with a 2.x router, or with 1.x on every hop, and do not propose re-enabling `via` upstream.
- Addresses: 1.x has one address per node, shared by all interfaces. 2.x has one address per interface, and its split-horizon rule drops a packet that would leave through an interface in the same subnet as the one it came in on. A 2.x router needs a different address, in a different subnet, on each interface.

## Upstream

Development happens on `develop` (2.x). The `libcsp-1` branch still takes small fixes. The maintainers' policy ([#652](https://github.com/libcsp/libcsp/issues/652)): fix the same issue on `develop` first, then backport to `libcsp-1` where possible. A 1.x-only fix targets `libcsp-1`, and the PR says why `develop` is not affected. When the user runs a fork of 1.x, the fix belongs in that fork first.
