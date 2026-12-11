---
name: verify
description: Layered verification for libcsp and CSP code. Builds with warnings as errors and sanitizers, runs static analysis and unit tests, then runs the code on a simulated CSP v1/v2 network when csp-lab is available, and writes a report that states which layers ran and which did not. Use before declaring any libcsp change done, or for /verify.
---

# Verify

Produce evidence, not assurances. Each layer either ran, with its command and result, or is listed as **not run** with the reason. Never mark a layer passed because a similar one passed.

Run the commands from the repository root. Adapt the paths when the code is not libcsp itself, such as firmware that vendors libcsp.

## When a check fails

- **Three rounds, then stop.** Fix the change and rerun the failing check at most three times. If it still fails, stop and report the failing output and what each round tried. Do not keep guessing.
- **The checks are not yours to change.** Do not weaken an assertion, raise a soak threshold, shrink `--count`, add a suppression, or skip or delete a test to make it pass. When a check itself is wrong, report that as a finding with the reason, and change it only with the human's agreement.
- **Flaky is a finding, not a retry.** Do not add sleeps or rerun until a check passes. Find why it varies (timing, an uninitialized value, a shared port, a buffer left from an earlier run), or report it as flaky with the runs that differed.

## Layer 1: always

1. **Strict build with sanitizers.**
   ```sh
   cmake -B build-verify -G Ninja -DCMAKE_BUILD_TYPE=Debug \
     -DCMAKE_C_FLAGS="-Wall -Wextra -Werror -fsanitize=address,undefined -fno-omit-frame-pointer" \
     -DCMAKE_EXE_LINKER_FLAGS="-fsanitize=address,undefined" \
     -DCSP_USE_RTABLE=ON
   cmake --build build-verify --target csp csp_tests
   ```
   Build the library and the tests with `-Werror`. Examples and samples may carry warnings that already exist upstream (libcsp `develop` has several in `samples/`). Build them without `-Werror`, or build the base commit the same way, and report only the new warnings. List the pre-existing ones as pre-existing. Do not hide them. Repeat the build with the option sizes that the change touches (for example `-DCSP_RTABLE_SIZE=1`) and with the option off.
   In libcsp 2.x, UBSan reports `index -4` or `index -6 out of bounds` in `csp_id.c` on every received frame. It comes from `packet->data - CSP_ID1_HEADER_SIZE` (or `CSP_ID2_`), which points into the packet's `header` area on purpose. It is pre-existing and not a finding, but any other UBSan report is.
2. **Static analysis** on the changed files:
   ```sh
   cppcheck --enable=warning,portability --inline-suppr --error-exitcode=1 -I include <changed .c files>
   ```
   Use clang-tidy too when `compile_commands.json` exists (`-DCMAKE_EXPORT_COMPILE_COMMANDS=ON`). Report a tool that is not installed as **not run**.
3. **Unit tests.** `build-verify/unittests/csp_tests` when the Check library is installed. Report how many tests ran. A test that fails or leaks on the base commit too is pre-existing: name it, and show that it fails the same way without the change.
4. **Loopback on both CSP versions** for changes that touch the stack (router, connections, RDP, interfaces). Build the examples in a separate tree, with sanitizers but without `-Werror`:
   ```sh
   cmake -B build-examples -G Ninja -DCMAKE_BUILD_TYPE=Debug -DCSP_BUILD_SAMPLES=ON -DCSP_USE_RTABLE=ON \
     -DCMAKE_C_FLAGS="-fsanitize=address,undefined" -DCMAKE_EXE_LINKER_FLAGS="-fsanitize=address,undefined"
   cmake --build build-examples
   for v in 1 2; do
     ./build-examples/examples/csp_server -z localhost -a 1 -T 10 -v $v &
     ./build-examples/examples/csp_client -z localhost -a 2 -C 1 -T 10 -v $v
     wait $!
   done
   ```
   This needs a ZMQ proxy (`build-examples/examples/zmqproxy -v $v`). Without one, use UDP (`-u 127.0.0.1`). Check the flags against `--help`, because example options change between releases.
