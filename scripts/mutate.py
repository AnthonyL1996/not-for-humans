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
        "README.md", "(evidence/PROTOCOL.md) is ready", "(evidence/GONE.md) is ready",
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
        WORKERS, '"$dirty" != 0 && "$discard" != 1', '"$discard" == 2',
        TEST + ["tests/test_workers.py", "-k", "dirty"], "test_dirty_worktree_is_kept"),
    "failed start leaves other workers running": (
        WORKERS, 'elif [[ "$phase" == launch &&', 'elif [[ "$phase" == never &&',
        TEST + ["tests/test_workers.py", "-k", "crash_at_start"], "test_agent_crash_at_start"),
    "undo drops an unchecked database": (
        WORKERS, 'if [[ -e "$dir/checked" ]]; then', "if true; then",
        TEST + ["tests/test_workers.py", "-k", "stale_database"], "test_stale_database"),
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
