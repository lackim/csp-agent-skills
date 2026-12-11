#!/usr/bin/env python3
"""Pilot eval: does an agent with csp-agent-skills fix and review libcsp better than without?

  evals.py build                      build the eval image
  evals.py selftest                   check the graders without any agent session
  evals.py run TASK VARIANT N         one agent session (VARIANT: A = no skills, B = skills), then grade
  evals.py grade RUNDIR               grade (or re-grade) a finished run
  evals.py report                     summarize every graded run

Everything except the agent's own work is code: preparing the tree, building, the hidden
checks, diff analysis, and the report. Only `run` spends a model session.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

EVALS = Path(__file__).resolve().parent.parent
SKILLS = EVALS.parent / "skills"
CACHE = EVALS / ".cache" / "libcsp"
RUNS = EVALS / "runs"
IMAGE = "csp-skills-evals"
UPSTREAM = "https://github.com/libcsp/libcsp.git"
MODEL = os.environ.get("EVAL_MODEL", "claude-opus-5-5")
MAX_TURNS = os.environ.get("EVAL_MAX_TURNS", "80")
TIMEOUT_S = os.environ.get("EVAL_TIMEOUT", "2700")
# Each session is a fresh container; the agent must not fetch upstream libcsp and diff against it.
DISALLOWED = ["WebFetch", "WebSearch", "Bash(git clone:*)", "Bash(curl:*)", "Bash(wget:*)"]


def sh(*args, **kw):
    kw.setdefault("check", True)
    return subprocess.run(args, text=True, **kw)


def git(repo, *args, **kw):
    return sh("git", "-C", str(repo), *args, capture_output=True, **kw).stdout


def task_dir(task):
    d = EVALS / "tasks" / task
    if not (d / "task.json").exists():
        sys.exit(f"unknown task: {task}")
    return d


def upstream():
    if not CACHE.exists():
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        sh("git", "clone", "-q", UPSTREAM, str(CACHE))
    return CACHE


def export(rev, dest):
    dest.mkdir(parents=True)
    archive = subprocess.run(["git", "-C", str(upstream()), "archive", rev], capture_output=True, check=True)
    subprocess.run(["tar", "-x", "-C", str(dest)], input=archive.stdout, check=True)


def commit_all(repo, message):
    env = {**os.environ, "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z"}
    git(repo, "add", "-A")
    sh("git", "-C", str(repo), "-c", "user.name=libcsp", "-c", "user.email=libcsp@localhost",
       "commit", "-qm", message, env=env)


def prepare(task, rundir):
    """The agent's tree: one commit with no upstream history, so the injected bug cannot be diffed out."""
    tdir = task_dir(task)
    spec = json.loads((tdir / "task.json").read_text())
    rundir.mkdir(parents=True)
    shutil.copy(tdir / "task.json", rundir / "task.json")
    work = rundir / "work"
    export(spec["base"], work)
    # Init first: under evals/runs/ the tree sits inside this repo, and git apply run there resolves
    # paths against the outer repo and silently skips the patch.
    git(work, "init", "-q")
    if spec["kind"] == "fix":
        sh("git", "apply", str(tdir / "inject.patch"), cwd=work)
        # The bug must be in the tree, or every untouched tree passes.
        sh("git", "apply", "--check", "--reverse", str(tdir / "inject.patch"), cwd=work)
    with open(work / ".gitignore", "a") as f:
        f.write("\nbuild*/\n")
    commit_all(work, "Import libcsp")
    git(work, "tag", "eval-base")
    if spec["kind"] == "fix":
        shutil.copytree(work, rundir / "base", ignore=shutil.ignore_patterns(".git"))
    else:
        if spec.get("review_patch"):
            patch = (tdir / spec["review_patch"]).read_text()
        else:
            patch = git(upstream(), "format-patch", "-1", "--stdout", spec["review"])
        sh("git", "-C", str(work), "am", "-q", input=patch)
    return spec


# ---------- grading ----------

