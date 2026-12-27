"""examples/parallel/workers.sh against a stub worktree-db and a stub agent.

The stub follows the documented worktree-db commands. It is not the real tool,
so these tests say nothing about Postgres or Neon.
"""
import os
import pathlib
import shutil
import signal
import subprocess
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "examples/parallel/workers.sh"

STUB_DB = r"""#!/usr/bin/env bash
set -eu
path="$(cd "${2:-.}" 2>/dev/null && pwd -P || echo "${2:-.}")"
name="$(basename "$path")"
echo "$1 $name" >>"$STUB/calls"
case "$1" in
  create)
    [ "$name" != "${STUB_FAIL_CREATE:-}" ] || { echo "stub: create failed" >&2; exit 1; }
    [ ! -e "$STUB/db-$name" ] || { echo "stub: database exists" >&2; exit 1; }
    touch "$STUB/db-$name"
    echo "DATABASE_URL=stub://$name" >"$path/.env.localdb"
    [ -z "${STUB_CREATE_COMMITS:-}" ] || git -C "$path" commit -q --allow-empty -m "from the hook"
    ;;
  check)
    [ "$name" != "${STUB_FAIL_CHECK:-}" ] || { echo "stub: check failed" >&2; exit 1; }
    [ -z "${STUB_SLOW_CHECK:-}" ] || sleep 1
    [ -s "$path/.env.localdb" ] && [ -e "$STUB/db-$name" ]
    ;;
  clean)
    [ -z "${STUB_FAIL_CLEAN:-}" ] || { echo "stub: server down" >&2; exit 1; }
    [ -e "$STUB/db-$name" ] || [ -e "$path/.env.localdb" ] || { echo "stub: nothing matched" >&2; exit 3; }
    rm -f "$STUB/db-$name" "$path/.env.localdb"
    ;;
  *) exit 2 ;;
esac
"""

# Leaves a marker, starts a child and then waits, like an agent running a server.
STUB_AGENT = r"""#!/usr/bin/env bash
echo "slot=$WORKER_SLOT port=$PORT url=${DATABASE_URL:-none} cwd=$PWD" >"$STUB/agent-$WORKER_SLOT"
[ "$WORKER_SLOT" != "${STUB_AGENT_CRASH:-}" ] || exit 3
[ -z "${STUB_AGENT_READS:-}" ] || cat >"$STUB/stdin-$WORKER_SLOT"
[ -z "${STUB_AGENT_QUICK:-}" ] || exit 0
[ -z "${STUB_AGENT_STUBBORN:-}" ] || trap '' TERM
if [ -n "${STUB_AGENT_POLITE:-}" ]; then
  bash -c 'trap "echo bye >\"$STUB/bye-$WORKER_SLOT\"; exit" TERM; while :; do sleep 0.1; done' &
fi
sleep 300 &
echo $! >"$STUB/child-$WORKER_SLOT"
wait
"""


class Env:
    def __init__(self, tmp):
        self.tmp = tmp.resolve()
        self.repo, self.stub = self.tmp / "repo", self.tmp / "stub"
        self.trees = self.tmp / "repo-workers"
        for d in (self.repo, self.stub, self.tmp / "bin"):
            d.mkdir()
        for name, body in (("worktree-db", STUB_DB), ("stub-agent", STUB_AGENT)):
            (self.tmp / "bin" / name).write_text(body)
            (self.tmp / "bin" / name).chmod(0o755)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env |= {
            "PATH": f"{self.tmp}/bin:{os.environ['PATH']}", "STUB": str(self.stub),
            "WORKERS_GRACE": "0.5", "WORKERS_KILL_AFTER": "2",
            "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1",
            "DATABASE_URL": "postgres://production",
        }
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "ci@example.com")
        self.git("config", "user.name", "CI")
        self.git("commit", "-q", "--allow-empty", "-m", "init")
        (self.repo / ".git/info/exclude").write_text(".env.localdb\n")
        hook = self.repo / ".git/hooks/post-checkout"
        hook.write_text('#!/bin/sh\ncase "$1" in *[!0]*) exit 0;; esac\nexec worktree-db create\n')
        hook.chmod(0o755)

    def git(self, *args, cwd=None):
        return subprocess.run(["git", *args], cwd=cwd or self.repo, env=self.env, check=True,
                              capture_output=True, text=True).stdout

    def run(self, *args, cwd=None, typed=None, **extra):
        return subprocess.run([str(SCRIPT), *args], cwd=cwd or self.repo, env=self.env | extra,
                              input=typed, capture_output=True, text=True, timeout=60)

    def start(self, n=2, *opts, **extra):
        return self.run("start", *opts, str(n), "--", "stub-agent", **extra)

    def agents(self):
        return sorted(p.name for p in self.stub.glob("agent-*"))

    def dbs(self):
        return sorted(p.name for p in self.stub.glob("db-*"))

    def branches(self):
        return self.git("branch", "--list", "agent/*", "--format=%(refname:short)").split()

    def state(self, slot):
        line = [l for l in self.run("status").stdout.splitlines() if l.startswith(f"slot={slot} ")]
        return line[0].split()[1].removeprefix("state=") if line else None

    def pid(self, slot):
        return int((self.repo / f".git/parallel-workers/{slot}/pid").read_text())


