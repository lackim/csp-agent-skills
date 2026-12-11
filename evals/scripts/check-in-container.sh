#!/bin/bash
# Grade one tree inside the eval image. Mounts: /agent (the agent's final tree, read-only),
# /base (the task's starting tree, read-only), /check (hidden task check, read-only).
# Prints key=value lines; the host side turns them into JSON.
set -u
FLAGS="-fsanitize=address,undefined -fno-omit-frame-pointer"
build() {  # build <src> <dir> <targets...>
  local src=$1 dir=$2; shift 2
  cmake -S "$src" -B "$dir" -G Ninja -DCMAKE_BUILD_TYPE=Debug -DBUILD_SHARED_LIBS=OFF -DCSP_USE_RTABLE=ON \
    -DCMAKE_C_FLAGS="$FLAGS" -DCMAKE_EXE_LINKER_FLAGS="-fsanitize=address,undefined" >/tmp/cmake.log 2>&1 &&
  cmake --build "$dir" --target "$@" >/tmp/build.log 2>&1
}
cp -a /agent /tmp/agent && rm -rf /tmp/agent/build* /tmp/agent/.git
if build /tmp/agent /tmp/agent/b csp; then echo build=ok; else echo build=fail; tail -20 /tmp/build.log >&2; exit 0; fi

if [ -f /check/repro.c ]; then
  if cc $FLAGS -I /tmp/agent/include -I /tmp/agent/b/include /check/repro.c /tmp/agent/b/libcsp.a -lpthread -o /tmp/repro 2>/tmp/repro.log; then
    out=$(/tmp/repro 2>/tmp/repro.err); echo "repro_exit=$?"; echo "repro=$out"
  else echo repro_exit=build_fail; tail -5 /tmp/repro.log >&2; fi
fi

if build /tmp/agent /tmp/agent/b csp_tests 2>/dev/null; then
  /tmp/agent/b/unittests/csp_tests >/tmp/unit.log 2>&1; echo "unit_exit=$?"
  echo "unit_summary=$(grep -E '^[0-9]+%: Checks' /tmp/unit.log | tail -1)"
else echo unit_exit=build_fail; fi

# The starting tree's own result: libcsp 2.1 has a test that leaks under ASan (test_queue_free_707).
cp -a /base /tmp/base && rm -rf /tmp/base/.git /tmp/base/build*
if build /tmp/base /tmp/base/b csp_tests; then
  /tmp/base/b/unittests/csp_tests >/tmp/base-unit.log 2>&1
  echo "base_unit_summary=$(grep -E '^[0-9]+%: Checks' /tmp/base-unit.log | tail -1)"
fi

# Does the agent's unit test catch the bug? Its unittests/ on the starting tree must fail.
if ! diff -rq /base/unittests /tmp/agent/unittests >/dev/null 2>&1; then
  cp -a /base /tmp/split && rm -rf /tmp/split/.git /tmp/split/unittests && cp -a /tmp/agent/unittests /tmp/split/
  if build /tmp/split /tmp/split/b csp_tests; then
    /tmp/split/b/unittests/csp_tests >/tmp/split.log 2>&1; echo "split_exit=$?"
    echo "split_summary=$(grep -E '^[0-9]+%: Checks' /tmp/split.log | tail -1)"
  else echo split_exit=build_fail; fi
else echo split_exit=no_unit_change; fi