5. **Other build systems.** When the diff touches `meson.build`, `wscript`, or `CMakeLists.txt`, build with each build system that changed.
6. **Compare with the base commit** when the change claims no behavior change (a refactor, a cleanup, an optimization). Build the base in its own worktree with the same flags (`git worktree add ../base <base-sha>`), run the same inputs through both builds, and compare the outputs byte for byte: encoded packets, test output, the soak counters. Report every difference.
7. **Fuzz changed decoders**: code that parses bytes from the wire or a driver (`csp_id_setup_rx` and `csp_id_strip`, KISS, CAN fragments, SFP, the ZMQ frame). libcsp has no fuzz harnesses, so write a small libFuzzer harness that feeds the input to that entry point, and keep it out of the change unless the human wants it:
   ```sh
   cmake -B build-fuzz -G Ninja -DCMAKE_BUILD_TYPE=Debug -DCMAKE_C_COMPILER=clang -DBUILD_SHARED_LIBS=OFF \
     -DCSP_USE_RTABLE=ON -DCMAKE_C_FLAGS="-fsanitize=fuzzer-no-link,address,undefined"
   cmake --build build-fuzz --target csp
   clang -g -O1 -fsanitize=fuzzer,address,undefined -I include -I build-fuzz/include \
     fuzz_<decoder>.c build-fuzz/libcsp.a -lpthread -o build-fuzz/fuzz_<decoder>
   ./build-fuzz/fuzz_<decoder> -max_total_time=300 corpus/
   ```
   The harness copies the input into a packet exactly as a driver does: after `csp_id_setup_rx()`, `frame_begin` points into the header area before `data`, so copy at most `packet->data + sizeof(packet->data) - packet->frame_begin` bytes. A crash in the harness itself is not a finding: check the stack before you report one. Seed `corpus/` with the golden packets. A crash input is a failure: keep it and add it as a unit test. When clang with libFuzzer is not installed, report this step as **not run**.

## Layer 2: csp-lab, when available