def alive(pid):
    out = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout
    return bool(out.strip()) and not out.strip().startswith("Z")


def wait_for(condition, seconds=10):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return
        time.sleep(0.05)
    raise AssertionError("timed out")


def kill_leftovers(e):
    for f in (e.repo / ".git/parallel-workers").glob("*/pid"):
        try:
            os.killpg(int(f.read_text()), signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass


@pytest.fixture
def env(tmp_path):
    e = Env(tmp_path)
    yield e
    kill_leftovers(e)


def test_start_and_clean_stop(env):
    r = env.start(3)
    assert r.returncode == 0, r.stderr
    assert r.stdout.count("state=running") == 3
    assert env.dbs() == ["db-worker-1", "db-worker-2", "db-worker-3"]
    seen = (env.stub / "agent-2").read_text()
    assert "port=3002" in seen and f"cwd={env.trees}/worker-2" in seen
    assert "url=none" in seen, "the inherited DATABASE_URL must not reach a worker"
    children = [int((env.stub / f"child-{i}").read_text()) for i in (1, 2, 3)]
    r = env.run("stop", "--clean")
    assert r.returncode == 0, r.stderr
    assert not any(alive(c) for c in children)
    assert env.dbs() == [] and env.branches() == []
    assert env.git("worktree", "list").count("\n") == 1


def test_failed_check_starts_nobody(env):
    r = env.start(3, STUB_FAIL_CHECK="worker-3")
    assert r.returncode != 0
    assert "check failed" in r.stderr
    assert env.agents() == [], "a worker was started although a check failed"
    assert not list(env.trees.glob("*")) and env.branches() == []
    assert env.dbs() == ["db-worker-3"], "only databases that passed their check may be dropped"
    assert "database left alone" in r.stderr


def test_missing_hook_starts_nobody(env):
    (env.repo / ".git/hooks/post-checkout").unlink()
    r = env.start(1)
    assert r.returncode != 0 and env.agents() == []
    assert not list(env.trees.glob("*"))


def test_stale_database_is_never_dropped(env):
    (env.stub / "db-worker-2").write_text("older data")
    r = env.start(2)
    assert r.returncode != 0 and env.agents() == []
    assert env.dbs() == ["db-worker-2"]
    assert env.branches() == [] and not list(env.trees.glob("*"))


def test_agent_crash_at_start_stops_the_others_and_keeps_work(env):
    r = env.start(3, STUB_AGENT_CRASH="2")
    assert r.returncode != 0 and "exited:3" in r.stderr
    assert not alive(int((env.stub / "child-1").read_text()))
    assert not alive(int((env.stub / "child-3").read_text()))
    assert len(list(env.trees.glob("*"))) == 3


def test_quick_success_is_not_a_failure(env):
    assert env.start(1, STUB_AGENT_QUICK="1").returncode == 0
    assert env.state(1) == "exited:0"


def test_dirty_worktree_is_kept_without_the_flag(env):
    assert env.start(2).returncode == 0
    (env.trees / "worker-1/new.txt").write_text("work")
    r = env.run("stop", "--clean")
    assert r.returncode != 0 and "uncommitted" in r.stderr
    assert (env.trees / "worker-1/new.txt").exists()
    assert env.dbs() == ["db-worker-1"], "a kept worktree keeps its database"
    assert env.run("stop", "--clean", "--discard-uncommitted", "1").returncode == 0
    assert not (env.trees / "worker-1").exists() and env.dbs() == []


def test_failed_database_clean_keeps_the_worktree(env):
    assert env.start(1).returncode == 0
    r = env.run("stop", "--clean", STUB_FAIL_CLEAN="1")
    assert r.returncode != 0 and (env.trees / "worker-1").exists()
    assert env.run("stop", "--clean").returncode == 0


def test_commits_survive_clean(env):
    assert env.start(1).returncode == 0
    env.git("commit", "-q", "--allow-empty", "-m", "work", cwd=env.trees / "worker-1")
    r = env.run("stop", "--clean")
    assert r.returncode == 0, r.stderr
    assert env.branches() == ["agent/worker-1"]


def test_killed_worker_can_be_resumed(env):
    assert env.start(1).returncode == 0
    (env.trees / "worker-1/half.txt").write_text("half done")
    os.killpg(env.pid(1), signal.SIGKILL)
    wait_for(lambda: env.state(1) == "died")
    assert env.start(1).returncode != 0, "a plain start must not reuse a crashed slot"
    assert env.start(1, "--resume", STUB_FAIL_CHECK="worker-1").returncode != 0
    assert (env.trees / "worker-1/half.txt").exists(), "a failed resume must not delete work"
    r = env.start(1, "--resume")
    assert r.returncode == 0, r.stderr
    assert env.state(1) == "running" and (env.trees / "worker-1/half.txt").exists()


def test_running_worker_blocks_a_second_start(env):
    assert env.start(1).returncode == 0
    r = env.start(1, "--resume")
    assert r.returncode != 0 and "live processes" in r.stderr
    assert env.state(1) == "running"


def test_children_of_a_dead_worker_are_reported_not_ignored(env):
    assert env.start(1).returncode == 0
    os.kill(env.pid(1), signal.SIGKILL)
    wait_for(lambda: env.state(1) == "orphaned")
    r = env.run("stop", "--clean")
    assert r.returncode != 0 and (env.trees / "worker-1").exists()


def test_reused_pid_is_not_killed(env):
    assert env.start(1).returncode == 0
    os.killpg(env.pid(1), signal.SIGKILL)
    other = subprocess.Popen(["sleep", "300"], start_new_session=True)
    try:
        (env.repo / ".git/parallel-workers/1/pid").write_text(str(other.pid))
        (env.repo / ".git/parallel-workers/1/started").write_text("an earlier time")
        assert env.run("stop").returncode == 0
        assert alive(other.pid)
    finally:
        other.kill()
        other.wait()


def test_lock_blocks_a_second_run(env):
    (env.repo / ".git/parallel-workers/lock").mkdir(parents=True)
    r = env.start(1)
    assert r.returncode != 0 and "another workers.sh" in r.stderr
    assert (env.repo / ".git/parallel-workers/lock").exists()


def test_interrupted_start_is_undone(env):
    p = subprocess.Popen([str(SCRIPT), "start", "2", "--", "stub-agent"], cwd=env.repo,
                         env=env.env | {"STUB_SLOW_CHECK": "1"}, stderr=subprocess.PIPE, text=True)
    wait_for(lambda: "check worker-2" in (env.stub / "calls").read_text()
             if (env.stub / "calls").exists() else False)
    p.send_signal(signal.SIGTERM)
    p.communicate(timeout=30)
    assert p.returncode == 130 and env.agents() == []
    assert env.branches() == [] and not list(env.trees.glob("*"))
    assert not (env.repo / ".git/parallel-workers/lock").exists()


# --- commits are never discarded -------------------------------------------
def commit(env, slot=1, name="work"):
    tree = env.trees / f"worker-{slot}"
    (tree / name).write_text(name)
    env.git("add", name, cwd=tree)
    env.git("commit", "-q", "-m", name, cwd=tree)
    return env.git("rev-parse", "HEAD", cwd=tree).strip()


@pytest.mark.parametrize("options", [["--clean"], ["--clean", "--discard-uncommitted"]])
def test_detached_commits_are_kept(env, options):
    assert env.start(2).returncode == 0
    env.git("checkout", "-q", "--detach", cwd=env.trees / "worker-1")
    sha = commit(env)
    (env.trees / "worker-1/loose.txt").write_text("x") if len(options) == 2 else None
    assert "commits=1" in env.run("status").stdout.splitlines()[0]
    r = env.run("stop", *options)
    assert r.returncode != 0 and "no branch" in r.stderr
    assert (env.trees / "worker-1/work").exists() and env.dbs() == ["db-worker-1"]
    env.git("branch", "rescued", sha)
    assert env.run("stop", "--clean", "--discard-uncommitted").returncode == 0
    assert env.branches() == []


def test_detached_commits_survive_a_deleted_worktree_directory(env):
    assert env.start(1).returncode == 0
    env.git("checkout", "-q", "--detach", cwd=env.trees / "worker-1")
    sha = commit(env)
    env.run("stop")
    shutil.rmtree(env.trees / "worker-1")
    r = env.run("stop", "--clean")
    assert r.returncode != 0 and sha[:7] in r.stderr
    env.git("branch", "rescued", sha)
    assert env.run("stop", "--clean").returncode == 0
    assert env.start(1).returncode == 0, "the slot must be usable again"


def test_unfinished_rebase_is_kept(env):
    assert env.start(1).returncode == 0
    tree = env.trees / "worker-1"
    commit(env)
    env.git("branch", "other", "main")
    env.git("config", "advice.detachedHead", "false")
    subprocess.run(["git", "rebase", "--exec", "false", "main"], cwd=tree, env=env.env, capture_output=True)
    assert "rebase" in env.git("status", cwd=tree)
    r = env.run("stop", "--clean", "--discard-uncommitted")
    assert r.returncode != 0 and "unfinished" in r.stderr and tree.exists()
    env.git("rebase", "--abort", cwd=tree)
    assert env.run("stop", "--clean").returncode == 0


def test_branch_is_kept_when_it_is_the_last_one_to_hold_its_base(env):
    env.git("checkout", "-q", "-b", "temporary")
    env.git("commit", "-q", "--allow-empty", "-m", "base")
    assert env.start(1).returncode == 0
    env.git("checkout", "-q", "main")
    env.git("branch", "-D", "temporary")
    assert env.run("stop", "--clean").returncode == 0
    assert env.branches() == ["agent/worker-1"]


def test_undo_keeps_a_branch_with_commits(env):
    r = env.start(1, STUB_CREATE_COMMITS="1", STUB_FAIL_CHECK="worker-1")
    assert r.returncode != 0 and env.branches() == ["agent/worker-1"]


def test_untracked_files_count_even_if_git_hides_them(env):
    env.git("config", "status.showUntrackedFiles", "no")
    assert env.start(1).returncode == 0
    (env.trees / "worker-1/new.txt").write_text("work")
    assert env.run("stop", "--clean").returncode != 0
    assert (env.trees / "worker-1/new.txt").exists()


@pytest.mark.parametrize("flag", ["--skip-worktree", "--assume-unchanged"])
def test_edits_hidden_by_index_flags_are_kept(env, flag):
    (env.repo / "a.txt").write_text("old")
    env.git("add", "a.txt")
    env.git("commit", "-q", "-m", "a")
    assert env.start(1).returncode == 0
    tree = env.trees / "worker-1"
    env.git("update-index", flag, "a.txt", cwd=tree)
    (tree / "a.txt").write_text("new")
    assert env.git("status", "--porcelain", cwd=tree) == ""
    r = env.run("stop", "--clean")
    assert r.returncode != 0 and "git status hides them" in r.stderr
    assert (tree / "a.txt").read_text() == "new" and env.dbs() == ["db-worker-1"]
    assert env.run("stop", "--clean", "--discard-uncommitted").returncode == 0


def test_sparse_checkout_does_not_block_clean(env):
    for name in ("in/a.txt", "out/b.txt"):
        (env.repo / name).parent.mkdir()
        (env.repo / name).write_text("x")
    env.git("add", ".")
    env.git("commit", "-q", "-m", "files")
    assert env.start(1).returncode == 0
    tree = env.trees / "worker-1"
    env.git("sparse-checkout", "set", "in", cwd=tree)
    assert not (tree / "out").exists()
    r = env.run("stop", "--clean")
    assert r.returncode == 0, r.stderr


# --- slots do not get stuck ------------------------------------------------
def test_locked_worktree_keeps_its_database(env):
    assert env.start(1).returncode == 0
    env.git("worktree", "lock", str(env.trees / "worker-1"))
    r = env.run("stop", "--clean")
    assert r.returncode != 0 and "locked" in r.stderr
    assert env.dbs() == ["db-worker-1"]
    env.git("worktree", "unlock", str(env.trees / "worker-1"))
    assert env.run("stop", "--clean").returncode == 0


def test_worktree_with_submodule_keeps_its_database(env):
    lib = env.tmp / "lib"
    env.git("clone", "-q", str(env.repo), str(lib))
    env.git("-c", "protocol.file.allow=always", "submodule", "add", "-q", str(lib), "lib")
    env.git("commit", "-q", "-m", "submodule")
    assert env.start(1).returncode == 0
    r = env.run("stop", "--clean", "--discard-uncommitted")
    assert r.returncode != 0 and "submodule" in r.stderr
    assert env.dbs() == ["db-worker-1"]


def clean_by_hand(env):
    subprocess.run(["worktree-db", "clean", str(env.trees / "worker-1")], env=env.env, check=True)


def test_clean_after_the_database_was_cleaned_by_hand(env):
    assert env.start(1).returncode == 0
    env.run("stop")
    clean_by_hand(env)
    r = env.run("stop", "--clean")
    assert r.returncode == 0, r.stderr
    assert not (env.trees / "worker-1").exists() and env.state(1) is None


def test_resume_recreates_a_missing_database(env):
    assert env.start(1).returncode == 0
    env.run("stop")
    clean_by_hand(env)
    r = env.start(1, "--resume")
    assert r.returncode == 0, r.stderr
    assert "made a new database" in r.stderr
    assert env.dbs() == ["db-worker-1"] and env.state(1) == "running"


def test_clean_after_the_worktree_was_removed_by_hand(env):
    assert env.start(1).returncode == 0
    env.run("stop")
    env.git("worktree", "remove", str(env.trees / "worker-1"))
    assert env.run("stop", "--clean").returncode == 0
    assert env.dbs() == [] and env.start(1).returncode == 0


def test_clean_from_inside_a_worker(env):
    assert env.start(1).returncode == 0
    r = env.run("stop", "--clean", cwd=env.trees / "worker-1")
    assert r.returncode == 0, r.stderr
    assert "is kept" not in r.stderr and env.branches() == []


# --- processes and options -------------------------------------------------
def test_resume_refuses_another_branch(env):
    assert env.start(1).returncode == 0
    env.run("stop")
    env.git("checkout", "-q", "-b", "other", cwd=env.trees / "worker-1")
    r = env.start(1, "--resume")
    assert r.returncode != 0 and "not on agent/worker-1" in r.stderr


def test_stop_asks_the_whole_group_politely(env):
    assert env.start(1, STUB_AGENT_POLITE="1").returncode == 0
    assert env.run("stop", WORKERS_KILL_AFTER="5").returncode == 0
    assert (env.stub / "bye-1").exists(), "TERM must reach the agent's children"


def test_stop_kills_what_ignores_term(env):
    assert env.start(1, STUB_AGENT_STUBBORN="1").returncode == 0
    child = int((env.stub / "child-1").read_text())
    assert env.run("stop", WORKERS_KILL_AFTER="1").returncode == 0
    assert not alive(child)


def test_discard_needs_clean(env):
    assert env.start(1).returncode == 0
    r = env.run("stop", "--discard-uncommitted")
    assert r.returncode != 0 and "only works with --clean" in r.stderr
    assert env.state(1) == "running"


def test_worker_does_not_read_your_terminal(env):
    r = env.run("start", "1", "--", "stub-agent", typed="secret", STUB_AGENT_READS="1", STUB_AGENT_QUICK="1")
    assert r.returncode == 0
    assert (env.stub / "stdin-1").read_text() == ""


def test_relative_workers_dir_and_base_from_a_worktree(env):
    env.git("checkout", "-q", "-b", "topic")
    env.git("commit", "-q", "--allow-empty", "-m", "topic")
    (env.repo / "sub").mkdir()
    r = env.run("start", "1", "--", "stub-agent", cwd=env.repo / "sub", WORKERS_DIR="../../elsewhere")
    assert r.returncode == 0, r.stderr
    assert (env.tmp / "elsewhere/worker-1").is_dir()
