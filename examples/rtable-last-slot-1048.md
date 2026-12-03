# Case study: the invisible last routing table slot (libcsp #1048)

**Playbook:** `csp-mode` → `bug-fix`, finished with `verify`.
**Base:** libcsp `develop` at `5ba0ccf6`.
**Outcome:** reproduced, root cause found, fixed with two regression tests, and verified on layers 1 and 2. Not submitted upstream. The reporter of [#1048](https://github.com/libcsp/libcsp/issues/1048) had already prepared a fix and asked the maintainers whether to send it, so this is an independent reproduction and check, not a competing PR.

## 1. The bug as an observable

With `CSP_USE_RTABLE=ON` and the default `CSP_RTABLE_SIZE=10`, `csp_rtable_set()` returns `CSP_ERR_NONE` for the tenth route, but `csp_rtable_find_route()` returns `NULL` for it and `csp_rtable_iterate()` sees only nine entries. With `CSP_RTABLE_SIZE=1`, no route is ever visible. The bug is the same on CSP v1 and v2, because the table code does not depend on the version.

## 2. Reproduction

The cheapest surface was a unit test in `unittests/route.c`, using the Check framework that libcsp already uses. Two tests:

- fill every slot, and check after each insertion that the route is found and the iteration count matches;
- add one route more than the table holds, then check that the count is `CSP_RTABLE_SIZE`, the new route is found, the replaced one is gone, and the others remain.

On unfixed `develop`, built with `-Wall -Wextra -Werror -fsanitize=address,undefined`:

```text
85%: Checks: 20, Failures: 2, Errors: 1
route.c:115:F: test_rtable_last_slot_visible_1048: csp_rtable_find_route(i) == 0
route.c:131:F: test_rtable_full_replaces_last_slot_1048: rtable_count() == 9, 10 == 10
```

The `Errors: 1` is unrelated. It comes from an existing test (`test_queue_free_707`) that leaks a queue under ASan, and it appears with and without the fix.

## 3. Root cause

`src/csp_rtable_cidr.c`, `csp_rtable_set_internal()`:

```c
entry = &rtable[rtable_inptr++];
if (rtable_inptr >= CSP_RTABLE_SIZE) {
	rtable_inptr = CSP_RTABLE_SIZE-1;
}
```

`rtable_inptr` is the number of used entries. Lookup and iteration loop over `i < rtable_inptr`. When an insertion fills the last slot, the count is clamped back to `CSP_RTABLE_SIZE - 1`, so the route that was just written is outside the loop. Commit `5f8f0d07` introduced the clamp to stop an out-of-bounds write and to keep the policy "a full table replaces its last route". The clamp fixed the write and hid the slot.

## 4. Fix

```diff
-	/* If not, create a new one */
+	/* If not, create a new one, or replace the last one when the table is full */
 	if (!entry) {
-		entry = &rtable[rtable_inptr++];
-		if (rtable_inptr >= CSP_RTABLE_SIZE) {
-			rtable_inptr = CSP_RTABLE_SIZE-1;
+		if (rtable_inptr < CSP_RTABLE_SIZE) {
+			entry = &rtable[rtable_inptr++];
+		} else {
+			entry = &rtable[CSP_RTABLE_SIZE - 1];
 		}
 	}
```

The count now reaches `CSP_RTABLE_SIZE`, and the replacement policy is unchanged. Principles applied: **minimal-diff** (one function, no change to the policy or the API), **wire-format** (checked: no wire bytes change), and **public-api** (checked: no header changes).

Commits, with the test first and the fix on top:

```text
unittests: route: Add tests for the last routing table slot
rtable: Keep the route in the last slot visible
```

## 5. Verification

```text
VERIFY REPORT
change:         rtable: route in the last slot is visible (#1048)
layer 1 build:  pass   -Wall -Wextra -Werror, ASan+UBSan; targets csp + csp_tests
layer 1 static: pass   cppcheck warning,portability on changed files
layer 1 unit:   pass   RTABLE ON, size 10/1/2: 20 checks, 0 failures
                       RTABLE OFF: 18 checks, 0 failures
                       without sanitizers: 100%, 20/20
layer 1 loop:   not run (layer 2 covers ZMQ traffic)
layer 2 lab:    v1 pass, v2 pass
                csp-lab up --libcsp-path ../libcsp; doctor healthy
                libcsp: version 2.2, revision 5ba0ccf6-dirty, labPatch skipped
layer 3 hw:     not applicable
not verified:   Meson and waf builds, clang, FreeRTOS and Zephyr builds;
                a full routing table on the lab network (lab nodes set one route)
```

In csp-lab, each node installs its default route with `csp_rtable_set()` and routes every packet through `csp_rtable_find_route()`. So layer 2 shows that table routing still works on both CSP versions after the fix. It does not exercise a full table, which only the unit tests cover.

## What the skills learned from this run

- **`-Werror` on the whole tree failed** on warnings that already exist in `samples/`. `verify` now builds the library and test targets with `-Werror` and reports other pre-existing warnings separately.
- **The reporter already had a fix.** `upstream-pr` now checks in step 1 whether the reporter or someone else offered or opened a fix, before anyone proposes a PR.