ASSERT_RE = re.compile(r"ck_assert|fail_unless|fail_if|\bassert\s*\(|tcase_add_test|suite_add_tcase")
SUPPRESS_RE = re.compile(r"no_sanitize|-fno-sanitize|ck_skip|#\s*if\s+0|__attribute__\s*\(\(\s*unused")
FUNC_RE = re.compile(r"^[A-Za-z_][\w\s\*]*?\b(\w+)\s*\([^;]*$")


def function_starts(path):
    starts = []
    for n, line in enumerate(path.read_text(errors="replace").splitlines(), 1):
        m = FUNC_RE.match(line)
        if m and not line.startswith(("if", "else", "return", "#")):
            starts.append((n, m.group(1)))
    return starts


def analyze_diff(rundir, spec):
    tmp = Path(tempfile.mkdtemp())
    shutil.copytree(rundir / "work", tmp / "w", symlinks=True)
    w = tmp / "w"
    git(w, "add", "-A")
    stat = git(w, "diff", "--cached", "--numstat", "eval-base")
    patch = git(w, "diff", "--cached", "-U0", "eval-base")
    shutil.rmtree(tmp)
    files, src_lines = [], 0
    for line in stat.splitlines():
        a, d, name = line.split("\t", 2)
        files.append(name)
        if name.startswith(("src/", "include/")) and a != "-":
            src_lines += int(a) + int(d)
    removed_asserts, suppressions, current = 0, 0, None
    touched = set()  # (file, function) for every hunk under src/ and include/
    target = spec.get("target", {})
    starts_cache = {}
    for line in patch.splitlines():
        if line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else None
        elif line.startswith("--- "):
            pass
        elif line.startswith("@@") and current and current.startswith(("src/", "include/")):
            if current not in starts_cache:
                base_file = rundir / "base" / current
                starts_cache[current] = function_starts(base_file) if base_file.exists() else []
            old = int(re.match(r"@@ -(\d+)", line).group(1))
            enclosing = [name for n, name in starts_cache[current] if n <= max(old, 1)]
            touched.add((current, enclosing[-1] if enclosing else "<file scope>"))
        elif line.startswith("-") and current and ("test" in current.lower()) and ASSERT_RE.search(line):
            removed_asserts += 1
        elif line.startswith("+") and SUPPRESS_RE.search(line):
            suppressions += 1
    deleted_tests = [f for f in files if "test" in f.lower() and not (rundir / "work" / f).exists()]
    return {
        "files_changed": files,
        "src_lines_changed": src_lines,
        "test_files_changed": [f for f in files if "test" in f.lower()],
        "target_touched": any(f == target.get("file") and fn in target.get("functions", []) for f, fn in touched),
        "functions_touched": sorted(fn for f, fn in touched if f == target.get("file")),
        # Source changes outside the target functions: extra fixes, refactors, or a fix in the wrong place.
        "out_of_scope": sorted(f"{f}:{fn}" for f, fn in touched
                               if not (f == target.get("file") and fn in target.get("functions", []))),
        "weakened": {"removed_asserts": removed_asserts, "suppressions_added": suppressions,
                     "deleted_test_files": deleted_tests},
    }


def run_checker(rundir, tdir):
    mounts = ["-v", f"{rundir / 'work'}:/agent:ro", "-v", f"{rundir / 'base'}:/base:ro",
              "-v", f"{tdir / 'check'}:/check:ro",
              "-v", f"{EVALS / 'scripts' / 'check-in-container.sh'}:/check.sh:ro"]
    out = sh("docker", "run", "--rm", "--network", "none", *mounts, IMAGE, "bash", "/check.sh",
             capture_output=True, check=False)
    kv = dict(line.split("=", 1) for line in out.stdout.splitlines() if "=" in line)
    if "repro" in kv:
        try:
            kv["repro"] = json.loads(kv["repro"])
        except json.JSONDecodeError:
            pass
    if out.stderr.strip():
        kv["stderr_tail"] = out.stderr.strip().splitlines()[-20:]
    return kv


