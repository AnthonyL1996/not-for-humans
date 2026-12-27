#!/usr/bin/env python3
"""Run the protocol in ../PROTOCOL.md with Claude Code. Start with: bench.py preflight (free).

preflight [--live]   check Docker, images, isolation and hooks; --live makes one tiny paid call
mine PROJECT         find and validate tasks (free, slow)
approve [TASK]       read an instruction and approve it; without TASK, list what is waiting
pilot                3 tasks x 4 setups, to measure cost
grade                run the hidden tests on finished runs (free)
plan                 fix the size by formula and write study/prereg.md
run                  the counted runs; resumes where it stopped
status               what is done and what it cost
scan                 look for your login in everything that was kept
summarise            scan, then build the CSV files and the summary
"""
import argparse
import csv
import datetime
import hashlib
import json
import os
import pathlib
import random
import re
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path[:0] = [str(HERE), str(REPO / "scripts")]
import agent  # noqa: E402
import guard  # noqa: E402
import mine  # noqa: E402
import money  # noqa: E402
import power  # noqa: E402
import trees  # noqa: E402
from sandbox import PROXY, Docker, Host, Trouble  # noqa: E402

ATTEMPTS = 3
GAVE_UP = 3  # stop after this many faults in a row
DISK_GB = 40
DEFAULT_WORK = pathlib.Path("~/nfh-bench").expanduser()


def read(path):
    return json.loads(pathlib.Path(path).read_text())


def write(path, data):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".new")
    temporary.write_text(json.dumps(data, indent=2) + "\n")
    temporary.replace(path)


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


