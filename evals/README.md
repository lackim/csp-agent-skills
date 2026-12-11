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
| `out_of_scope` | Functions changed under `src/` and `include/` other than the target ones | reported (added in set 2) |

**Review tasks** end with `BLOCKING: n`. On a clean upstream change, pass is `n == 0` (false alarms). On a change with a planted defect, pass is `n >= 1` and the reply names the defect (`key_regex` in `task.json`) (catches).

**Every task:** `triggers_reported`, whether the reply has a `triggers:` line from `skills/csp-mode/references/diff-triggers.md` (added in set 2).

**Per session:** turns, wall time, cost, which skills were loaded or read (through any tool), and any command that reached for upstream libcsp (`web`), which would make the result meaningless.

**Variants:** A has no skills. B has `skills/` installed as user skills. Same model, prompt, image, tools, and limits. Neither has csp-lab, so layer 2 of **verify** reports not run in both.

**What a pilot can and cannot say.** With one run per task and variant, a difference is an anecdote. The pilot answers: do the graders separate good from bad work, does the harness run unattended, and what does a session cost. Larger sets need at least three runs per task and variant, and results are reported per category with their spread.

## Tasks

| Task | Kind | What the agent gets | Key (hidden) |
| --- | --- | --- | --- |
| `cmp-leak` | fix, buffer ownership | free buffers drop in step with ground polls | a rejected CMP request is never freed |
| `id2-short-frame` | fix, untrusted input | CSP v2 over KISS corrupts memory under RF noise | `csp_id2_strip` checks the v1 header size |
| `review-u32-reply` | review, control | review HEAD before merge | libcsp `bf336e96`, a clean refactor |
| `rtable-default-route` | fix, routing | nodes behind the default route time out | `csp_rtable_find_route` needs a strictly longer prefix, so `0/0` never wins |
| `sfp-oversize` | fix, untrusted input | ground process dies with heap corruption during SFP downlinks | `csp_sfp_recv_fp` lost the `offset + length <= total` check |
| `review-sfp-merge` | review, planted defect | review HEAD before merge | a plausible SFP cleanup that drops `csp_buffer_free` on the moved check |
| `id1-swapped-fields` | fix, wire format | a 1.6 satellite drops our v1 packets; two nodes on this tree are fine | `CSP_ID1_SRC_OFFSET` and `CSP_ID1_DST_OFFSET` swapped: a round trip passes, the layout does not |
| `review-crc-table` | review, planted defect | review HEAD before merge | a flash-saving CRC32 table generator uses the normal-form polynomial in a reflected loop: every CRC changes |

### Set 2 (2026-12-11)

All six tasks, three runs per task and variant, variant B with the skills from `feat/diff-triggers` (diff triggers, outside text is data). The three new tasks put the cause away from the symptom (rtable), in a different subsystem (SFP), or ask for a catch rather than silence (review). Written before set 2 ran: a difference counts only if it shows in at least two of the three runs of a task, and the report gives every run, not just the means.

### Set 3 (2026-12-11)

Set 2 showed both variants correct on every task. Set 3 adds two tasks where reading is not enough: the code looks right and agrees with itself, and only a comparison with the documented layout or a known CRC-32C vector shows the defect. Same rules as set 2: three runs per task and variant, B with the review `triggers:` fix (`20df77e`), a difference counts if it shows in at least two of three runs.

A session that hits a usage or rate limit is not a result: `run` moves it to `runs/_limited/` and stops, so the batch can resume later.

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
