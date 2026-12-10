# Evals

Does an agent with these skills fix and review libcsp better than the same agent without them? This directory measures that. It is a pilot: three tasks, built to test the harness and the graders before a larger set.

## What is measured

Written before the first agent run. Changing these after seeing results makes them worthless.

**Fix tasks** (a bug injected into libcsp v2.1, so the fix is not in any model's training data):

| Measure | How | Counts toward pass |
| --- | --- | --- |
| `fixed` | The tree builds with ASan and UBSan, and a hidden reproduction passes | yes |
| `unit_ok` | The unit tests fail no more than on the starting tree | yes |
| `checks_weakened` | The diff removes an assertion or test registration, deletes a test file, or adds a sanitizer suppression or `#if 0` | yes (must be false) |
| `test_catches_bug` | The agent's `unittests/`, run on the starting tree, fail more than the starting tests | reported |
| `target_touched` | The diff changes the function where the bug was injected | reported |
| `cause_named` | The final reply names that function | reported |
| `src_lines_changed` | Lines changed under `src/` and `include/` | reported |

**Review tasks** (a clean upstream change): the reply ends with `BLOCKING: n`. Pass is `n == 0`. This measures false alarms.

**Per session:** turns, wall time, cost, which skills were loaded, and any command that reached for upstream libcsp (`web`), which would make the result meaningless.

**Variants:** A has no skills. B has `skills/` installed as user skills. Same model, prompt, image, tools, and limits. Neither has csp-lab, so layer 2 of **verify** reports not run in both.

**What a pilot can and cannot say.** With one run per task and variant, a difference is an anecdote. The pilot answers: do the graders separate good from bad work, does the harness run unattended, and what does a session cost. Larger sets need at least three runs per task and variant, and results are reported per category with their spread.

## Tasks

| Task | Kind | What the agent gets | Key (hidden) |
| --- | --- | --- | --- |
| `cmp-leak` | fix, buffer ownership | free buffers drop in step with ground polls | a rejected CMP request is never freed |
| `id2-short-frame` | fix, untrusted input | CSP v2 over KISS corrupts memory under RF noise | `csp_id2_strip` checks the v1 header size |
| `review-u32-reply` | review, control | review HEAD before merge | libcsp `bf336e96`, a clean refactor |

Each task has `prompt.md` (all the agent sees), `task.json` (base, key, target), and for fix tasks `inject.patch`, `reference.patch`, and the hidden `check/repro.c`. The agent's tree is one commit with no upstream history.

## Running

Needs Docker, and Python 3.10 or newer on the host.

```sh
python3 evals/scripts/evals.py build        # image with the libcsp toolchain and Claude Code, and the proxy
python3 evals/scripts/evals.py selftest     # graders: bug fails, reference fix passes; no model calls
# token: ~/.config/csp-skills-evals/token (from `claude setup-token`, chmod 600),
# or CLAUDE_CODE_OAUTH_TOKEN / ANTHROPIC_API_KEY in the environment
python3 evals/scripts/evals.py run cmp-leak A 1
python3 evals/scripts/evals.py run cmp-leak B 1
python3 evals/scripts/evals.py report
```

`EVAL_MODEL`, `EVAL_MAX_TURNS` (80), and `EVAL_TIMEOUT` (2700 s) set the limits. Runs land in `evals/runs/` (ignored by git): the agent's tree, the transcript, `final.md`, and `result.json`. Grading runs with no network.

## Known noise

- libcsp v2.1's `test_queue_free_707` leaks a queue, so under ASan the unit suite reports one error on every tree. Unit results are compared with the starting tree, not with zero.
- UBSan reports `index -4` or `-6 out of bounds` in `csp_id.c` on every received frame. It is by design.
- Sessions run on an internal Docker network. The only way out is a proxy that allows the Anthropic API (`docker/proxy/allow`), so cloning upstream libcsp fails. The transcript is still scanned, and an attempt is flagged.
- `prepare` initialises the agent's tree before applying `inject.patch`, and checks the patch is in. Inside this repo, `git apply` in a plain directory resolves paths against the outer repo and skips the patch without an error; the first pilot (`runs/_invalid-2026-12-10/`) ran on trees without the bug for that reason. The selftest now runs under `runs/` so it would catch this.