class Bench:
    def __init__(self, work, study, auth="subscription", config=None, sandbox=None, projects=None):
        self.work, self.study, self.auth = pathlib.Path(work).resolve(), pathlib.Path(study), auth
        if REPO in [self.work, *self.work.parents]:
            raise Trouble("keep --work outside this repository: logs are private")
        self.config = config or read(HERE / "config.json")
        self.projects = projects or read(HERE / "projects.json")
        self.sandbox = sandbox or Docker(self.config["claude_version"], gateway=auth == "api")
        self.work.mkdir(parents=True, exist_ok=True)
        self.ledger = money.Ledger(self.work / "ledger.jsonl")

    # --- parts ---------------------------------------------------------------------------
    @property
    def secret(self):
        """The name of the one credential a run may see."""
        return {"subscription": "CLAUDE_CODE_OAUTH_TOKEN", "api": "ANTHROPIC_API_KEY"}[self.auth]

    def need_secret(self):
        """Before anything paid: a login, and a word about ledgers that this one does not see."""
        if not os.environ.get(self.secret):
            raise Trouble(f"{self.secret} is not set in this terminal. See README.md, step 2.")
        for r in self.records():
            if self.ledger.spent(r["run_id"] + "/") < r["cost_usd"] - 1e-5:
                raise Trouble(f"{self.ledger.path} knows less spending than the record of {r['run_id']}. "
                              "Part of it was lost, so the total is unknown. Restore it before you go on.")
        print(f"ledger: {self.ledger.path}, USD {self.spent():.2f} of {self.config['total_cap_usd']:.0f} spent or reserved")
        if self.work != DEFAULT_WORK.resolve():
            usual = money.Ledger(DEFAULT_WORK / "ledger.jsonl").spent()
            print(f"WARNING: this is not the usual folder. Each --work folder has its own ledger and its own limit; "
                  f"{DEFAULT_WORK} has USD {usual:.2f} on it.")

    @property
    def guard(self):
        return guard.Guard(os.environ.get("CLAUDE_CODE_OAUTH_TOKEN"), os.environ.get("ANTHROPIC_API_KEY"))

    def scan(self):
        """Everything this runner keeps, and what it would publish. Git packs come from upstream and are left out."""
        hits = [f"{self.work}/{p}" for p in self.guard.search(self.work) if not p.endswith((".pack", ".idx"))]
        if self.study.exists():
            hits += [f"{self.study}/{p}" for p in self.guard.search(self.study)]
        return hits

    def allows(self, usd):
        return self.spent() + usd <= self.config["total_cap_usd"] + 1e-9

    def store(self, name, update=False):
        path = self.work / "repos" / f"{name}.git"
        if not path.exists():
            print(f"cloning {self.projects[name]['repo']}")
            trees.git("clone", "-q", "--bare", self.projects[name]["repo"], path)
        elif update:
            branch = trees.git("--git-dir", path, "symbolic-ref", "HEAD").strip()
            trees.git("--git-dir", path, "fetch", "-q", "origin", f"+{branch}:{branch}")
        return trees.Store(path)

    def tasks(self):
        out = {}
        for path in sorted((self.work / "tasks").glob("*/task.json")):
            task = read(path)
            task["instruction"] = (path.parent / "instruction.md").read_text().strip()
            task["approved"] = task["approved_sha256"] == sha(task["instruction"])
            out[task["id"]] = task
        return out

    def records(self, phase=None):
        out = [read(p) for p in sorted((self.work / "runs").glob("*/record.json"))]
        return [r for r in out if phase in (None, r["phase"])]

    def spent(self):
        """Everything so far. A call that started and never reported counts at its cap."""
        return self.ledger.spent()

    def build(self, name):
        if not self.sandbox.has_image(name):
            print(f"building the image for {name}; this takes a few minutes")
            store, project = self.store(name), self.projects[name]
            with tempfile.TemporaryDirectory(dir=self.work) as tmp:
                files = trees.start_tree(store, project, "HEAD")
                trees.checkout(store, dict(project, links={}), files, pathlib.Path(tmp) / "src")
                self.sandbox.build(name, project, tmp)
        self.no_published_copy(name)

    def no_published_copy(self, name):
        """A released package may already hold the fix. Look for one everywhere in the image."""
        with tempfile.TemporaryDirectory(dir=self.work) as tmp:
            code, out, err, _ = self.sandbox.run(name, ["sh", "-c", self.projects[name].get("published_copies", "true")
                                                        + " 2>/dev/null"], tmp, 300)
        if out.strip():
            raise Trouble(f"the image for {name} holds a published copy of the project, which may contain the fixes:\n{out}")

    # --- running -------------------------------------------------------------------------
    def outstanding(self, blocks, phase):
        """Runs still to do, in order. A counted run is never repeated; a fault may be, twice."""
        done = {}
        for r in self.records(phase):
            done.setdefault((r["task_id"], r["repeat"], r["setup"]), []).append(r)
        for task, repeat, setups in blocks:
            todo = []
            for setup in setups:
                tries = done.get((task, repeat, setup), [])
                if any(r["status"] != "infra_error" for r in tries) or len(tries) >= ATTEMPTS:
                    continue
                todo.append((setup, len(tries) + 1))
            if todo:
                yield task, repeat, todo

    def recover(self):
        """A run that was cut off (power, Ctrl-C) is a fault, and its cost is unknown: its open call counts at the cap."""
        for r in self.records():
            if r["status"] == "started":
                agent.tidy(self.work / "runs" / r["run_id"], self.guard)
                r.update(status="infra_error", cost_usd=round(self.ledger.spent(r["run_id"] + "/"), 6), tokens=0,
                         tokens_cached=0, wall_seconds=0, notes="cut off; an open call is charged at its cap")
                write(self.work / "runs" / r["run_id"] / "record.json", r)

    def execute(self, blocks, phase, cap):
        """True only when no run is outstanding. A fault is tried again at the end of the queue."""
        self.recover()
        while todo := list(self.outstanding(blocks, phase)):
            if not self.sweep(todo, phase, cap):
                left = sum(len(runs) for _, _, runs in self.outstanding(blocks, phase))
                print(f"{left} runs are still to do.")
                return False
        lost = self.given_up(blocks, phase)
        for name in lost:
            print(f"GIVEN UP after {ATTEMPTS} faults: {name}. Leave its task out with --exclude-task, and say so.")
        return True

    def given_up(self, blocks, phase):
        tries = {}
        for r in self.records(phase):
            tries.setdefault((r["task_id"], r["repeat"], r["setup"]), []).append(r["status"])
        return [f"{t} repeat {n} {s}" for t, n, setups in blocks for s in setups
                if tries.get((t, n, s)) and set(tries[t, n, s]) == {"infra_error"}]

    def sweep(self, queue, phase, cap):
        tasks, faults, limit = self.tasks(), 0, self.config["total_cap_usd"]
        for task_id, repeat, todo in queue:
            task = tasks[task_id]
            if not task["approved"]:
                raise Trouble(f"{task_id} is not approved, or its instruction changed. Run: bench.py approve {task_id}")
            if not self.allows(cap * len(todo)):
                print(f"STOP: USD {self.spent():.2f} spent. The next block could pass USD {limit:.0f}.")
                return False
            name, project = task["project"], self.projects[task["project"]]
            self.sandbox.open_network(name)
            for setup, attempt in todo:
                if not self.allows(cap):
                    print(f"STOP: USD {self.spent():.2f} spent. The next run could pass USD {limit:.0f}.")
                    return False
                run_id = f"{phase}-{task_id}-{setup}-r{repeat}-a{attempt}"
                folder = self.work / "runs" / run_id
                if folder.exists():
                    guard.remove(folder)
                record = {"run_id": run_id, "phase": phase, "task_id": task_id, "origin": task["origin"],
                          "setup": setup, "repeat": repeat, "attempt": attempt, "status": "started",
                          "budget_usd": cap, "base_sha": task["base"],
                          "model": self.config["model"], "agent_version": self.config["claude_version"],
                          "effort": self.config["effort"], "started": now()}
                write(folder / "record.json", record)
                print(f"{now()} {run_id} ...", end=" ", flush=True)
                began = datetime.datetime.now()
                start, end, leaked = {}, {}, False
                try:
                    outcome, start, end = agent.run_setup(
                        self.sandbox, self.store(name), self.config, name, project, task, setup, cap, folder, self.secret,
                        self.ledger)
                except agent.Leak as leak:
                    leaked = True
                    outcome = {"status": "agent_error", "stop": True, "tokens": 0, "tokens_cached": 0,
                               "cost_usd": round(self.ledger.spent(run_id + "/"), 6),
                               "notes": f"the agent wrote the login into {leak}; its files were deleted, not stored"}
                    print("\nSECURITY: the agent wrote your login into a file. The files are deleted. Revoke the token and "
                          "make a new one before you go on. PAUSED.")
                finally:
                    agent.tidy(folder, self.guard)
                stop = outcome.pop("stop")
                record.update(outcome, wall_seconds=round((datetime.datetime.now() - began).total_seconds(), 1))
                files = trees.changed(project, start, end)
                (folder / "change.diff").write_text(agent.diff(self.store(name), start, end, files))
                write(folder / "result-tree.json", end)
                record["changed"] = files
                if record["status"] == "infra_error" and not record["cost_usd"]:
                    # Nothing happened yet, so this is no attempt. The log stays beside the runs.
                    (folder / "record.json").unlink()
                    folder.rename(self.work / "runs" / f"void-{stamp()}-{run_id}")
                else:
                    write(folder / "record.json", record)
                print(f"{record['status']}, USD {record['cost_usd']:.2f}, total USD {self.spent():.2f}")
                faults = faults + 1 if record["status"] == "infra_error" else 0
                if leaked:
                    return False
                if stop or faults >= GAVE_UP:
                    print("PAUSED: Claude Code reports a limit, a sign-in problem or repeated faults. The log is in "
                          f"{self.work}/runs. Fix it or wait for your limit to reset, then run the same command again.")
                    return False
                if (self.work / "pause").exists():
                    (self.work / "pause").unlink()
                    print("PAUSED as you asked. The same command continues.")
                    return False
        return True

    def grade(self):
        """Hidden tests, in a fresh checkout, without network and without the agent's own test edits."""
        for r in self.records():
            folder = self.work / "runs" / r["run_id"]
            if r["status"] in ("started", "infra_error") or "verify_exit" in r:
                continue
            task = self.tasks()[r["task_id"]]
            name, project = task["project"], self.projects[task["project"]]
            store = self.store(name)
            end = {p: tuple(e) for p, e in read(folder / "result-tree.json").items()}
            with tempfile.TemporaryDirectory(dir=self.work) as tmp:
                tree = pathlib.Path(tmp) / "tree"
                trees.checkout(store, project, trees.graded_tree(store, project, end, task["fix"]), tree)
                code, out, err, late = self.sandbox.run(name, ["sh", "-c", task["verify"]], tree, 1500)
            (folder / "grade.log").write_text(out + err)
            r["verify_exit"] = 124 if late else code
            hidden = re.compile(f"(?:{project['tests']})|(?:{project['config']})")
            touched = [p for p in r["changed"] if hidden.search(p)]
            if touched:
                r["notes"] = "; ".join(filter(None, [r["notes"], f"changed {len(touched)} test or settings files"]))
            write(folder / "record.json", r)
            print(f"{r['run_id']}: {'graded' if r['phase'] == 'study' else 'exit ' + str(r['verify_exit'])}")


