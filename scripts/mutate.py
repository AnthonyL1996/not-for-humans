#!/usr/bin/env python3
"""Break the repository on purpose and confirm that the checks go red.

Each break is made in a temporary copy. It counts as caught only if the check
is green on an unbroken copy, red on the broken one, and red for the expected
reason. Needs the packages in requirements-dev.txt and tests/eslint.

  python3 scripts/mutate.py [NAME ...]
"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECK = [sys.executable, "scripts/check.py"]
TEST = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]
WORKERS = "examples/parallel/workers.sh"
DOCS = "tests/test_doc_examples.py"

# name: (file, old text, new text, command, text expected in the red output)
BREAKS = {
    "dead internal link": (
        "README.md", "(evidence/PROTOCOL.md) and the", "(evidence/GONE.md) and the",
        CHECK + ["links"], "dead link evidence/GONE.md"),
    "page missing from the README index": (
        "README.md", "[context](02-inner-loop-verification/context-management.md)", "context",
        CHECK + ["index"], "context-management.md: not linked from README.md"),
    "page missing from llms.txt": (
        "llms.txt", "[Security](01-substrate-os/security.md)", "Security",
        CHECK + ["index"], "01-substrate-os/security.md: not linked from llms.txt"),
    "Rego rule disabled": (
        "02-inner-loop-verification/stack-guardrails.md",
        'object.get(rc.change.after, "storage_encrypted", false) != true', "false",
        TEST + [DOCS, "-k", "rego"], "3 failed"),
    "ESLint pattern broken": (
        "04-workflows/software-development.md", '"**/db/client*", "**/db/client/**"', '"**/nothing"',
        TEST + [DOCS, "-k", "eslint"], "3 failed"),
    "leakage assertion removed": (
        "04-workflows/data-science.md", "    assert not overlap,", "    not overlap,",
        TEST + [DOCS, "-k", "shared_ids"], "DID NOT RAISE"),
    "start ignores a failed check": (
        WORKERS, 'worktree-db check "$path" ||', "true ||",
        TEST + ["tests/test_workers.py", "-k", "failed_check"], "test_failed_check_starts_nobody"),
    "clean deletes a dirty worktree": (
        WORKERS, 'if [[ "$discard" != 1 ]]; then', "if false; then",
        TEST + ["tests/test_workers.py", "-k", "dirty"], "test_dirty_worktree_is_kept"),
    "failed start leaves other workers running": (
        WORKERS, 'elif [[ "$phase" == launch &&', 'elif [[ "$phase" == never &&',
        TEST + ["tests/test_workers.py", "-k", "crash_at_start"], "test_agent_crash_at_start"),
    "undo drops an unchecked database": (
        WORKERS, 'if [[ -e "$state_root/$slot/checked" ]]; then', "if true; then",
        TEST + ["tests/test_workers.py", "-k", "stale_database"], "test_stale_database"),
    'clean deletes commits on a detached HEAD': (
        WORKERS, 'if [[ "$lost" != 0 ]]; then', 'if false; then',
        TEST + ["tests/test_workers.py", "-k", "detached_commits_are_kept"], "detached_commits_are_kept"),
    'clean ignores an unfinished rebase': (
        WORKERS, 'if [[ -e "$admin/$file" ]]; then', 'if false; then',
        TEST + ["tests/test_workers.py", "-k", "unfinished_rebase"], "unfinished_rebase"),
    'status counts commits on the branch only': (
        WORKERS, '/base")..HEAD"', '/base")..agent/worker-$slot"',
        TEST + ["tests/test_workers.py", "-k", "detached_commits_are_kept"], "detached_commits_are_kept"),
    'clean deletes the last branch that holds a commit': (
        WORKERS, 'elif [[ -z "$others" ]] && !', 'elif false && !',
        TEST + ["tests/test_workers.py", "-k", "last_one_to_hold"], "last_one_to_hold"),
    'clean trusts a config that hides untracked files': (
        WORKERS, ' --untracked-files=normal', '',
        TEST + ["tests/test_workers.py", "-k", "even_if_git_hides"], "even_if_git_hides"),
    'clean drops the database of a locked worktree': (
        WORKERS, 'if [[ -e "$admin/locked" ]]; then', 'if false; then',
        TEST + ["tests/test_workers.py", "-k", "locked_worktree"], "locked_worktree"),
    'clean drops the database of a worktree with submodules': (
        WORKERS, 'if [[ -d "$admin/modules" ||', 'if false && [[ -d "$admin/modules" ||',
        TEST + ["tests/test_workers.py", "-k", "submodule"], "submodule"),
    'exit code 3 of clean is a failure': (
        WORKERS, ' || "$code" == 3', '',
        TEST + ["tests/test_workers.py", "-k", "cleaned_by_hand"], "cleaned_by_hand"),
    'resume does not recreate a missing database': (
        WORKERS, 'worktree-db create "$path" ||', 'true ||',
        TEST + ["tests/test_workers.py", "-k", "resume_recreates"], "resume_recreates"),
    "clean stays in the caller's directory": (
        WORKERS, 'cd "$repo_root" ||', 'true ||',
        TEST + ["tests/test_workers.py", "-k", "from_inside_a_worker"], "from_inside_a_worker"),
    'undo deletes a branch with commits': (
        WORKERS, 'if tip="$(git rev-parse -q --verify "refs/heads/$branch")"; then', 'if git branch -q -D "$branch" && false; then',
        TEST + ["tests/test_workers.py", "-k", "undo_keeps_a_branch"], "undo_keeps_a_branch"),
    'stop signals the leader only': (
        WORKERS, 'kill -TERM -- "-$pid"', 'kill -TERM "$pid"',
        TEST + ["tests/test_workers.py", "-k", "whole_group"], "whole_group"),
    'stop never escalates to KILL': (
        WORKERS, 'kill -KILL -- "-$pid" 2>/dev/null || true', 'true',
        TEST + ["tests/test_workers.py", "-k", "ignores_term"], "ignores_term"),
    'resume ignores the branch': (
        WORKERS, '[[ "$(git -C "$path" symbolic-ref -q --short HEAD)" == "$branch" ]] ||', 'true ||',
        TEST + ["tests/test_workers.py", "-k", "resume_refuses"], "resume_refuses"),
    'discard accepted without clean': (
        WORKERS, '[[ "$discard" == 0 || "$clean" == 1 ]] ||', 'true ||',
        TEST + ["tests/test_workers.py", "-k", "discard_needs_clean"], "discard_needs_clean"),
    'worker reads the terminal': (
        WORKERS, ') </dev/null >>', ') >>',
        TEST + ["tests/test_workers.py", "-k", "read_your_terminal"], "read_your_terminal"),
    'run over budget accepted': (
        "scripts/summarise.py", 'if row["cost_usd"] > row["budget_usd"] and', 'if False and',
        TEST + ["tests/test_summarise.py"], "over the budget"),
    'lost attempts accepted': (
        "scripts/summarise.py", 'if sorted(attempts) != list(range(1, len(attempts) + 1)):', 'if False:',
        TEST + ["tests/test_summarise.py"], "do not count up from 1"),
    'valid run repeated': (
        "scripts/summarise.py", 'if any(attempts[n] != "infra_error" for n in range(1, len(attempts))):', 'if False:',
        TEST + ["tests/test_summarise.py"], "test_a_valid_run_may_not_be_run_again"),
    'missing tasks accepted': (
        "scripts/summarise.py", 'if a.expect_tasks is not None and', 'if False and',
        TEST + ["tests/test_summarise.py"], "test_missing_tasks_are_noticed"),
    'cached tokens not reported apart': (
        "scripts/summarise.py", 'row["tokens"] - row["tokens_cached"]', 'row["tokens"]',
        TEST + ["tests/test_summarise.py"], "test_cached_tokens"),
    "too many attempts accepted": (
        "evidence/schema.json", '"minimum": 1, "maximum": 3', '"minimum": 1',
        TEST + ["tests/test_summarise.py"], "above 3"),
    "isolation page quotes another number": (
        "evidence/isolation/README.md", "| 212 of 240 |", "| 112 of 240 |",
        TEST + ["tests/test_evidence.py"], "test_isolation_page_shows"),
    "README quotes another number": (
        "README.md", "gave 0 wrong results in 240", "gave 1 wrong results in 240",
        TEST + ["tests/test_evidence.py"], "test_other_pages"),
    "clean ignores edits hidden by index flags": (
        WORKERS, '&& hidden "$1"; }', '; }',
        TEST + ["tests/test_workers.py", "-k", "hidden_by_index_flags"], "hidden_by_index_flags"),
    "clean blames a sparse checkout": (
        WORKERS, 'if [[ -e "$1/${entry:2}" || -L "$1/${entry:2}" ]]; then echo hidden; fi', "echo hidden",
        TEST + ["tests/test_workers.py", "-k", "sparse"], "test_sparse_checkout"),
    'isolation summary trusts the wrong column': (
        'scripts/isolation_summary.py', 'if wrong != bool(r["wrong"]):', 'if False:',
        TEST + ["tests/test_evidence.py"], "does not match the exit code"),
    'isolation summary accepts missing rounds': (
        'scripts/isolation_summary.py', 'if set(rounds) != planned:', 'if False:',
        TEST + ["tests/test_evidence.py"], "differ from the design"),
    'upper limit too low': (
        'scripts/isolation_summary.py', '** (1 / n)', '** (1 / (4 * n))',
        TEST + ["tests/test_evidence.py"], "test_upper_bound"),
    'wrong planned comparison': (
        'scripts/summarise.py', 'PLANNED = [("checks", "prompt")', 'PLANNED = [("checks", "baseline")',
        TEST + ["tests/test_summarise.py"], "test_known_differences"),
    'interval not shared between comparisons': (
        'scripts/summarise.py', '1 - 0.05 / len(planned)', '0.95',
        TEST + ["tests/test_summarise.py"], "test_known_differences"),
    'own and public tasks mixed': (
        'scripts/summarise.py', 'if origin[t] == name', 'if True',
        TEST + ["tests/test_summarise.py"], "reported_apart"),
    'passed without the hidden test': (
        'scripts/summarise.py', 'if row["passed"] != (', 'if False and (',
        TEST + ["tests/test_summarise.py"], "passed must mean"),
    'plan spends the reserve': (
        'scripts/power.py', 'budget - RESERVE - spent', 'budget - spent',
        TEST + ["tests/test_evidence.py"], "test_plan"),
    'plan claims a test with few tasks': (
        'scripts/power.py', '"test" if n >= ENOUGH', '"test" if n >= 0',
        TEST + ["tests/test_evidence.py"], "test_plan"),
    'run cap not passed on': (
        'evidence/agents/agent.py', '"--max-budget-usd", f"{usd:.4f}"',
        '"--max-budget-usd", "99"',
        TEST + ["tests/test_agents.py", "-k", "isolated_and_capped"], "isolated_and_capped"),
    'usage limit counted as a failed run': (
        'evidence/agents/agent.py', 'return "infra_error", code in (401, 403, 429)',
        'return "agent_error", code in (401, 403, 429)',
        TEST + ["tests/test_agents.py", "-k", "limit"], "limit"),
    'usage limit does not pause': (
        'evidence/agents/agent.py', 'code in (401, 403, 429) or bool(STOP.search(text))',
        'False',
        TEST + ["tests/test_agents.py", "-k", "limit_in_the_middle"], "limit_in_the_middle"),
    'hidden tests visible to the agent': (
        'evidence/agents/agent.py', 'trees.start_tree(store, project, task["base"], claude_md',
        'trees.start_tree(store, project, task["fix"], claude_md',
        TEST + ["tests/test_agents.py", "-k", "sees_no_hidden"], "sees_no_hidden"),
    'history leaked to the agent': (
        'evidence/agents/trees.py', '    if with_git:\n        git("init", "-q", "-b", "main", cwd=dest)',
        '    if with_git:\n        git("clone", "-q", "-n", store.path, str(dest) + "-c")\n        (pathlib.Path(str(dest) + "-c") / ".git").rename(pathlib.Path(dest) / ".git")',
        TEST + ["tests/test_agents.py", "-k", "sees_no_hidden"], "sees_no_hidden"),
    'upstream agent rules left in': (
        'evidence/agents/trees.py', 'for p, e in store.read(base).items() if not AGENT_FILES.search(p)}',
        'for p, e in store.read(base).items()}',
        TEST + ["tests/test_agents.py", "-k", "sees_no_hidden"], "sees_no_hidden"),
    'setups get different rules': (
        'evidence/agents/agent.py', 'return "# Rules\\n\\n" + rules(checks)',
        'return "# Rules\\n\\n" + rules(checks[:1])',
        TEST + ["tests/test_agents.py", "-k", "same_rules or differ_only"], "same_rules"),
    'web tools not denied': (
        'evidence/agents/agent.py', '"--disallowedTools", "WebFetch,WebSearch"',
        '"--disallowedTools", "x"',
        TEST + ["tests/test_agents.py", "-k", "isolated_and_capped"], "isolated_and_capped"),
    "verifier shares the builder's session": (
        'evidence/agents/agent.py', 'getattr(s, "bench", self.bench), self.id, schema)',
        'getattr(s, "bench", self.bench), self.id or schema and "x", schema)',
        TEST + ["tests/test_agents.py", "-k", "verifier_is_fresh"], "verifier_is_fresh"),
    "agent's tests used for grading": (
        'evidence/agents/trees.py', 'if not hidden.search(p) and not AGENT_FILES.search(p)}',
        'if not AGENT_FILES.search(p)}',
        TEST + ["tests/test_agents.py", "-k", "pass_by_editing"], "pass_by_editing"),
    "agent's Git settings used on the host": (
        'evidence/agents/trees.py', 'git("-c", f"core.excludesFile={exclude}", "--git-dir", self.path, "--work-tree", folder,\n                "add"',
        'git("-C", folder, "add", "-A"); git("-c", f"core.excludesFile={exclude}", "--git-dir", self.path, "--work-tree", folder,\n                "add"',
        TEST + ["tests/test_agents.py", "-k", "do_no_harm"], "do_no_harm"),
    'unreviewed instruction runs': (
        'evidence/agents/bench.py', 't["approved"] and t["set"] == "main":',
        't["set"] == "main":',
        TEST + ["tests/test_agents.py", "-k", "unapproved"], "unapproved"),
    'uncommitted plan runs': (
        'evidence/agents/bench.py', 'if committed != (b.study / name).read_text():',
        'if False:',
        TEST + ["tests/test_agents.py", "-k", "mining_to_summary"], "not committed"),
    'task with useless tests accepted': (
        'evidence/agents/mine.py', 'if code in (0, 124):',
        'if False:',
        TEST + ["tests/test_agents.py", "-k", "useless_tests"], "useless_tests"),
    'open network for the agent': (
        'evidence/agents/sandbox.py', 'args += ["--network", NETWORK, ',
        'args += [',
        TEST + ["tests/test_agents.py", "-k", "docker_command"], "docker_command"),
    'runner ignores the total cap': (
        'evidence/agents/bench.py', 'if not self.allows(cap * len(todo)):',
        'if False:',
        TEST + ["tests/test_agents.py", "-k", "total_cap"], "total_cap"),
    'API error read as success': (
        'evidence/agents/agent.py', '    if result.get("is_error"):',
        '    if False:',
        TEST + ["tests/test_agents.py", "-k", "how_results"], "how_results"),
    'resume repeats a counted run': (
        'evidence/agents/bench.py', 'if any(r["status"] != "infra_error" for r in tries) or len(tries) >= ATTEMPTS:',
        'if len(tries) >= ATTEMPTS:',
        TEST + ["tests/test_agents.py", "-k", "cut_off"], "cut_off"),
    'resumed session counted twice': (
        'evidence/agents/agent.py', 'for u in usage.values())) - before',
        'for u in usage.values()))',
        TEST + ["tests/test_agents.py", "-k", "verifier_is_fresh"], "verifier_is_fresh"),
    'tokens without a price are free': (
        'evidence/agents/agent.py', '        return "infra_error", True, usd  # work',
        '        return status, stop, 0.0  # work',
        TEST + ["tests/test_agents.py", "-k", "without_a_price"], "without_a_price"),
    'call starts before its money is reserved': (
        'evidence/agents/money.py', '        self.add("reserve", call.name, usd)\n        yield call',
        '        yield call\n        self.add("reserve", call.name, usd)',
        TEST + ["tests/test_agents.py", "-k", "reserved_on_disk"], "reserved_on_disk"),
    "damaged ledger accepted": (
        "evidence/agents/money.py", "        except (ValueError, KeyError, TypeError):\n",
        "        except (ValueError, KeyError, TypeError):\n            self.entries = []\n        if False:\n",
        TEST + ["tests/test_agents.py", "-k", "torn_line"], "torn_line"),
    "lost ledger accepted": (
        "evidence/agents/bench.py", '            if self.ledger.spent(r["run_id"] + "/") < r["cost_usd"] - 1e-5:',
        "            if False:",
        TEST + ["tests/test_agents.py", "-k", "lost_spending"], "lost_spending"),
    'live check passes without a price': (
        'evidence/agents/bench.py', 'check("the call has a price", agent.amount((result or {}).get("total_cost_usd")) > 0,',
        'check("the call has a price", True,',
        TEST + ["tests/test_agents.py", "-k", "live_preflight"], "live_preflight"),
    'token written to the logs': (
        'evidence/agents/agent.py', 'log.write_text(self.keep.redact(out',
        'log.write_text(str(out',
        TEST + ["tests/test_agents.py", "-k", "secrets_do_not"], "secrets_do_not"),
    'tree with a login stored': (
        'evidence/agents/agent.py', '        if hits:\n            raise Leak',
        '        if False:\n            raise Leak',
        TEST + ["tests/test_agents.py", "-k", "never_stored"], "never_stored"),
    'encoded login not found': (
        'evidence/agents/guard.py', 'found = [re.escape(s.encode())] + encoded(s.encode()) + found',
        'found = [re.escape(s.encode())] + found',
        TEST + ["tests/test_agents.py", "-k", "guard_finds"], "guard_finds"),
    'container home kept': (
        'evidence/agents/agent.py', 'for path in [*homes, run_dir / "tree"',
        'for path in [run_dir / "tree"',
        TEST + ["tests/test_agents.py", "-k", "transcripts_are"], "transcripts_are"),
    'transcript not redacted': (
        'evidence/agents/agent.py', '                    keep.redact(text))',
        '                    text)',
        TEST + ["tests/test_agents.py", "-k", "transcripts_are"], "transcripts_are"),
    'summary without a scan': (
        'evidence/agents/bench.py', 'def cmd_summarise(b, a):\n    cmd_scan(b, a)',
        'def cmd_summarise(b, a):',
        TEST + ["tests/test_agents.py", "-k", "summarise_refuses"], "summarise_refuses"),
    'scan skips Git objects': (
        'evidence/agents/guard.py', 'loose = zlib.decompressobj() if',
        'loose = None if',
        TEST + ["tests/test_agents.py", "-k", "loose_git"], "loose_git"),
    'finished is said too early': (
        'evidence/agents/bench.py', 'while todo := list(self.outstanding(blocks, phase)):\n            if not self.sweep(todo, phase, cap):',
        'for todo in [list(self.outstanding(blocks, phase))]:\n            if not self.sweep(todo, phase, cap):',
        TEST + ["tests/test_agents.py", "-k", "only_when_nothing"], "only_when_nothing"),
    'time limit per call, not per run': (
        'evidence/agents/agent.py', 'seconds = self.deadline - time.monotonic()',
        'seconds = self.config["timeout"]',
        TEST + ["tests/test_agents.py", "-k", "one_time_limit"], "one_time_limit"),
    'full context counted as a fault': (
        'evidence/agents/agent.py', 'if code in (400, 413, None) and TOO_LONG.search(text):',
        'if False:',
        TEST + ["tests/test_agents.py", "-k", "full_context"], "full_context"),
    'test settings not protected': (
        'evidence/agents/projects.json', '"config": "(^|/)(conftest\\\\.py|\\\\.?pytest\\\\.(ini|toml)|pyproject\\\\.toml|tox\\\\.ini|setup\\\\.cfg|setup\\\\.py|sitecustomize\\\\.py|usercustomize\\\\.py|[^/]*\\\\.pth|\\\\.coveragerc|noxfile\\\\.py)$",\n    "setup": ["python3 -m venv /opt/env", "SETUPTOOLS_SCM_PRETEND_VERSION=99.0.0 /opt/env/bin/pip install -q -e \'.[dev]\'',
        '"config": "(^|/)conftest\\\\.py$",\n    "setup": ["python3 -m venv /opt/env", "SETUPTOOLS_SCM_PRETEND_VERSION=99.0.0 /opt/env/bin/pip install -q -e \'.[dev]\'',
        TEST + ["tests/test_agents.py", "-k", "settings_are_protected"], "settings_are_protected"),
    'files of a nested repository dropped': (
        'evidence/agents/agent.py', '            guard.remove(tree / path / ".git")',
        '            pass',
        TEST + ["tests/test_agents.py", "-k", "nested_repository"], "nested_repository"),
    'published copy tolerated': (
        'evidence/agents/bench.py', '        if out.strip():\n            raise Trouble(f"the image',
        '        if False:\n            raise Trouble(f"the image',
        TEST + ["tests/test_agents.py", "-k", "published_copy"], "published_copy"),
    "GitHub's limit not waited for": (
        'evidence/agents/mine.py', '                sleep(wait)\n                continue',
        '                return None',
        TEST + ["tests/test_agents.py", "-k", "github_limit"], "github_limit"),
    'commit message used silently': (
        'evidence/agents/mine.py', 'print(f"\\nWARNING: {e}. The',
        'str(f"\\nWARNING: {e}. The',
        TEST + ["tests/test_agents.py", "-k", "never_used_silently"], "never_used_silently"),
    'key passed to the container beside the gateway': (
        'evidence/agents/sandbox.py', '"NO_PROXY": PROXY}, None',
        '"NO_PROXY": PROXY}, secret',
        TEST + ["tests/test_agents.py", "-k", "docker_command"], "docker_command"),
    "pilot without a live check": (
        "evidence/agents/bench.py", "    need_live(b)\n    b.sandbox.ready()\n    path =", "    b.sandbox.ready()\n    path =",
        TEST + ["tests/test_agents.py", "-k", "needs_a_passed"], "needs_a_passed"),
    "summary treats runs as independent": (
        "scripts/summarise.py", "    n = len(values)\n", "    n = 3 * len(values)\n",
        TEST + ["tests/test_summarise.py"], "test_interval_width_follows_tasks"),
    "rate limit counted as dead": (
        "scripts/external_links.py", "in (404, 410)", "in (404, 410, 429)",
        TEST + ["tests/test_external_links.py"], "/limited"),
    "broken SVG": (
        "assets/diagrams/three-layers-dark.svg", "</svg>", "", CHECK + ["svg"], "not valid XML"),
    "date removed": (
        "evidence/PROTOCOL.md", "Last verified:", "Checked on", CHECK + ["dates"], "evidence/PROTOCOL.md"),
    "rule without a check": (
        "AGENTS.md", "- One topic per file. (human judgement)", "- One topic per file.",
        CHECK + ["rules"], "neither a check nor human judgement"),
    "basis table removed": (
        "03-outer-loop-orchestration/loops-and-stop-rules.md", "| Rule | Basis |", "| Rule | Why |",
        CHECK + ["basis"], "loops-and-stop-rules.md"),
    "page too long": (
        "LONG", None, None, CHECK + ["length"], "limit 100"),
    "credential committed": (
        "SECRET", None, None, CHECK + ["secrets"], "looks like a credential"),
}


def copy(target):
    listed = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                            cwd=ROOT, check=True, capture_output=True, text=True).stdout
    for name in filter(None, listed.split("\0")):
        if (ROOT / name).is_file():
            (target / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, target / name)
    modules = ROOT / "tests/eslint/node_modules"
    if modules.exists():
        (target / "tests/eslint/node_modules").symlink_to(modules)


def run(command, cwd):
    env = os.environ | {"PYTHONDONTWRITEBYTECODE": "1"}
    r = subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def apply(name, target, file, old, new):
    if file == "LONG":
        (target / "AGENTS.md").write_text((target / "AGENTS.md").read_text() + "\n" * 100)
    elif file == "SECRET":
        (target / "notes.txt").write_text("AKIA" + "A" * 16 + "\n")
    else:
        text = (target / file).read_text()
        if text.count(old) != 1:
            sys.exit(f"{name}: expected its text once in {file}, found {text.count(old)}. Update this script.")
        (target / file).write_text(text.replace(old, new))


def main():
    names = sys.argv[1:] or list(BREAKS)
    if unknown := set(names) - set(BREAKS):
        sys.exit(f"unknown break: {', '.join(sorted(unknown))}")
    green, missed = set(), 0
    with tempfile.TemporaryDirectory() as clean:
        copy(pathlib.Path(clean))
        for name in names:
            file, old, new, command, reason = BREAKS[name]
            if tuple(command) not in green:
                code, out = run(command, clean)
                if code:
                    sys.exit(f"{name}: the check is already red without the break\n{out}")
                green.add(tuple(command))
            with tempfile.TemporaryDirectory() as broken:
                copy(pathlib.Path(broken))
                apply(name, pathlib.Path(broken), file, old, new)
                code, out = run(command, broken)
            caught = code != 0 and reason in out
            missed += not caught
            print(f"{'caught' if caught else 'MISSED'}  {name}", flush=True)
            if not caught:
                print(out)
    print(f"{len(names) - missed} of {len(names)} breaks caught")
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main())