[csp-lab](https://github.com/lackim/csp-lab) 0.4.0 or newer runs libcsp nodes and a ZMQ hub in Docker. Building the lab from your libcsp tree needs a **csp-lab source checkout** (`git clone --recurse-submodules https://github.com/lackim/csp-lab`), because the build uses its Dockerfile. The PyPI package alone (`uvx csp-lab`) runs only the prebuilt image with the pinned libcsp, so it cannot run this layer. Ask the human for the checkout path, or report this layer as **not run**. The MCP tools (`csp_topology`, `csp_ping`, `csp_diagnose`, and from 0.5.0 `csp_stats`, `csp_send`, and `csp_soak`) work with either.

1. **Build the lab from this checkout.** Set `LAB` to the csp-lab checkout and run from the libcsp root. `uv run --project "$LAB" csp-lab up --help` must list `--libcsp-path`. If it does not, the checkout is older than 0.4.0: ask the human before you update it, or report this layer as **not run**.
   ```sh
   lab() { uv run --project "$LAB" csp-lab "$@"; }
   for v in 1 2; do
     lab up --protocol $v --libcsp-path "$PWD" --json
     lab doctor --json
     lab soak 2 --count 1000 --size 64 --json
     lab soak 2 --count 1000 --size 256 --json
     lab down
   done
   ```
   A failed build reports the compiler output. Fix it as a layer 1 failure. `soak` needs csp-lab 0.5.0 or newer (`lab soak --help`); on an older checkout, report the soak as **not run**.
2. **Read the soak.** `soak` echoes packets one at a time through the node's port 10 and compares the node's free buffers and interface counters before and after. `healthy` must be `true`: every echo returned intact (`lost` and `mismatched` are 0), `buffersLost` is 0, and no error counter in `errors` rose. Ping and `doctor` cannot see a leak, so a change to buffers, the router, connections, or the ZMQ driver is not verified on layer 2 without a healthy soak. Add sizes that the change cares about, such as the exact buffer size or one byte below it. When the soak is unhealthy, report the numbers and treat it as a failure of the change until the same soak on the base commit shows the same result.
3. **Check provenance.** In `up` and `doctor`, `libcsp.source` must be `local`, `libcsp.path` must be this checkout, and `libcsp.revision` must be `HEAD`, with `-dirty` when you have uncommitted changes. When `libcsp.labPatch` is `skipped`, the lab's ZMQ frame guard did not apply to this tree. Say so in the report.
4. **Mixed 1.x and 2.x network, when the change touches the CSP v1 wire format, the ZMQ driver, or services a 1.x peer calls.** csp-lab 0.6.0 or newer (`lab up --help` lists `--legacy-node`) can run demo node 3 on libcsp 1.x beside your 2.x tree, on CSP v1:
   ```sh
   lab up --protocol 1 --libcsp-path "$PWD" --legacy-node 3 --json
   lab doctor --json
   lab soak 3 --count 1000 --size 64 --json
   lab down
   ```
   `legacyNodes` must be `[3]` in `up` and `doctor`. The 1.x node is built from the `libcsp-1` branch at the commit csp-lab pins, never from your tree. So when the checkout itself is libcsp 1.x, the lab cannot build it: report the lab lines as **not run (libcsp 1.x checkout)**. Running the pinned 1.x node against stock 2.x shows only how upstream 1.x behaves, not your change.
5. **What the lab can prove today:** the hub, demo nodes, and probe all run the checkout, nodes answer CSP ping over ZMQ on v1 and v2, the node's buffers and interface counters survive a soak of sequential echoes, and applications built as custom node images (through the Python `Lab` API) exchange request and reply traffic. With `--legacy-node`, a 2.x checkout also exchanges ping, echo, `CSP_BUF_FREE`, and CMP `IF_STATS` with a pinned libcsp 1.x node on CSP v1. It does not cover CAN, KISS, I2C, or UDP drivers, a libcsp 1.x checkout of your own, routing through a `via` node, big-endian hosts, concurrent or RDP traffic (the soak is sequential and connectionless), or fault injection. Do not claim those.

## Layer 3: hardware, when the change touches a driver or board code

Write a checklist that the human runs on the target: the exact build flags, the commands, the expected output, and the failure signs (buffer exhaustion, `rx_error` or `tx_error` counters, watchdog resets). Mark every item **not verified by the agent**.

## Report

End with this block, filled in. Paste the key output lines verbatim (a test summary, sanitizer errors, the `doctor` JSON).

```text
VERIFY REPORT
change:        <one line>
layer 1 build: pass | fail | not run (<reason>)   flags: <...>
layer 1 static: pass | fail | not run (<reason>)
layer 1 unit:  pass (<n> tests) | fail | not run (<reason>)
layer 1 loop:  v1 pass|fail, v2 pass|fail | not run (<reason>)
layer 1 base:  identical | differs (<where>) | not applicable
layer 1 fuzz:  <decoder>: <seconds>, <runs>, no crash | crash (<input file>) | not run (<reason>) | not applicable
layer 2 lab:   v1 pass|fail, v2 pass|fail | not run (<reason>)   revision: <sha>
layer 2 soak:  v1: <n> echoes, <lost> lost, <n> buffers lost; v2: ... | not run (<reason>)
layer 2 mixed: 1.x node 3: <n> echoes, <lost> lost, <n> buffers lost | not run (<reason>) | not applicable
layer 3 hw:    checklist written | not applicable
triggers:      none matched | <row> → <result>; ...
checks changed: none | <test, assertion, threshold, or suppression changed, and why>
not verified:  <every claim the layers above do not cover>
```