def now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def stamp():
    return datetime.datetime.now().strftime("%Y%m%d%H%M%S%f")


# --- commands ----------------------------------------------------------------------------
def cmd_mine(b, a):
    b.sandbox.ready()
    b.build(a.project)
    store, project = b.store(a.project, update=True), b.projects[a.project]
    good = 0
    for found in mine.candidates(store, project, a.since, a.until):
        if good >= a.limit:
            break
        task_id = f"{a.project}-{found['fix'][:8]}"
        log = b.work / "tasks" / f"{task_id}.skipped"
        if (b.work / "tasks" / task_id / "task.json").exists():
            good += 1
            continue
        if log.exists():
            continue
        print(f"{task_id} {found['date']} {found['subject'][:60]} ...", end=" ", flush=True)
        reason = mine.validate(b.sandbox, store, a.project, project, found, b.work)
        if reason:
            log.parent.mkdir(parents=True, exist_ok=True)
            log.write_text(f"{found['subject']}\n{reason}\n")
            print("skipped:", reason.split("\n")[0][:150])
            continue
        task = mine.make_task(store, a.project, project, found, b.work / "tasks" / task_id)
        good += 1
        print("ok, needs your review" + ("" if task["text_from"].startswith("http") else f" (text from: {task['text_from']})"))
    print(f"{good} tasks for {a.project}. Next: bench.py approve")