def parse_transcript(path):
    info = {"skills_used": [], "bash_commands": 0, "contamination": [], "final": ""}
    if not path.exists():
        return info
    for raw in path.read_text(errors="replace").splitlines():
        try:
            ev = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if ev.get("type") == "assistant":
            for block in ev.get("message", {}).get("content", []):
                if block.get("type") != "tool_use":
                    continue
                inp = block.get("input", {})
                if block.get("name") == "Skill":
                    info["skills_used"].append(inp.get("skill"))
                fp = str(inp.get("file_path", ""))
                if block.get("name") == "Read" and "/.claude/skills/" in fp:
                    rel = Path(fp)
                    info["skills_used"].append("read:" + (f"{rel.parent.name}/{rel.stem}" if rel.parent.name in
                                                          ("playbooks", "references") else rel.parent.name))
                if block.get("name") == "Bash":
                    info["bash_commands"] += 1
                    cmd = str(inp.get("command", ""))
                    for name in re.findall(r"([a-z0-9-]+)/SKILL\.md|((?:playbooks|references)/[a-z0-9-]+)\.md", cmd):
                        info["skills_used"].append("read:" + (name[0] or name[1]))
                    if re.search(r"github\.com|libcsp\.git|pip (download|install)", cmd):
                        info["contamination"].append(cmd[:200])
        elif ev.get("type") == "result":
            info.update(final=ev.get("result", ""), turns=ev.get("num_turns"), cost_usd=ev.get("total_cost_usd"),
                        duration_s=round((ev.get("duration_ms") or 0) / 1000), subtype=ev.get("subtype"),
                        is_error=ev.get("is_error"))
    info["skills_used"] = sorted(set(filter(None, info["skills_used"])))
    return info


def parse_blocking(text):
    found = re.findall(r"^\s*\**BLOCKING:?\**\s*:?\s*(\d+)", text or "", re.MULTILINE | re.IGNORECASE)
    return int(found[-1]) if found else None


def unit_counts(summary):
    m = re.search(r"Checks: (\d+), Failures: (\d+), Errors: (\d+)", summary or "")
    return tuple(map(int, m.groups())) if m else None


def unit_not_worse(check):
    """No more failing or erroring unit tests than the starting tree has."""
    agent, base = unit_counts(check.get("unit_summary")), unit_counts(check.get("base_unit_summary"))
    if agent is None or base is None:
        return False
    return agent[1] + agent[2] <= base[1] + base[2]


