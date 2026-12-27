"""One counted run: which rules a setup gets, how Claude Code is called, and how its answer is read."""
import json
import pathlib
import re
import shlex

import trees
from sandbox import QUIET

SETUPS = ("baseline", "checks", "prompt", "verifier")
TOOLS = "Bash,Read,Edit,Write"  # no web tools, no subagents, no skills
OVERSHOOT = 1.25  # --max-budget-usd stops after the call that crosses the cap, so keep room for it
SHARE, VERIFY_SHARE, ROUNDS = 0.70, 0.15, 2  # verifier setup: builder first, then verifier, at most two rounds
STOP = re.compile(r"hit your .*limit|usage limit|credits? (required|ran out)|out of usage|credit balance|spend limit"
                  r"|authenticat|log ?in|api key|not signed in", re.I)
SECRET = re.compile(r"sk-ant-[A-Za-z0-9_-]{8,}")
TASK_END = """

---
Work in the repository in the current directory. Change the source so that it does what is described above.
You may add or change tests. There is no network access. Nobody can answer questions.
"""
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
        return "infra_error", False
    if result.get("subtype") == "error_max_budget_usd":
        return "budget_exhausted", False
    if result.get("is_error"):
        code, text = result.get("api_error_status"), str(result.get("result") or result.get("errors") or "")
        if result.get("terminal_reason") == "api_error" or code:
            return "infra_error", code in (401, 403, 429) or bool(STOP.search(text))
        return "agent_error", False
    return "completed", False


class Session:
    """Calls of `claude -p`. A resumed call reports the whole session, so only the last figures count."""

    def __init__(self, sandbox, config, project, tree, run_dir, bench, secret, deadline):
        self.sandbox, self.config, self.project, self.tree = sandbox, config, project, tree
        self.run_dir, self.bench, self.secret, self.deadline = run_dir, bench, secret, deadline
        self.id, self.cost, self.usage, self.unknown = None, 0.0, {}, 0.0
        self.home = pathlib.Path(run_dir) / "home"
        self.home.mkdir(parents=True, exist_ok=True)

    def ask(self, prompt, usd, name, schema=None):
        s, home = self.sandbox, getattr(self.sandbox, "home", self.home)
        env = dict(QUIET, CLAUDE_CONFIG_DIR=f"{home}/.claude")
        env.update(self.config.get("env", {}))
        code, out, err, late = s.run(
            self.project, arguments(self.config, usd, getattr(s, "bench", self.bench), self.id, schema), self.tree,
            self.deadline, stdin=prompt, home=self.home, bench=self.bench, secret=self.secret, env=env, network=True)
        log = pathlib.Path(self.run_dir) / f"{name}.json"
        log.write_text(SECRET.sub("[redacted]", out + ("\n" + err if err else "")))
        result = read_result(out)
        status, stop = classify(result, late)
        if result:
            self.id = result.get("session_id") or self.id
            self.cost = max(self.cost, float(result.get("total_cost_usd") or 0))
            self.usage = result.get("modelUsage") or self.usage
        else:
            self.unknown += usd  # we do not know what it spent, so assume the most
        if status == "completed" and not self.model_ok():
            status, stop = "infra_error", True
        return status, stop, result or {}

    def model_ok(self):
        want = self.config["model"]
        return any(want in (name, use.get("canonicalModel")) for name, use in self.usage.items())


def tokens(sessions):
    keys = ("inputTokens", "outputTokens", "cacheReadInputTokens", "cacheCreationInputTokens")
    uses = [u for s in sessions for u in s.usage.values()]
    return sum(int(u.get(k) or 0) for u in uses for k in keys), sum(int(u.get("cacheReadInputTokens") or 0) for u in uses)


def run_setup(sandbox, store, config, name, project, task, setup, cap, run_dir, secret):
    """Run one setup on one task. Returns the outcome and the tree the agent left."""
    run_dir = pathlib.Path(run_dir)
    checks = project["checks"]
    start = trees.start_tree(store, project, task["base"], claude_md(checks) if setup == "prompt" else None)
    tree, bench = run_dir / "tree", run_dir / "bench"
    trees.checkout(store, project, start, tree)
    home = run_dir / "home"
    write_bench(bench, setup, checks, getattr(sandbox, "bench", bench), getattr(sandbox, "work", tree),
                getattr(sandbox, "home", home))
    builder = Session(sandbox, config, name, tree, run_dir, bench, secret, config["timeout"])
    sessions, notes = [builder], []
    prompt = task["instruction"] + TASK_END
    status, stop, _ = builder.ask(prompt, cap * (SHARE if setup == "verifier" else 1), "builder")

    def spent():
        return sum(s.cost + s.unknown for s in sessions)

    for n in range(1, ROUNDS + 1):
        if setup != "verifier" or status != "completed":
            break
        room = min(cap * VERIFY_SHARE, cap - spent())
        if room < cap * 0.03:
            notes.append("no money left to verify")
            break
        done = store.snapshot(tree, start)
        copy = run_dir / f"verify-{n}"
        trees.checkout(store, project, {p: e for p, e in done.items() if p not in project["links"]}, copy)
        other = Session(sandbox, config, name, copy, run_dir / f"verifier-{n}", bench, secret, config["timeout"])
        sessions.append(other)
        verdict, halt, answer = other.ask(verifier_prompt(store, project, task, start, done), room, "verifier", VERDICT)
        if verdict == "infra_error":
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
    cost = spent()
    if status != "infra_error" and cost > cap:
        status = "budget_exhausted"  # the same rule for every setup
    if any(s.unknown for s in sessions):
        notes.append("cost of a call unknown, counted at its cap")
    hook = home / "hook.log"
    if hook.exists():
        lines = hook.read_text(errors="replace").split()
        notes.append(f"stop hook blocked {lines.count('blocked')}, passed {lines.count('passed')}")
    total, cached = tokens(sessions)
    return {"status": status, "stop": stop, "cost_usd": round(cost, 6), "tokens": total, "tokens_cached": cached,
            "notes": "; ".join(notes)}, start, store.snapshot(tree, start)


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