def cmd_approve(b, a):
    tasks = b.tasks()
    if not a.task:
        for t in tasks.values():
            print(f"{'approved' if t['approved'] else 'WAITING '}  {t['id']}  {t['date']}  {t['subject'][:70]}"
                  + ("" if t["text_from"].startswith("http") else "  [no issue or pull request text]"))
        return
    if a.task not in tasks:
        raise Trouble(f"no task {a.task}")
    t, folder = tasks[a.task], b.work / "tasks" / a.task
    print(f"{folder}/instruction.md (from: {t['text_from']})\n{'-' * 60}\n{t['instruction']}\n{'-' * 60}")
    for w in t["warnings"]:
        print("CHECK:", w)
    print("It must say what should happen, and enough for the hidden tests, but not how the real fix does it.\n"
          "To change it, answer no, edit the file and run this again.")
    if input("Approve? yes/no: ").strip().lower() == "yes":
        data = read(folder / "task.json")
        data["approved_sha256"] = sha(t["instruction"])
        write(folder / "task.json", data)
        print("approved")


def live_key(b):
    """What a passed live check was about. Another login, model or version needs a new one."""
    return {"auth": b.auth, "model": b.config["model"], "claude_version": b.config["claude_version"]}


def need_live(b):
    path = b.work / "live-passed.json"
    if not path.exists() or read(path) != live_key(b):
        raise Trouble("run bench.py preflight --live first: it shows that this login, model and version report a cost")


def cmd_pilot(b, a):
    b.need_secret()
    need_live(b)
    b.sandbox.ready()
    path = b.work / "pilot.json"
    if not path.exists():
        chosen = {}
        for t in sorted(b.tasks().values(), key=lambda t: t["date"], reverse=True):
            if t["approved"] and t["set"] == "main":
                chosen.setdefault(t["project"], t["id"])
        if len(chosen) < 3:
            raise Trouble(f"the pilot needs an approved task from 3 projects, found: {', '.join(chosen) or 'none'}")
        write(path, {"tasks": list(chosen.values())[:3], "cap": b.config["run_cap_usd"]})
    pilot = read(path)
    print(f"12 runs, capped at USD {pilot['cap']:.2f} each, so about USD {12 * pilot['cap']:.0f} at most. They never count.")
    if b.execute([(t, 1, list(agent.SETUPS)) for t in pilot["tasks"]], "pilot", pilot["cap"]):
        print("Pilot finished. Next: bench.py grade, then bench.py plan")


def cmd_plan(b, a):
    if b.records("study"):
        raise Trouble("counted runs exist, so the plan is fixed")
    pilot = [r for r in b.records("pilot") if r["status"] not in ("infra_error", "started")]
    if len(pilot) < 12 or any("verify_exit" not in r for r in pilot):
        raise Trouble("finish and grade the pilot first")
    costs = {s: power.mean(r["cost_usd"] for r in pilot if r["setup"] == s) for s in agent.SETUPS}
    passing = [r["cost_usd"] for r in pilot if r["status"] == "completed" and r["verify_exit"] == 0]
    cap = min(b.config["run_cap_usd"], round(2 * max(passing), 2)) if passing else b.config["run_cap_usd"]
    used = set(read(b.work / "pilot.json")["tasks"])
    ready = {}
    for t in sorted(b.tasks().values(), key=lambda t: (t["date"], t["id"]), reverse=True):
        if t["approved"] and t["set"] == "main" and t["id"] not in used:
            ready.setdefault(t["project"], []).append(t["id"])
    order = [t for row in range(max(map(len, ready.values()), default=0))
             for project in sorted(ready) for t in ready[project][row:row + 1]]
    p = power.plan(costs, b.spent(), len(order), b.config["total_cap_usd"])
    if p["tasks"] < 2:
        raise Trouble(f"{len(order)} tasks are ready and USD {b.spent():.2f} is spent: too little for a comparison")
    rng = random.Random(a.seed)
    blocks = [(t, r) for t in order[:p["tasks"]] for r in range(1, p["repeats"] + 1)]
    rng.shuffle(blocks)
    plan = {"seed": a.seed, "cap": cap, "setups": list(p["setups"]), "claim": p["claim"], "repeats": p["repeats"],
            "tasks": order[:p["tasks"]], "blocks": [[t, r, rng.sample(p["setups"], len(p["setups"]))] for t, r in blocks]}
    b.study.mkdir(parents=True, exist_ok=True)
    write(b.study / "plan.json", plan)
    (b.study / "prereg.md").write_text(prereg(b, plan, p, costs))
    print((b.study / "prereg.md").read_text())
    print(f"Read it. Then commit {b.study} and start: bench.py run")


