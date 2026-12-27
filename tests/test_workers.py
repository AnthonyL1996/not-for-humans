"""examples/parallel/workers.sh against a stub worktree-db and a stub agent.

The stub follows the documented worktree-db commands. It is not the real tool,
so these tests say nothing about Postgres or Neon.
"""
import os
import pathlib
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
    ;;
  check)
    [ "$name" != "${STUB_FAIL_CHECK:-}" ] || { echo "stub: check failed" >&2; exit 1; }
    [ -z "${STUB_SLOW_CHECK:-}" ] || sleep 1
    [ -s "$path/.env.localdb" ] && [ -e "$STUB/db-$name" ]
    ;;
  clean)
    [ -e "$STUB/db-$name" ] || { echo "stub: nothing matched" >&2; exit 1; }
    rm -f "$STUB/db-$name" "$path/.env.localdb"
    ;;
  *) exit 2 ;;
esac
"""

# Leaves a marker, starts a child and then waits, like an agent running a server.
STUB_AGENT = r"""#!/usr/bin/env bash
echo "slot=$WORKER_SLOT port=$PORT url=${DATABASE_URL:-none} cwd=$PWD" >"$STUB/agent-$WORKER_SLOT"
[ "$WORKER_SLOT" != "${STUB_AGENT_CRASH:-}" ] || exit 3
[ -z "${STUB_AGENT_QUICK:-}" ] || exit 0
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

    def run(self, *args, **extra):
        return subprocess.run([str(SCRIPT), *args], cwd=self.repo, env=self.env | extra,
                              capture_output=True, text=True, timeout=60)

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


@pytest.fixture
def env(tmp_path):
    e = Env(tmp_path)
    yield e
    for f in (e.repo / ".git/parallel-workers").glob("*/pid"):
        try:
            os.killpg(int(f.read_text()), signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass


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
    (env.stub / "db-worker-1").unlink()
    r = env.run("stop", "--clean")
    assert r.returncode != 0 and (env.trees / "worker-1").exists()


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
