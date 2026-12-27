"""Run the benchmark. Usage: run.py ROUNDS OUT.csv
Needs PGHOST, PGPORT, PGUSER (non-superuser owner of app_template, see template.sql), psycopg, and
worktree-db on PATH or in WORKTREE_DB_BIN. The counted run used worktree-db commit 6e7b2a1."""
import csv, os, pathlib, random, shutil, subprocess, sys, tempfile, time
here = pathlib.Path(__file__).resolve().parent
rounds, out = int(sys.argv[1]), sys.argv[2]
tool = os.environ.get("WORKTREE_DB_BIN") or shutil.which("worktree-db") or sys.exit("worktree-db not found")
E = os.environ
def sh(*a, cwd=None, ok=True):
    r = subprocess.run(a, cwd=cwd, capture_output=True, text=True)
    if ok and r.returncode: raise SystemExit(f"{a}: {r.stderr}")
    return r
def start(role, url): return subprocess.Popen([sys.executable, str(here / "worker.py"), str(role), url], stdout=subprocess.PIPE, text=True)
def reset(): sh("dropdb", "--if-exists", "--force", "bench_shared"); sh("createdb", "-T", "app_template", "bench_shared")
shared = f"postgresql://{E['PGUSER']}@{E['PGHOST']}:{E['PGPORT']}/bench_shared"
plan = [(n, s, r) for n in (2, 4, 6) for s in ("shared_parallel", "shared_reset_serial", "isolated_parallel") for r in range(rounds)]
random.Random(20261227).shuffle(plan)
with open(out, "w", newline="") as f, tempfile.TemporaryDirectory() as tmp:
    w = csv.writer(f); w.writerow("workers setup round role exit_code wrong message round_seconds clean_seconds".split())
    repo = pathlib.Path(tmp) / "repo"; sh("git", "init", "-q", str(repo))
    sh("git", "-c", "user.name=b", "-c", "user.email=b@b", "commit", "-q", "--allow-empty", "-m", "i", cwd=repo)
    for n, setup, r in plan:
        roles = range(1, n + 1); trees = [pathlib.Path(tmp) / f"w{i}" for i in roles]; clean = 0.0
        if setup == "isolated_parallel":
            for t in trees: sh("git", "worktree", "add", "-q", "--detach", str(t), cwd=repo)
        t0 = time.monotonic()
        if setup == "shared_reset_serial":
            res = []
            for i in roles:
                reset(); p = start(i, shared); m = p.communicate()[0]; res.append((i, p.returncode, m))
        else:
            if setup == "shared_parallel": reset(); urls = [shared] * n
            else:
                ps = [subprocess.Popen([tool, "create", str(t)], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True) for t in trees]
                for p in ps:
                    err = p.communicate()[1]
                    if p.returncode: raise SystemExit(f"create failed: {err}")
                urls = [(t / ".env.localdb").read_text().strip().split("=", 1)[1].strip("'\"") for t in trees]
            ps = [start(i, u) for i, u in zip(roles, urls)]
            res = [(i, None, p.communicate()[0], p) for i, p in zip(roles, ps)]
            res = [(i, p.returncode, m) for i, _, m, p in res]
        took = time.monotonic() - t0
        if setup == "isolated_parallel":
            t1 = time.monotonic()
            for t in trees: sh(tool, "clean", str(t), cwd=repo); sh("git", "worktree", "remove", "--force", str(t), cwd=repo)
            clean = time.monotonic() - t1
        for i, code, m in res:
            wrong = int((code == 0) if i == 5 else (code != 0))
            w.writerow([n, setup, r, i, code, wrong, m.strip(), f"{took:.3f}", f"{clean:.3f}"])
        f.flush()