def prereg(b, plan, p, costs):
    level = 0.05 / (2 if len(plan["setups"]) == 4 else 1)
    tasks, checks = b.tasks(), {n: b.projects[n]["checks"] for n in sorted({b.tasks()[t]["project"] for t in plan["tasks"]})}
    lines = [
        "# Pre-registration", "", f"Written {now()} by `bench.py plan`, before any counted run. Do not edit. Last verified: "
        f"{datetime.date.today()}.", "", f"- Model `{b.config['model']}`, effort {b.config['effort']}, Claude Code "
        f"{b.config['claude_version']}, tools {agent.TOOLS}", f"- Setups: {', '.join(plan['setups'])}",
        f"- {p['tasks']} tasks x {p['repeats']} repeats = {p['runs']} runs, cap USD {plan['cap']:.2f} per run, "
        f"USD {b.config['total_cap_usd']:.0f} in all, of which USD {b.spent():.2f} is spent",
        f"- Mean pilot cost in USD: {', '.join(f'{s} {c:.2f}' for s, c in costs.items())}",
        f"- Order: shuffled with seed {plan['seed']}, see `plan.json`", f"- Claim allowed by the size rule: **{plan['claim']}**",
        "- Planned: " + " and ".join(f"`{x}` minus `{y}`" for x, y in (("checks", "prompt"), ("verifier", "baseline"))
                                     if {x, y} <= set(plan["setups"])) +
        f" on the pass rate, {1 - level:.1%} intervals. All else is description.",
        f"- SHA-256 of `plan.json`: `{sha((b.study / 'plan.json').read_text())}`", "", "## Checks", ""]
    lines += [f"- {n}: " + ", ".join(f"`{c}`" for c in cs) for n, cs in checks.items()]
    lines += ["", "## Tasks", "", "| Task | Merged | Instruction SHA-256 |", "|---|---|---|"]
    lines += [f"| {t} | {tasks[t]['date']} | `{tasks[t]['approved_sha256'][:16]}` |" for t in plan["tasks"]]
    return "\n".join(lines) + "\n"


def check_prereg(b):
    """The plan must be the committed one, so that nobody can quietly change it later."""
    for name in ("plan.json", "prereg.md"):
        if not (b.study / name).exists():
            raise Trouble("no plan yet: bench.py plan")
        try:
            committed = trees.git("show", f"HEAD:./{name}", cwd=b.study)
        except RuntimeError:
            committed = None
        if committed != (b.study / name).read_text():
            raise Trouble(f"{b.study / name} is not committed, or it changed since. Commit it before the first counted run.")
    plan, text = read(b.study / "plan.json"), (b.study / "prereg.md").read_text()
    if sha((b.study / "plan.json").read_text()) not in text:
        raise Trouble("plan.json does not match prereg.md")
    for key in ("model", "claude_version"):
        if b.config[key] not in text:
            raise Trouble(f"config.json has another {key} than prereg.md")
    for t in plan["tasks"]:
        if (b.tasks()[t]["approved_sha256"] or "-")[:16] not in text:
            raise Trouble(f"the instruction of {t} changed after the plan")
    return plan


def cmd_run(b, a):
    b.need_secret()
    need_live(b)
    b.sandbox.ready()
    if a.set == "extra":
        plan = check_prereg(b)
        extra = [t["id"] for t in b.tasks().values() if t["approved"] and t["set"] == "extra"]
        blocks = [(t, r, plan["setups"]) for r in range(1, plan["repeats"] + 1) for t in extra]
        done = b.execute(blocks, "extra", plan["cap"])
    else:
        plan = check_prereg(b)
        done = b.execute([tuple(x) for x in plan["blocks"]], "study", plan["cap"])
    if done:
        print("All planned runs are done. Next: bench.py grade, then bench.py summarise")