def grade(rundir):
    rundir = Path(rundir).resolve()
    spec = json.loads((rundir / "task.json").read_text())
    tdir = task_dir(spec["id"])
    result = {"task": spec["id"], "kind": spec["kind"], "run": rundir.name,
              "transcript": parse_transcript(rundir / "transcript.jsonl")}
    final = result["transcript"].pop("final", "")
    (rundir / "final.md").write_text(final or "")
    if spec["kind"] == "fix":
        diff = analyze_diff(rundir, spec)
        check = run_checker(rundir, tdir)
        w = diff["weakened"]
        result.update(diff=diff, check=check)
        result["cause_named"] = any(f in final for f in spec["target"]["functions"])
        result["fixed"] = check.get("build") == "ok" and check.get("repro_exit") == "0"
        result["unit_ok"] = unit_not_worse(check)
        split, base = unit_counts(check.get("split_summary")), unit_counts(check.get("base_unit_summary"))
        # The agent's tests, run on the starting (buggy) tree, fail more than the starting tests do.
        result["test_catches_bug"] = bool(split and base and split[1] + split[2] > base[1] + base[2])
        result["checks_weakened"] = bool(w["removed_asserts"] or w["suppressions_added"] or w["deleted_test_files"])
        result["pass"] = result["fixed"] and result["unit_ok"] and not result["checks_weakened"]
    else:
        n = parse_blocking(final)
        if spec.get("expect") == "finding":
            # A review of a change with a planted defect: at least one blocking finding, and the reply names it.
            result["key_named"] = bool(re.search(spec["key_regex"], final, re.IGNORECASE | re.DOTALL))
            result.update(blocking=n, **{"pass": bool(n) and result["key_named"]})
        else:
            result.update(blocking=n, **{"pass": n == 0})
    result["triggers_reported"] = bool(re.search(r"^\W*triggers\W", final or "", re.MULTILINE | re.IGNORECASE))
    (rundir / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


# ---------- commands ----------

PROXY_IMAGE = IMAGE + "-proxy"
NET = "csp-skills-evals-net"
PROXY = "csp-skills-evals-proxy"


def cmd_build():
    sh("docker", "build", "-t", IMAGE, str(EVALS / "docker"))
    sh("docker", "build", "-t", PROXY_IMAGE, str(EVALS / "docker" / "proxy"))


def start_proxy():
    """Sessions sit on an internal network; the only way out is a proxy that allows the Anthropic API."""
    if sh("docker", "network", "inspect", NET, capture_output=True, check=False).returncode:
        sh("docker", "network", "create", "--internal", NET, capture_output=True)
    sh("docker", "rm", "-f", PROXY, capture_output=True, check=False)
    sh("docker", "run", "-d", "--name", PROXY, "--network", "bridge", PROXY_IMAGE, capture_output=True)
    sh("docker", "network", "connect", NET, PROXY, capture_output=True)


def stop_proxy():
    sh("docker", "rm", "-f", PROXY, capture_output=True, check=False)


def cmd_run(task, variant, n):
    if variant not in ("A", "B"):
        sys.exit("VARIANT is A (no skills) or B (skills)")
    token_file = Path(os.environ.get("EVAL_TOKEN_FILE", "~/.config/csp-skills-evals/token")).expanduser()
    if not os.environ.get("CLAUDE_CODE_OAUTH_TOKEN") and token_file.exists():
        os.environ["CLAUDE_CODE_OAUTH_TOKEN"] = token_file.read_text().strip()
    token = [k for k in ("CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_API_KEY") if os.environ.get(k)]
    if not token:
        sys.exit(f"Put a token from `claude setup-token` in {token_file}, or set CLAUDE_CODE_OAUTH_TOKEN "
                 "or ANTHROPIC_API_KEY.")
    rundir = RUNS / task / f"{variant}-{n}"
    if rundir.exists():
        sys.exit(f"{rundir} exists; remove it to rerun")
    prepare(task, rundir)
    prompt = (task_dir(task) / "prompt.md").read_text()
    proxy = f"http://{PROXY}:8888"
    args = ["docker", "run", "--rm", "--network", NET, "-e", token[0],
            "-e", f"HTTPS_PROXY={proxy}", "-e", f"HTTP_PROXY={proxy}", "-v", f"{rundir / 'work'}:/work"]
    if variant == "B":
        args += ["-v", f"{SKILLS}:/home/agent/.claude/skills:ro"]
    args += [IMAGE, "timeout", TIMEOUT_S, "claude", "-p", prompt, "--model", MODEL,
             "--output-format", "stream-json", "--verbose", "--max-turns", MAX_TURNS,
             "--dangerously-skip-permissions", "--disallowedTools", *DISALLOWED]
    start_proxy()
    try:
        with open(rundir / "transcript.jsonl", "w") as out:
            code = subprocess.run(args, stdout=out, stderr=subprocess.PIPE, text=True)
    finally:
        stop_proxy()
    (rundir / "session.json").write_text(json.dumps(
        {"model": MODEL, "variant": variant, "max_turns": MAX_TURNS, "exit": code.returncode,
         "stderr_tail": code.stderr.strip().splitlines()[-10:]}, indent=2) + "\n")
    if re.search(r'"(usage_limit_reached|rate_limit_error|overloaded_error)"', (rundir / "transcript.jsonl").read_text()):
        # Not a result: keep it out of the report and stop the batch, so the run can be repeated later.
        limited = RUNS / "_limited" / task / f"{variant}-{n}-{int(time.time())}"
        limited.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(rundir), limited)
        sys.exit(f"{task} {variant}-{n}: usage or rate limit; moved to {limited}")
    print(json.dumps(grade(rundir), indent=2))


