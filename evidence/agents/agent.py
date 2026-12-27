"""One counted run: which rules a setup gets, how Claude Code is called, and how its answer is read."""
import json
import math
import os
import pathlib
import re
import shlex
import time

import guard
import trees
from sandbox import QUIET

SETUPS = ("baseline", "checks", "prompt", "verifier")
TOOLS = "Bash,Read,Edit,Write"  # no web tools, no subagents, no skills
SHARE, VERIFY_SHARE, ROUNDS = 0.70, 0.15, 2  # verifier setup: builder first, then verifier, at most two rounds
STOP = re.compile(r"hit your .*limit|usage limit|credits? (required|ran out)|out of usage|credit balance|spend limit"
                  r"|authenticat|log ?in|api key|not signed in", re.I)
TASK_END = """

---
Work in the repository in the current directory. Change the source so that it does what is described above.
You may add or change tests. There is no network access. Nobody can answer questions.
"""
TOO_LONG = re.compile(r"prompt is too long|context (window|length|limit)|too many (input )?tokens", re.I)
VERDICT = {"type": "object", "properties": {"approved": {"type": "boolean"}, "problems": {"type": "string"}},
           "required": ["approved", "problems"]}


# --- rules: one source for both setups --------------------------------------------------
def rules(checks):
    return "Before you finish, all of these commands must pass:\n" + "".join(f"- `{c}`\n" for c in checks)


def claude_md(checks):
    return "# Rules\n\n" + rules(checks)


def hook_script(checks, work, home):
    """Exit 2 blocks the end of the turn and hands stderr to the agent."""
    lines = ["#!/bin/sh", f"cd {shlex.quote(str(work))} || exit 1", "out=$(mktemp)",
             f"text={shlex.quote(rules(checks))}", "fail() {",
             f"  echo blocked >> {shlex.quote(str(home))}/hook.log",
             '  { echo "This command failed: $1"; tail -c 6000 "$out"; echo; echo "$text"; } >&2', "  exit 2", "}"]
    lines += [f"( {c} ) > \"$out\" 2>&1 || fail {shlex.quote(c)}" for c in checks]
    return "\n".join([*lines, f"echo passed >> {shlex.quote(str(home))}/hook.log", ""])


def write_bench(folder, setup, checks, sandbox_bench, work, home):
    """Files for one setup, mounted read-only and outside the agent's repository."""
    folder = pathlib.Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    settings = {}
    if setup == "checks":
        script = folder / "checks.sh"
        script.write_text(hook_script(checks, work, home))
        script.chmod(0o755)
        settings = {"hooks": {"Stop": [{"hooks": [
            {"type": "command", "command": f"{sandbox_bench}/checks.sh", "timeout": 1800}]}]}}
    (folder / "settings.json").write_text(json.dumps(settings))


# --- Claude Code -------------------------------------------------------------------------
def arguments(config, usd, bench, resume=None, schema=None):
    out = ["claude", "-p", "--model", config["model"], "--effort", config["effort"], "--output-format", "json",
           "--max-budget-usd", f"{usd:.4f}", "--settings", f"{bench}/settings.json",
           "--setting-sources", "project", "--strict-mcp-config", "--permission-prompts", "none",
           "--tools", TOOLS, "--allowedTools", TOOLS, "--disallowedTools", "WebFetch,WebSearch"]
    if resume:
        out += ["--resume", resume]
    if schema:
        out += ["--json-schema", json.dumps(schema)]
    return out


def read_result(stdout):
    for line in reversed(stdout.strip().splitlines()):
        try:
            data = json.loads(line)
        except ValueError:
            continue
        if isinstance(data, dict) and data.get("type") == "result":
            return data
    return None


def classify(result, timed_out):
    """(status, stop the queue?). An API error still says subtype "success": is_error decides."""
    if timed_out:
        return "timeout", False
    if result is None:
        return "infra_error", True
    if result.get("subtype") == "error_max_budget_usd":
        return "budget_exhausted", False
    if result.get("is_error"):
        code, text = result.get("api_error_status"), str(result.get("result") or result.get("errors") or "")
        if code in (400, 413, None) and TOO_LONG.search(text):
            return "agent_error", False  # the agent filled its own context
        if result.get("terminal_reason") == "api_error" or code:
            return "infra_error", code in (401, 403, 429) or bool(STOP.search(text))
        return "agent_error", False
    return "completed", False


def count(usage):
    """All tokens, and those read from the cache."""
    keys = ("inputTokens", "outputTokens", "cacheReadInputTokens", "cacheCreationInputTokens")
    return (sum(int(u.get(k) or 0) for u in usage.values() for k in keys),
            sum(int(u.get("cacheReadInputTokens") or 0) for u in usage.values()))