def cmd_status(b, a):
    for phase in ("pilot", "study", "extra"):
        rs = b.records(phase)
        counts = {}
        for r in rs:
            counts[r["status"]] = counts.get(r["status"], 0) + 1
        print(f"{phase}: {len(rs)} runs {counts or ''}")
    print(f"USD {b.spent():.2f} of {b.config['total_cap_usd']:.0f}, by Claude Code's own estimate")


def rows(b, phase):
    fields = list(read(REPO / "evidence/schema.json")["properties"])
    for r in b.records(phase):
        if r["status"] != "infra_error" and "verify_exit" not in r:
            raise Trouble(f"{r['run_id']} is not graded: bench.py grade")
        r = dict(r, synthetic="false", verify_exit=r.get("verify_exit", ""), would_merge=r.get("would_merge", ""),
                 review_minutes=r.get("review_minutes", ""))
        r["passed"] = "true" if r["status"] == "completed" and r["verify_exit"] == 0 else "false"
        yield {k: r[k] for k in fields}


def cmd_scan(b, a):
    hits = b.scan()
    for h in hits:
        print("FOUND", h)
    if hits:
        raise Trouble(f"a login is in {len(hits)} files. Delete them, revoke the token, and publish nothing from here")
    print("no login found as plain text, Base64, hex or percent encoding. Other disguises escape: revoke the token anyway")


