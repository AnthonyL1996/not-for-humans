"""workers.sh with the real worktree-db and a private Postgres 16 server.

  WORKTREE_DB_BIN=/path/to/worktree-db pytest -rs tests/test_integration.py

Skipped, with the reason, when WORKTREE_DB_BIN or the server binaries are missing.
It starts its own server on TEST_PGPORT (default 5621) and stops it afterwards.
"""
import os
import pathlib
import shutil
import subprocess
import tempfile

import pytest

from test_workers import Env, kill_leftovers

TOOL = os.environ.get("WORKTREE_DB_BIN")
BIN = pathlib.Path(os.environ.get("PG_BINDIR", "/usr/lib/postgresql/16/bin"))
PORT = os.environ.get("TEST_PGPORT", "5621")

MISSING = [reason for reason, bad in (
    ("WORKTREE_DB_BIN is not set", not TOOL),
    (f"no Postgres server binaries in {BIN}", not (BIN / "initdb").exists())) if bad]


def test_integration_is_not_skipped_where_it_is_required():
    assert not (MISSING and os.environ.get("REQUIRE_INTEGRATION")), MISSING


needs_server = pytest.mark.skipif(bool(MISSING), reason="; ".join(MISSING))


@pytest.fixture(scope="module")
def server():
    base = pathlib.Path(tempfile.mkdtemp(prefix="workers-pg.", dir="/tmp"))
    prefix = []
    if os.getuid() == 0:  # Postgres refuses to run as root
        shutil.chown(base, "postgres")
        prefix = ["runuser", "-u", "postgres", "--"]

    def pg(*args, check=True):
        return subprocess.run([*prefix, str(BIN / args[0]), *args[1:]], cwd=base, check=check,
                              stdout=subprocess.DEVNULL)

    try:
        pg("initdb", "-D", f"{base}/data", "-U", "postgres", "-A", "trust", "--no-sync")
        pg("pg_ctl", "-D", f"{base}/data", "-l", f"{base}/log", "-w", "-o",
           f"-p {PORT} -c listen_addresses=127.0.0.1 -c unix_socket_directories={base} -c fsync=off", "start")
        for statement in ("CREATE ROLE agent LOGIN CREATEDB", "CREATE DATABASE app_template OWNER agent"):
            pg("psql", "-h", "127.0.0.1", "-p", PORT, "-U", "postgres", "-qc", statement)
        yield
    finally:
        pg("pg_ctl", "-D", f"{base}/data", "-m", "immediate", "-w", "stop", check=False)
        shutil.rmtree(base)


@pytest.fixture
def env(tmp_path, server):
    e = Env(tmp_path)
    tool = e.tmp / "bin/worktree-db"
    shutil.copy(TOOL, tool)
    tool.chmod(0o755)
    (e.repo / ".git/hooks/post-checkout").unlink()
    e.env |= {"PATH": f"{e.env['PATH']}:{BIN}", "PGHOST": "127.0.0.1", "PGPORT": PORT, "PGUSER": "agent"}
    subprocess.run([tool, "install"], cwd=e.repo, env=e.env, check=True, capture_output=True)
    yield e
    kill_leftovers(e)
    for name in databases(e):
        subprocess.run([BIN / "dropdb", "-f", name], env=e.env, check=True)


def databases(env):
    out = subprocess.run([BIN / "psql", "-Atd", "postgres", "-c",
                          "SELECT datname FROM pg_database WHERE datname LIKE 'wt\\_%' ORDER BY 1"],
                         env=env.env, check=True, capture_output=True, text=True).stdout
    return out.split()


@needs_server
def test_each_worker_gets_its_own_database_and_clean_drops_them(env):
    r = env.start(3)
    assert r.returncode == 0, r.stderr
    urls = {(env.trees / f"worker-{i}/.env.localdb").read_text() for i in (1, 2, 3)}
    assert len(urls) == 3 and len(databases(env)) == 3
    r = env.run("stop", "--clean")
    assert r.returncode == 0, r.stderr
    assert databases(env) == [] and not list(env.trees.glob("*"))


@needs_server
def test_no_worker_starts_when_the_server_is_unreachable(env):
    r = env.start(2, PGPORT="1")
    assert r.returncode != 0 and env.agents() == [] and databases(env) == []


@needs_server
def test_locked_worktree_keeps_its_database(env):
    assert env.start(1).returncode == 0
    env.git("worktree", "lock", str(env.trees / "worker-1"))
    assert env.run("stop", "--clean").returncode != 0
    assert len(databases(env)) == 1


@needs_server
@pytest.mark.parametrize("then", ["resume", "clean"])
def test_recovery_after_the_database_was_cleaned_by_hand(env, then):
    assert env.start(1).returncode == 0
    env.run("stop")
    clean = [env.tmp / "bin/worktree-db", "clean", env.trees / "worker-1"]
    subprocess.run(clean, cwd=env.repo, env=env.env, check=True)
    assert subprocess.run(clean, cwd=env.repo, env=env.env).returncode == 3
    r = env.start(1, "--resume") if then == "resume" else env.run("stop", "--clean")
    assert r.returncode == 0, r.stderr
    assert len(databases(env)) == (1 if then == "resume" else 0)


@needs_server
def test_clean_after_the_worktree_files_were_deleted(env):
    assert env.start(1).returncode == 0
    env.run("stop")
    shutil.rmtree(env.trees / "worker-1")
    r = env.run("stop", "--clean")
    assert r.returncode == 0, r.stderr
    assert databases(env) == [] and env.start(1).returncode == 0


@needs_server
def test_isolation_benchmark_runs_one_round(env, tmp_path):
    """The published benchmark still works. One round is too little to compare with the result."""
    import sys
    bench = pathlib.Path(__file__).resolve().parent.parent / "evidence/isolation/bench"
    e = env.env | {"WORKTREE_DB_BIN": str(env.tmp / "bin/worktree-db")}
    psql = [BIN / "psql", "-qd", "app_template", "-v", "ON_ERROR_STOP=1"]
    subprocess.run([*psql, "-f", bench / "template.sql"], env=e, check=True)
    try:
        r = subprocess.run([sys.executable, bench / "run.py", "1", tmp_path / "out.csv"], env=e,
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        rows = [line.split(",") for line in (tmp_path / "out.csv").read_text().splitlines()[1:]]
        assert len(rows) == 36
        assert not [x for x in rows if x[1] != "shared_parallel" and x[5] != "0"], rows
    finally:
        subprocess.run([*psql, "-c", "DROP TABLE orders"], env=e, check=True)
        subprocess.run([BIN / "dropdb", "--if-exists", "bench_shared"], env=e, check=True)