def amount(value):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return 0.0
    return value if math.isfinite(value) and value > 0 else 0.0


def settle(result, timed_out, usd, before, tokens_before):
    """(status, stop?, what this call is charged). Without a believable price, that is its cap.

    A resumed call reports the whole session, so `before` and `tokens_before` are taken off.
    """
    status, stop = classify(result, timed_out)
    if result is None:
        return status, stop, usd
    usage = result.get("modelUsage") or {}
    price = max(amount(result.get("total_cost_usd")), sum(amount(u.get("costUSD")) for u in usage.values())) - before
    if price > 1e-9:
        return status, stop, price
    plain = result.get("usage") or {}
    worked = count(usage)[0] > tokens_before or (result.get("num_turns") or 0) > 1 or any(
        plain.get(k) for k in ("input_tokens", "output_tokens"))
    if worked or status == "completed":
        return "infra_error", True, usd  # work without a price: the cap would never bite
    return "infra_error", True, 0.0  # nothing happened, for example no login


class Leak(Exception):
    """The agent put the login into a file."""


class Session:
    """Calls of `claude -p`. A resumed call reports the whole session, so only the last figures count."""

    def __init__(self, sandbox, config, project, tree, run_dir, bench, secret, deadline, ledger, label):
        self.sandbox, self.config, self.project, self.tree = sandbox, config, project, tree
        self.run_dir, self.bench, self.secret, self.deadline = run_dir, bench, secret, deadline
        self.ledger, self.label = ledger, label
        self.keep = guard.Guard(os.environ.get(secret or ""))
        self.id, self.cost, self.reported, self.usage, self.unpriced = None, 0.0, 0.0, {}, False
        self.home = pathlib.Path(run_dir) / "home"
        self.home.mkdir(parents=True, exist_ok=True)

    def ask(self, prompt, usd, name, schema=None):
        s, home = self.sandbox, getattr(self.sandbox, "home", self.home)
        env = dict(QUIET, CLAUDE_CONFIG_DIR=f"{home}/.claude")
        login, secret = s.login(self.secret)
        env.update(login)
        env.update(self.config.get("env", {}))
        seconds = self.deadline - time.monotonic()
        if seconds < 5:
            return "timeout", False, {}
        command = arguments(self.config, usd, getattr(s, "bench", self.bench), self.id, schema)
        with self.ledger.call(f"{self.label}/{name}", usd) as call:
            code, out, err, late = s.run(self.project, command, self.tree, seconds, stdin=prompt, home=self.home,
                                         bench=self.bench, secret=secret, env=env, network=True)
            result = read_result(out)
            status, stop, charge = settle(result, late, usd, self.reported, count(self.usage)[0])
            call.charge(charge)
        log = pathlib.Path(self.run_dir) / f"{name}.json"
        log.write_text(self.keep.redact(out + ("\n" + err if err else "")))
        self.cost += charge
        if result:
            self.id = result.get("session_id") or self.id
            self.reported = max(self.reported, amount(result.get("total_cost_usd")))
            self.usage = result.get("modelUsage") or self.usage
        self.unpriced = self.unpriced or (charge == usd and status == "infra_error")
        if status == "completed" and not self.model_ok():
            status, stop = "infra_error", True
        return status, stop, result or {}

    def model_ok(self):
        want = self.config["model"]
        return any(want in (name, use.get("canonicalModel")) for name, use in self.usage.items())