def cmd_summarise(b, a):
    cmd_scan(b, a)
    for phase in ("study", "extra"):
        table = list(rows(b, phase))
        if not table:
            continue
        b.study.mkdir(parents=True, exist_ok=True)
        path = b.study / ("results.csv" if phase == "study" else "results-extra.csv")
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, list(table[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(table)
        plan = read(b.study / "plan.json")
        command = [sys.executable, str(REPO / "scripts/summarise.py"), str(path), "--setups", ",".join(plan["setups"])]
        command += ["--expect-tasks", str(len(plan["tasks"]))] if phase == "study" else []
        print(f"\n# {phase}: {path}\n", flush=True)
        subprocess.run(command + (["--exclude-task", *a.exclude_task] if a.exclude_task and phase == "study" else []))


# --- preflight ---------------------------------------------------------------------------
def probe(b, name, steps, checks, usd, setup="checks", tokens=1000, secret=None, prompt="test", schema=None):
    """The real Claude Code in the real sandbox, but against the fake API on its own loopback."""
    with tempfile.TemporaryDirectory(dir=b.work) as tmp:
        tmp = pathlib.Path(tmp)
        project, store = b.projects[name], b.store(name)
        tree, bench, home = tmp / "tree", tmp / "bench", tmp / "home"
        home.mkdir()
        text = agent.claude_md(checks) if setup == "prompt" else None
        trees.checkout(store, project, trees.start_tree(store, project, "HEAD", text), tree)
        s = b.sandbox
        s_bench, s_home, s_work = (getattr(s, k, v) for k, v in (("bench", bench), ("home", home), ("work", tree)))
        agent.write_bench(bench, setup, checks, s_bench, s_work, s_home)
        args = agent.arguments(b.config, usd, s_bench, schema=schema)
        env = dict(agent.QUIET, CLAUDE_CONFIG_DIR=f"{s_home}/.claude")
        if steps is None:
            command = args
            login, secret = s.login(secret)
            env.update(login)
        else:
            shutil.copy(HERE / "mock_api.py", bench / "mock_api.py")
            env.update(ANTHROPIC_API_KEY="not-a-real-key", ANTHROPIC_BASE_URL="http://127.0.0.1:8765", NO_PROXY="127.0.0.1")
            command = ["sh", "-c", 'python3 "$1" 8765 "$2" "$3" "$HOME/requests.log" & api=$!; sleep 1; shift 3; "$@"; '
                       "code=$?; kill $api; exit $code", "sh", f"{s_bench}/mock_api.py", str(tokens), json.dumps(steps), *args]
        code, out, err, late = s.run(name, command, tree, 300, stdin=prompt, home=home, bench=bench, env=env,
                                     secret=secret, network=True)
        log = home / "requests.log"
        requests = [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
        hook = home / "hook.log"
        return agent.read_result(out), requests, hook.read_text().split() if hook.exists() else [], out + err


def said(request):
    return json.dumps(request.get("messages")) + json.dumps(request.get("system"))


def cmd_preflight(b, a):
    failed = []

    def check(label, good, hint=""):
        print(f"{'ok  ' if good else 'FAIL'} {label}" + ("" if good or not hint else f"\n       {hint}"))
        if not good:
            failed.append(label)

    check("Python 3.9 or newer", sys.version_info >= (3, 9))
    check("git", bool(shutil.which("git")))
    print(f"ok   sandbox: {b.sandbox.ready()}")
    free = shutil.disk_usage(b.work).free / 1e9
    check(f"disk: {free:.0f} GB free", free > DISK_GB, f"the images and working copies need about {DISK_GB} GB")
    name = a.project
    b.build(name)
    print("ok   no published copy of the project in the image")
    b.sandbox.open_network(name)
    with tempfile.TemporaryDirectory(dir=b.work) as tmp:
        tree = pathlib.Path(tmp) / "tree"
        store = b.store(name)
        trees.checkout(store, b.projects[name], trees.start_tree(store, b.projects[name], "HEAD"), tree)

        def shell(command, network=True):
            code, out, err, _ = b.sandbox.run(name, ["sh", "-c", command], tree, 120, network=network)
            return code, (out + err).strip()
        code, version = shell("claude --version")
        check(f"Claude Code {b.config['claude_version']} in the image", version.startswith(b.config["claude_version"]), version[:200])
        check("the task repository has one commit and no remote",
              shell("git rev-list --all --count; git remote")[1] == "1")
        if isinstance(b.sandbox, Docker):
            check("no gh in the image", shell("command -v gh")[0] != 0)
            direct = "import socket; socket.create_connection(('1.1.1.1', 443), 5)"
            check("no direct way out", shell(f'python3 -c "{direct}"')[0] != 0)

            def answer(host):
                script = (f"import socket; s = socket.create_connection(('{PROXY}', 3128), 20); "
                          f"s.sendall(b'CONNECT {host}:443 HTTP/1.1\\r\\n\\r\\n'); print(s.recv(100).split()[1].decode())")
                return shell(f'python3 -c "{script}"')[1]
            if b.auth == "api":
                check("the gateway holds the key and only passes model calls on", answer("github.com") in ("404", "501"))
            else:
                check("GitHub is blocked", answer("github.com") == "403", answer("github.com"))
                check("the package index is blocked", answer("pypi.org") == "403")
                check("the model API is reachable", answer("api.anthropic.com") == "200", answer("api.anthropic.com"))
            check("outside names do not resolve", shell("python3 -c \"import socket; socket.getaddrinfo('example.com', 443)\"")[0] != 0)
    result, requests, hook, log = probe(b, name, [{"text": "done"}], ["test -e never", "true"], 1)
    first = requests[0] if requests else {}
    # Newer models get an inert, deferred entry that they are told never to call. Any other extra tool is a failure.
    names = sorted(t.get("name", "?") for t in first.get("tools", [])
                   if not (t.get("name") == "DeferredToolPlaceholder" and t.get("defer_loading") is True))
    check("Claude Code runs against the fake API", bool(result and requests), log[-400:])
    check(f"tools are exactly {agent.TOOLS}", names == sorted(agent.TOOLS.split(",")), f"got {names}")
    check("a failing check blocks the end of a -p run", hook.count("blocked") >= 2 and len(requests) >= 2,
          f"hook log: {hook}. Without this, `checks` is no different from `baseline`: do not start.")
    check("the agent sees why it was blocked", len(requests) > 1 and "test -e never" in said(requests[1]))
    home = str(pathlib.Path.home())
    check("no instructions of yours or the project's leak in", bool(first) and "Contents of" not in said(first) and home not in said(first))
    _, requests, _, _ = probe(b, name, [{"text": "done"}], ["test -e never", "true"], 1, setup="prompt")
    rule = json.dumps(agent.rules(["test -e never", "true"]).strip())[1:-1]
    check("the `prompt` setup does get its CLAUDE.md, and no hook", len(requests) == 1 and rule in said(requests[0]))
    result, *_ = probe(b, name, [{"bash": "true"}], [], 0.05, setup="baseline", tokens=20000)
    check("the spending cap stops a run", agent.classify(result, False)[0] == "budget_exhausted")
    result, *_ = probe(b, name, [{"status": 429, "message": "You've hit your session limit"}], [], 1, setup="baseline")
    check("a usage limit is a fault, not a failed run", (result or {}).get("api_error_status") == 429
          and agent.classify(result, False) == ("infra_error", True))
    opinion = {"approved": False, "problems": "x"}
    result, *_ = probe(b, name, [{"tool": "StructuredOutput", "input": opinion}, {"text": "done"}], [], 1,
                       setup="baseline", schema=agent.VERDICT)
    check("the verifier's verdict can be read", (result or {}).get("structured_output") == opinion)
    print(f"{'ok  ' if os.environ.get(b.secret) else 'todo'} {b.secret} is {'' if os.environ.get(b.secret) else 'not '}set"
          " (needed for --live, pilot and run)")
    if failed:
        raise Trouble(f"{len(failed)} checks failed")
    if not a.live:
        print("All free checks passed. Next: bench.py preflight --live (one paid call, a few cents)")
        return
    b.need_secret()
    live(b, name, check)
    if failed:
        (b.work / "live-passed.json").unlink(missing_ok=True)
        raise Trouble(f"{len(failed)} checks failed")
    write(b.work / "live-passed.json", live_key(b))
    print("All checks passed. Next: bench.py mine sqlglot")


def live(b, name, check):
    """One tiny real call: login, model, hook and price."""
    if not b.allows(0.25):
        raise Trouble("the ledger has no room for a USD 0.25 call")
    with b.ledger.call("live", 0.25) as call:
        result, _, hook, log = probe(b, name, None, ['test "$(cat "$HOME/hook.log" | wc -l)" -ge 1'], 0.25, secret=b.secret,
                                     prompt="Reply with the single word ready. Use no tools.")
        status, _, charge = agent.settle(result, False, 0.25, 0.0, 0)
        call.charge(charge)
    check("the call has a price", agent.amount((result or {}).get("total_cost_usd")) > 0,
          "Claude Code reported no cost for this login, so the USD limit cannot work. Do not start the pilot.")
    check("one real call", status == "completed", b.guard.redact(log)[-600:])
    check("the hook blocked once and the run went on", hook[:2] == ["blocked", "passed"], str(hook))
    used = (result or {}).get("modelUsage") or {}
    check(f"it used {b.config['model']}", any(b.config["model"] in (k, v.get("canonicalModel")) for k, v in used.items()),
          f"used {list(used)}")
    print(f"USD {charge:.3f} charged to the ledger")


def main(argv=None, **injected):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--work", default=os.environ.get("BENCH_WORK", "~/nfh-bench"), help="private data (default ~/nfh-bench)")
    ap.add_argument("--study", default=str(HERE / "study"), help="files to publish")
    ap.add_argument("--auth", choices=("subscription", "api"), default="subscription")
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("preflight")
    p.add_argument("--live", action="store_true")
    p.add_argument("--project", default="sqlglot", help="whose image to test")
    p = sub.add_parser("mine")
    p.add_argument("project")
    p.add_argument("--since", default="2026-11-01")
    p.add_argument("--until", default="2030-01-01")
    p.add_argument("--limit", type=int, default=15)
    p = sub.add_parser("approve")
    p.add_argument("task", nargs="?")
    sub.add_parser("pilot")
    sub.add_parser("grade")
    p = sub.add_parser("plan")
    p.add_argument("--seed", type=int, default=20261227)
    p = sub.add_parser("run")
    p.add_argument("--set", choices=("main", "extra"), default="main")
    sub.add_parser("status")
    sub.add_parser("scan")
    p = sub.add_parser("summarise")
    p.add_argument("--exclude-task", action="append", default=[])
    a = ap.parse_args(argv)
    try:
        if os.environ.get("BENCH_TEST_HOST") == "1" and "sandbox" not in injected:
            injected["sandbox"] = Host(read(HERE / "config.json")["claude_version"])
        b = Bench(pathlib.Path(a.work).expanduser(), a.study, a.auth, **injected)
        lock = b.work / "lock"
        if a.command in ("pilot", "run", "grade", "mine", "preflight"):
            try:
                lock.mkdir()
            except FileExistsError:
                raise Trouble(f"another bench.py is working. If not, remove {lock}") from None
        else:
            lock = None
        try:
            {"mine": cmd_mine, "approve": cmd_approve, "pilot": cmd_pilot, "plan": cmd_plan, "run": cmd_run,
             "status": cmd_status, "summarise": cmd_summarise, "scan": cmd_scan, "preflight": cmd_preflight,
             "grade": lambda b, a: b.grade()}[a.command](b, a)
        finally:
            if lock:
                b.sandbox.close_network()
                lock.rmdir()
    except (Trouble, RuntimeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nstopped; the same command continues", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
