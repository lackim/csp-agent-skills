---
name: principle-portability
description: "Apply to anything touching byte order, struct layout, integer widths, alignment, or the OS abstraction layer (POSIX, FreeRTOS, Zephyr). libcsp runs on 8-bit to 64-bit targets, big and little endian."
disable-model-invocation: true
---

# Portability

libcsp builds for Linux hosts, Cortex-M microcontrollers, AVR32, and Zephyr boards. A shortcut that is fine on x86-64 can corrupt data on a big-endian or 16-bit target.

- **Byte order.** Convert wire fields with the byte order helpers the code already uses (`htobe16`, `be32toh`, and similar). Check how the file gets them, because platforms provide them differently. Never cast a byte buffer to a multi-byte integer pointer, because that is an alignment fault on many MCUs.
- **Layout.** Do not depend on padding, bitfield order, or `sizeof` of a struct for wire data. Pack and unpack explicitly.
- **Widths.** Use `<stdint.h>` types. Do not assume `int` is 32 bits or `size_t` is 64 bits. Use `PRIu32`-style macros for formatting.
- **OS layer.** Call the `csp_*` OS wrappers (queues, semaphores, time), never POSIX or FreeRTOS directly in core code. Platform code lives in `src/arch/<os>/`.
- **Features.** New code paths respect the existing build options, and the code builds with each option on and off.

**Evidence:** a build for at least two of POSIX, FreeRTOS, and Zephyr when the OS layer changes, and a cross-compile or `-m32` build when widths or layout change. Name the builds that you could not run.