def run_setup(sandbox, store, config, name, project, task, setup, cap, run_dir, secret, ledger):
    """Run one setup on one task. Returns the outcome and the tree the agent left."""
    run_dir = pathlib.Path(run_dir)
    checks = project["checks"]
    start = trees.start_tree(store, project, task["base"], claude_md(checks) if setup == "prompt" else None)
    tree, bench = run_dir / "tree", run_dir / "bench"
    trees.checkout(store, project, start, tree)
    home = run_dir / "home"
    deadline = time.monotonic() + config["timeout"]  # one limit for all calls of the run, hooks included
    write_bench(bench, setup, checks, getattr(sandbox, "bench", bench), getattr(sandbox, "work", tree),
                getattr(sandbox, "home", home))
    builder = Session(sandbox, config, name, tree, run_dir, bench, secret, deadline, ledger, run_dir.name)
    sessions, notes, nested = [builder], [], set()
    prompt = task["instruction"] + TASK_END
    status, stop, _ = builder.ask(prompt, cap * (SHARE if setup == "verifier" else 1), "builder")

    def left_behind():
        """What the agent made, or Leak. Nothing goes into the store before it is searched."""
        hits = builder.keep.search(tree, skip={".git", *project["links"]})
        if hits:
            raise Leak(", ".join(hits[:5]))
        for path in guard.nested_repositories(tree):  # Git would store only a pointer and lose the files
            nested.add(path)
            guard.remove(tree / path / ".git")
        return store.snapshot(tree, start)

    def spent():
        return sum(s.cost for s in sessions)

    for n in range(1, ROUNDS + 1):
        if setup != "verifier" or status != "completed":
            break
        room = min(cap * VERIFY_SHARE, cap - spent())
        if room < cap * 0.03:
            notes.append("no money left to verify")
            break
        done = left_behind()
        copy = run_dir / f"verify-{n}"
        trees.checkout(store, project, {p: e for p, e in done.items() if p not in project["links"]}, copy)
        other = Session(sandbox, config, name, copy, run_dir / f"verifier-{n}", bench, secret, deadline,
                        ledger, f"{run_dir.name}/verifier-{n}")
        sessions.append(other)
        verdict, halt, answer = other.ask(verifier_prompt(store, project, task, start, done), room, "verifier", VERDICT)
        if verdict in ("infra_error", "timeout"):
            status, stop = verdict, halt
            break
        opinion = answer.get("structured_output")
        if verdict != "completed" or not isinstance(opinion, dict):
            notes.append(f"verifier gave no verdict ({verdict})")
            break
        if opinion.get("approved"):
            notes.append(f"approved in round {n}")
            break
        room = cap - spent()
        if room < cap * 0.03:
            notes.append("no money left to fix")
            break
        status, stop, _ = builder.ask("A reviewer who only saw the task and your diff found problems. Fix what is right "
                                      "about them.\n\n" + str(opinion.get("problems"))[:8000], room, f"builder-{n + 1}")
    end = left_behind()
    if nested:
        notes.append(f"the agent made a Git repository in {', '.join(sorted(nested))}; its files are kept as plain files")
    cost = spent()
    if status != "infra_error" and cost > cap:
        status = "budget_exhausted"  # the same rule for every setup
    if any(s.unpriced for s in sessions):
        notes.append("a call without a price, charged at its cap")
    lines = (guard.read(home / "hook.log") or "").split()
    if lines:
        notes.append(f"stop hook blocked {lines.count('blocked')}, passed {lines.count('passed')}")
    total, cached = map(sum, zip(*(count(s.usage) for s in sessions)))
    return {"status": status, "stop": stop, "cost_usd": round(cost, 6), "tokens": total, "tokens_cached": cached,
            "notes": "; ".join(notes)}, start, end


def tidy(run_dir, keep):
    """After a run: keep redacted transcripts, delete the container's home and the working copies."""
    run_dir = pathlib.Path(run_dir)
    homes = [run_dir / "home", *sorted(run_dir.glob("verifier-*/home"))]
    n = 0
    for home in filter(pathlib.Path.is_dir, homes):
        for path in list(guard.walk(home)):
            text = guard.read(path) if path.suffix == ".jsonl" and "projects" in path.parts else None
            if text:
                n += 1
                (run_dir / f"transcript-{home.parent.name if home.parent != run_dir else 'builder'}-{n}.jsonl").write_text(
                    keep.redact(text))
    for path in [*homes, run_dir / "tree", *run_dir.glob("verify-*"), run_dir / "bench"]:
        guard.remove(path)


def verifier_prompt(store, project, task, start, done):
    files = trees.changed(project, start, done)
    return ("You review a change that someone else made. You did not see how they worked. The change is already applied "
            "in the current directory; what you do here is thrown away. Check it against the task: read the code and "
            "run what you need. Approve only if it does what the task asks and breaks nothing.\n\n"
            f"# Task\n\n{task['instruction']}\n\n# Changed files\n\n" + "\n".join(files) +
            "\n\n# Diff\n\n```diff\n" + diff(store, start, done, files)[:60000] + "\n```\n")


def diff(store, before, after, files):
    out = []
    for path in files:
        a, b = (t.get(path, (None, None))[1] for t in (before, after))
        empty = store.blob("")
        out.append(f"--- {path if a else '/dev/null'}\n+++ {path if b else '/dev/null'}\n" +
                   "".join(store.git("diff", "--no-ext-diff", "--no-textconv", a or empty, b or empty,
                                     text=False).decode("utf-8", "replace").partition("@@")[1:]))
    return "\n".join(out)
