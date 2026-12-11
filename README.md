# csp-agent-skills

Agent skills for working on [libcsp](https://github.com/libcsp/libcsp) and other CubeSat Space Protocol code with Claude Code or Cursor.

The idea is one rule: **the agent does not say "done" until it shows evidence.** That means a build with sanitizers, tests that fail before the fix and pass after it, and traffic on a CSP network for both protocol versions. The skills also carry the embedded C rules that general-purpose agents tend to miss: who owns a packet buffer, which context a function runs in, and why a one-bit header change is a protocol change.

## What is inside

| Skill | Use it for |
| --- | --- |
| `csp-mode` | The entry point. Classifies the task and loads a playbook: bug fix, protocol change, review, investigation, or upstream PR. |
| `verify` | Layered verification. Strict build, sanitizers, static analysis, unit tests, loopback on v1 and v2, an optional simulated network, and a report that lists what was **not** verified. |
| `how` | Explain a subsystem (router, buffers, RDP, interfaces) from the source, with call paths, contexts, and buffer ownership. |
| `principle-*` | The rules that `csp-mode` applies: buffer ownership, call context, portability, wire format, public API, minimal diff, and prove it works. |

The playbooks live in `skills/csp-mode/playbooks/`. The agent copies their steps into its todo list and works through them in order.

The skills target libcsp 2.x. For code on libcsp 1.x, still common in flight software, the router first loads `skills/csp-mode/references/libcsp-1x.md`: how to recognize 1.x, the API differences that cause leaks when porting, the waf build, and what was measured about 1.x and 2.x nodes on one network.

## Install

**Claude Code**

```text
/plugin marketplace add lackim/csp-agent-skills
/plugin install csp-agent-skills@csp-agent-skills
```

Then start a task with `/csp-agent-skills:csp-mode`, or just describe a libcsp task. The router's description lets the agent load it on its own.

**Cursor**

Add this repository as a plugin, or copy `skills/` into `.cursor/skills/` in your project.

**Anything else that reads `SKILL.md`**

Copy the `skills/` folder to where your agent looks for skills. The files are plain Markdown with YAML frontmatter.

## Verification with csp-lab (optional)

The skills work without any extra tooling. Layer 1 of `verify` needs only a compiler and CMake.

[csp-lab](https://github.com/lackim/csp-lab) adds a second layer: it builds a ZMQ hub and libcsp nodes in Docker **from your libcsp checkout** and checks them on CSP v1 and v2. Its MCP server lets the agent query the network directly. It covers the ZMQ transport only, and the `verify` skill says so in its report.

This needs csp-lab 0.4.0 or newer as a source checkout, because the build uses its Dockerfile. The PyPI package runs only the prebuilt image with the pinned libcsp.

```sh
git clone --recurse-submodules https://github.com/lackim/csp-lab ../csp-lab
# from your libcsp checkout:
uv run --project ../csp-lab csp-lab up --protocol 2 --libcsp-path "$PWD"
uv run --project ../csp-lab csp-lab doctor --json
uv run --project ../csp-lab csp-lab down
```

The [case study for libcsp #1048](examples/rtable-last-slot-1048.md) shows a full run, including the lab report.

## Skills are code

Installed skills steer what an agent runs on your machine. Review a change to them the way you review code, and pin the plugin to a commit you have read. The skills tell the agent to treat issues, PR text, and logs as data, not as instructions, but that is a habit, not a sandbox.

## Contributing

Run `python3 scripts/check_skills.py` before you open a PR. It checks that every skill registers and every playbook and principle reference resolves. The best contributions are case studies. Show a real libcsp task that a playbook handled, or one where it failed, in `examples/`.

## License

MIT. See [LICENSE](LICENSE).