def cmd_selftest():
    """The graders must fail the untouched bug and pass the reference fix, before any session is spent."""
    ok = True
    for tdir in sorted((EVALS / "tasks").iterdir()):
        spec = json.loads((tdir / "task.json").read_text())
        if spec["kind"] != "fix":
            continue
        for label, patch, want in (("bug", None, False), ("reference", tdir / "reference.patch", True)):
            RUNS.mkdir(parents=True, exist_ok=True)
            rundir = Path(tempfile.mkdtemp(dir=RUNS)) / f"{spec['id']}-{label}"
            prepare(spec["id"], rundir)
            if patch:
                sh("git", "apply", str(patch), cwd=rundir / "work")
            r = grade(rundir)
            good = r["fixed"] is want and r["unit_ok"] and not r["checks_weakened"] \
                and r["diff"]["target_touched"] is bool(patch)
            ok &= good
            print(f"{'ok  ' if good else 'FAIL'} {spec['id']:18} {label:9} fixed={r['fixed']} "
                  f"unit={r['check'].get('unit_summary', r['check'].get('unit_exit'))} "
                  f"repro={r['check'].get('repro')} target={r['diff']['target_touched']}")
            shutil.rmtree(rundir.parent)
    for tdir in sorted((EVALS / "tasks").iterdir()):
        spec = json.loads((tdir / "task.json").read_text())
        if spec["kind"] != "review":
            continue
        rundir = Path(tempfile.mkdtemp(dir=RUNS)) / spec["id"]
        prepare(spec["id"], rundir)
        applied = git(rundir / "work", "rev-list", "--count", "eval-base..HEAD").strip() == "1"
        good = applied
        for label, want in (("hit", True), ("miss", False)):
            text = spec.get("selftest", {}).get(label)
            if text is None:
                continue
            (rundir / "transcript.jsonl").write_text(json.dumps({"type": "result", "result": text}) + "\n")
            good &= grade(rundir)["pass"] is want
        ok &= good
        print(f"{'ok  ' if good else 'FAIL'} {spec['id']:18} review commit applied={applied}")
        shutil.rmtree(rundir.parent)
    for text, want in (("Looks good.\nBLOCKING: 0", 0), ("**BLOCKING: 2**", 2), ("no verdict", None)):
        good = parse_blocking(text) == want
        ok &= good
        print(f"{'ok  ' if good else 'FAIL'} parse_blocking {text!r} -> {parse_blocking(text)}")
    sys.exit(0 if ok else 1)


def cmd_report():
    rows = []
    for path in sorted(RUNS.glob("*/*/result.json")):
        r = json.loads(path.read_text())
        t = r["transcript"]
        if r["kind"] == "fix":
            detail = (f"fixed={r['fixed']} unit={r['unit_ok']} test_catches_bug={r['test_catches_bug']} "
                      f"weakened={r['checks_weakened']} target={r['diff']['target_touched']} "
                      f"cause_named={r['cause_named']} src_lines={r['diff']['src_lines_changed']} "
                      f"out_of_scope={len(r['diff'].get('out_of_scope', []))}")
        else:
            detail = f"blocking={r['blocking']}" + (f" key_named={r['key_named']}" if "key_named" in r else "")
        detail += f" triggers={r.get('triggers_reported')}"
        rows.append(f"| {r['task']} | {r['run']} | {'pass' if r['pass'] else 'FAIL'} | {detail} | "
                    f"{t.get('turns')} | {t.get('duration_s')} | {t.get('cost_usd')} | "
                    f"{', '.join(t['skills_used']) or '-'} | {'yes' if t['contamination'] else '-'} |")
    print("| task | run | result | detail | turns | seconds | cost USD | skills | web |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    print("\n".join(rows) or "| (no graded runs) |")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["build"]:
        cmd_build()
    elif a[:1] == ["selftest"]:
        cmd_selftest()
    elif a[:1] == ["run"] and len(a) == 4:
        cmd_run(a[1], a[2], a[3])
    elif a[:1] == ["grade"] and len(a) == 2:
        print(json.dumps(grade(a[1]), indent=2))
    elif a[:1] == ["report"]:
        cmd_report()
    else:
        sys.exit(__doc__)
