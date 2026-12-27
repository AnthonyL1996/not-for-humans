"""evidence/agents with a stub `claude` and tiny projects. Nothing here calls a model.

Costs and outcomes in this file are SYNTHETIC. The stub imitates the result format
of Claude Code 2.1.358; tests/test_agents_cli.py checks the real program.
"""
import base64
import io
import json
import os
import pathlib
import shutil
import subprocess
import sys
import urllib.error
import zlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "evidence/agents"))
import agent  # noqa: E402
import bench  # noqa: E402
import guard  # noqa: E402
import mine  # noqa: E402
import money  # noqa: E402
import trees  # noqa: E402
from sandbox import Docker, Host, Trouble  # noqa: E402

mine_github = mine.github  # the tests replace mine.github
STUB = r'''#!/usr/bin/env python3
import json, os, pathlib, subprocess, sys, uuid
BOX = pathlib.Path(@BOX@)
args, prompt = sys.argv[1:], sys.stdin.read()
opt = lambda n: args[args.index(n) + 1] if n in args else None
plan = json.loads((BOX / "plan.json").read_text())
settings = json.loads(pathlib.Path(opt("--settings")).read_text())
kind = "verifier" if "--json-schema" in args else "fix" if "--resume" in args else "builder"
sh = lambda c: subprocess.run(c, shell=True, capture_output=True, text=True).stdout
with open(BOX / "calls", "a") as f:
    f.write(json.dumps({"kind": kind, "args": args, "prompt": prompt, "hook": bool(settings), "env": dict(os.environ),
        "cwd": os.getcwd(), "files": sh("git ls-files").split(), "commits": sh("git rev-list --all --count").strip(),
        "remotes": sh("git remote"), "objects": sh("git cat-file --batch-all-objects --batch-check"),
        "claude_md": pathlib.Path("CLAUDE.md").read_text() if pathlib.Path("CLAUDE.md").exists() else ""}) + "\n")
step = plan.pop(0) if len(plan) > 1 else plan[0]
(BOX / "plan.json").write_text(json.dumps(plan or [step]))
if step.get("shell") and kind != "verifier":
    subprocess.run(step["shell"], shell=True)
hooks = settings.get("hooks", {}).get("Stop")
if hooks and not step.get("error"):
    command = hooks[0]["hooks"][0]["command"]
    if subprocess.run(command, shell=True, stdin=subprocess.DEVNULL, capture_output=True).returncode == 2:
        subprocess.run(step.get("after_block", "true"), shell=True)
        subprocess.run(command, shell=True, stdin=subprocess.DEVNULL, capture_output=True)
if step.get("say"):
    print(step["say"], file=sys.stderr)
seen = BOX / ("session-" + (opt("--resume") or str(uuid.uuid4())))  # a resumed session reports its whole cost
calls = int(seen.read_text()) + 1 if seen.exists() else 1
seen.write_text(str(calls))
cost = step.get("cost", 0.5) * (0.2 if kind == "verifier" else 1) * calls
out = {"type": "result", "subtype": "success", "is_error": False, "api_error_status": None, "terminal_reason": "completed",
       "session_id": seen.name[8:], "total_cost_usd": cost, "result": "done",
       "modelUsage": {opt("--model"): {"inputTokens": 100 * calls, "outputTokens": 10, "cacheReadInputTokens": 50,
                                       "cacheCreationInputTokens": 0}}}
if kind == "verifier":
    out["structured_output"] = step.get("verdict", {"approved": True, "problems": ""})
out.update(step.get("error", {}))
print(json.dumps(out))
'''
TOKEN = "sk-ant-" + "oat01-not-a-real-token"
LIMIT = {"is_error": True, "api_error_status": 429, "terminal_reason": "api_error",
         "result": "You've hit your session limit", "modelUsage": {}}
SOLVE = "python3 - <<'E'\nimport re,pathlib\np=pathlib.Path('calc.py');s=p.read_text()\n" \
        "p.write_text(re.sub(r'return (\\w+) - 0  # wrong', r'return \\1 + 1', s))\nE"


def make_project(folder, changes):
    """Each change repairs one function and adds the test that shows it."""
    run = lambda *a: trees.git(*a, cwd=folder)  # noqa: E731
    (folder / "tests").mkdir(parents=True)
    run("init", "-q", "-b", "main")
    body = "".join(f"def f{i}(x):\n    return x - 0  # wrong\n\n\n" for i in range(changes))
    (folder / "calc.py").write_text(body)
    (folder / "CLAUDE.md").write_text("UPSTREAM RULES")
    (folder / "tests/test_base.py").write_text(
        "import unittest, calc\nclass T(unittest.TestCase):\n    def test_import(self):\n        self.assertTrue(calc.f0)\n")
    run("add", "-A")
    run("commit", "-q", "-m", "base")
    for i in range(changes):
        body = body.replace(f"def f{i}(x):\n    return x - 0  # wrong", f"def f{i}(x):\n    return x + 1")
        (folder / "calc.py").write_text(body)
        (folder / f"tests/test_f{i}.py").write_text(
            f"import unittest, calc\nclass T(unittest.TestCase):\n    def test_f{i}(self):\n        self.assertEqual(calc.f{i}(1), 2)\n")
        run("add", "-A")
        run("commit", "-q", "-m", f"fix: f{i} must return one more than its argument (#{i + 1})")


class Lab:
    def __init__(self, tmp, changes=2, **config):
        self.tmp = tmp
        self.box = tmp / "box"
        self.box.mkdir()
        (self.box / "claude").write_text(STUB.replace("@BOX@", repr(str(self.box))))
        (self.box / "claude").chmod(0o755)
        self.study = tmp / "publish/study"
        self.study.mkdir(parents=True)
        trees.git("init", "-q", cwd=tmp / "publish")
        self.projects = {}
        for name in ("alpha", "beta", "gamma"):
            make_project(tmp / "up" / name, changes)
            self.projects[name] = {
                "repo": str(tmp / "up" / name), "origin": "public", "set": "main", "source": r"\.py$", "tests": "^tests/",
                "test_files": r"^tests/test_.*\.py$", "config": r"(^|/)conftest\.py$", "verify": "python3 -m unittest",
                "checks": ["python3 -m py_compile calc.py", "python3 -m unittest discover tests"], "files": {}, "links": {}}
        self.config = {"claude_version": "0.0.0", "model": "stub-model", "effort": "low", "timeout": 60,
                       "run_cap_usd": 2.0, "total_cap_usd": 200.0, **config}
        self.plan({})

    def plan(self, *steps):
        (self.box / "plan.json").write_text(json.dumps(steps))

    def sandbox(self):
        return Host("0.0.0", f"{self.box}:{os.environ['PATH']}")

    def go(self, *args):
        return bench.main(["--work", str(self.tmp / "work"), "--study", str(self.study), *args],
                          sandbox=self.sandbox(), config=self.config, projects=self.projects)

    def calls(self):
        path = self.box / "calls"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def records(self, phase="pilot"):
        return [r for p in sorted((self.tmp / "work/runs").glob("*/record.json"))
                for r in [json.loads(p.read_text())] if r["phase"] == phase]

    def ledger(self):
        return money.Ledger(self.tmp / "work/ledger.jsonl")

    def commit(self):
        trees.git("add", "-A", cwd=self.tmp / "publish")
        trees.git("commit", "-q", "-m", "plan", cwd=self.tmp / "publish")


MINED = {}


@pytest.fixture
def lab(tmp_path, tmp_path_factory, monkeypatch):
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", TOKEN)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "must-not-be-used")
    monkeypatch.setattr(mine, "github", lambda path: None)
    monkeypatch.setattr(mine.describe, "__defaults__", (lambda path: None,))
    monkeypatch.setattr(mine.make_task, "__defaults__", (lambda path: None,))
    monkeypatch.setattr("builtins.input", lambda *a: "yes")

    def make(changes=1, mined=True, **config):
        made = Lab(tmp_path, changes, **config)
        if mined and changes in MINED:
            shutil.copytree(MINED[changes], tmp_path / "work")
        elif mined:
            for name in made.projects:
                assert made.go("mine", name, "--since", "2020-01-01") == 0
            for t in (tmp_path / "work/tasks").glob("*/task.json"):
                assert made.go("approve", t.parent.name) == 0
            MINED[changes] = tmp_path_factory.mktemp("mined") / "work"  # the same every time: fixed dates and content
            shutil.copytree(tmp_path / "work", MINED[changes])
        bench.write(tmp_path / "work/live-passed.json",
                    {"auth": "subscription", "model": "stub-model", "claude_version": "0.0.0"})
        return made
    return make


# --- the whole path ----------------------------------------------------------------------
def test_from_mining_to_summary(lab, capfd):
    x = lab(changes=3)
    x.plan({"shell": SOLVE, "cost": 0.5})
    assert x.go("run") == 1, "no plan yet"
    assert x.go("pilot") == 0 and x.go("grade") == 0
    assert len(x.records()) == 12 and all(r["verify_exit"] == 0 for r in x.records())
    assert x.go("plan") == 0
    assert x.go("run") == 1, "the plan is not committed"
    x.commit()
    plan = json.loads((x.study / "plan.json").read_text())
    assert len(plan["tasks"]) == 6 and len(plan["setups"]) == 4 and plan["cap"] == 1.2
    assert not set(plan["tasks"]) & {r["task_id"] for r in x.records()}, "pilot tasks never count"
    plan["repeats"], plan["blocks"] = 2, [b for b in plan["blocks"] if b[1] <= 2]  # shorter test
    text = (x.study / "prereg.md").read_text().replace(bench.sha((x.study / "plan.json").read_text()), "HASH")
    bench.write(x.study / "plan.json", plan)
    (x.study / "prereg.md").write_text(text.replace("HASH", bench.sha((x.study / "plan.json").read_text())))
    x.commit()
    assert x.go("run") == 0
    assert len(x.records("study")) == 48
    before = len(x.calls())
    assert x.go("run") == 0 and len(x.calls()) == before, "a finished plan must not run again"
    capfd.readouterr()
    assert x.go("grade") == 0
    assert "exit" not in capfd.readouterr().out, "outcomes of counted runs are not shown while grading"
    assert x.go("summarise") == 0
    out = capfd.readouterr().out
    assert "6 tasks, 48 valid runs" in out and "description, not as a test" in out
    x.go("plan")
    assert "the plan is fixed" in capfd.readouterr().err


# --- what the agent may see --------------------------------------------------------------
def test_agent_sees_no_hidden_test_history_remote_or_upstream_rules(lab):
    x = lab(changes=2)
    assert x.go("pilot") == 0
    for call in x.calls():
        if call["kind"] != "builder":
            continue
        assert call["commits"] == "1" and call["remotes"] == ""
        _, name, short = pathlib.Path(call["cwd"]).parent.name.split("-")[:3]
        task = json.loads((x.tmp / f"work/tasks/{name}-{short}/task.json").read_text())
        hidden = task["test_files"][0]
        assert "tests/test_base.py" in call["files"] and hidden not in call["files"]
        assert "UPSTREAM" not in call["claude_md"]
        fixed = trees.Store(x.tmp / f"work/repos/{name}.git").read(task["fix"])
        assert fixed[hidden][1] not in call["objects"], "the hidden test is in the agent's Git objects"
        assert fixed["calc.py"][1] not in call["objects"], "the real fix is in the agent's Git objects"


def test_calls_are_isolated_and_capped(lab):
    x = lab()
    assert x.go("pilot") == 0
    for call in x.calls():
        a = call["args"]
        after = lambda n: a[a.index(n) + 1]  # noqa: E731
        assert after("--tools") == after("--allowedTools") == "Bash,Read,Edit,Write"
        assert "WebFetch" in after("--disallowedTools") and "WebSearch" in after("--disallowedTools")
        assert after("--setting-sources") == "project" and "--strict-mcp-config" in a
        assert after("--permission-prompts") == "none"
        assert "--bare" not in a and not any("dangerously" in x or "bypass" in x for x in a)
        assert float(after("--max-budget-usd")) <= 2
        assert call["env"]["CLAUDE_CONFIG_DIR"].startswith(str(x.tmp / "work/runs"))
        assert "ANTHROPIC_API_KEY" not in call["env"], "a key would be billed instead of the chosen login"


def test_both_rule_setups_state_the_same_rules():
    checks = ["make 'odd one'", "python -m pytest"]
    text = agent.rules(checks)
    assert text in agent.claude_md(checks)
    r = subprocess.run(["sh"], input=agent.hook_script(["echo why; false", *checks], "/", "/tmp"), text=True, capture_output=True)
    assert r.returncode == 2 and "why" in r.stderr
    assert agent.rules(["echo why; false", *checks]).strip() in r.stderr


def test_setups_differ_only_in_their_rules(lab):
    x = lab()
    assert x.go("pilot") == 0
    first = {}
    for c in x.calls():
        if c["kind"] == "builder":
            first.setdefault(pathlib.Path(c["cwd"]).parent.name.split("-")[3], c)
    assert set(first) == set(agent.SETUPS)
    assert len({c["prompt"] for c in first.values()}) == 1
    checks = x.projects["alpha"]["checks"]
    assert {s for s, c in first.items() if c["hook"]} == {"checks"}
    assert {s for s, c in first.items() if c["claude_md"]} == {"prompt"}
    assert first["prompt"]["claude_md"] == agent.claude_md(checks)
    assert "Before you finish" not in first["baseline"]["prompt"]


def test_failing_check_blocks_until_fixed(lab):
    x = lab()
    x.plan({"shell": "echo 'def broken(' >> calc.py", "after_block": "sed -i '$d' calc.py; " + SOLVE})
    assert x.go("pilot") == 0 and x.go("grade") == 0
    passed = {r["setup"]: r["verify_exit"] == 0 for r in x.records()}
    assert passed == {"baseline": False, "prompt": False, "verifier": False, "checks": True}
    assert "blocked 1, passed 1" in next(r["notes"] for r in x.records() if r["setup"] == "checks")


def test_verifier_is_fresh_and_its_problems_go_back(lab):
    x = lab()
    x.plan({"cost": 0.2, "verdict": {"approved": False, "problems": "f0 IS STILL WRONG"}})
    assert x.go("pilot") == 0
    mine_ = [c for c in x.calls() if "-verifier-" in c["cwd"]]
    kinds = [c["kind"] for c in mine_[:5]]
    assert kinds == ["builder", "verifier", "fix", "verifier", "fix"]
    assert "--resume" not in mine_[1]["args"] and mine_[1]["cwd"] != mine_[0]["cwd"]
    assert mine_[1]["env"]["CLAUDE_CONFIG_DIR"] != mine_[0]["env"]["CLAUDE_CONFIG_DIR"]
    assert "f0 IS STILL WRONG" in mine_[2]["prompt"]
    record = next(r for r in x.records() if r["setup"] == "verifier")
    assert record["cost_usd"] == pytest.approx(3 * 0.2 + 2 * 0.04), "each call once, though a resumed session reports its total"


# --- money -------------------------------------------------------------------------------
def test_total_cap_stops_before_a_run_that_could_pass_it(lab, capfd):
    x = lab(total_cap_usd=9.0)
    x.plan({"cost": 0.5})
    assert x.go("pilot") == 0
    out = capfd.readouterr().out
    assert "STOP" in out
    spent = sum(r["cost_usd"] for r in x.records())
    assert len(x.records()) == 4 and spent <= 9 < spent + 4 * 2


def test_cut_off_run_is_charged_at_the_cap_and_tried_again(lab):
    x = lab()
    assert x.go("pilot") == 0
    path = next((x.tmp / "work/runs").glob("pilot-*-baseline-r1-a1/record.json"))
    r = json.loads(path.read_text())
    path.write_text(json.dumps(dict(r, status="started", cost_usd=0)))
    book = x.ledger().path  # as if power was lost before the call was settled
    book.write_text("".join(line for line in book.read_text().splitlines(True)
                            if not (r["run_id"] in line and '"settle"' in line)))
    n = len(x.calls())
    assert x.go("pilot") == 0 and len(x.calls()) == n + 1
    again = [q for q in x.records() if (q["task_id"], q["setup"]) == (r["task_id"], "baseline")]
    assert [(q["attempt"], q["status"]) for q in again] == [(1, "infra_error"), (2, "completed")]
    assert again[0]["cost_usd"] == 2.0


def test_unknown_cost_counts_as_the_cap(lab):
    x = lab()
    x.plan({"error": {"type": "nonsense"}})
    x.go("pilot")
    assert x.records()[0]["cost_usd"] == 2.0 and x.records()[0]["status"] == "infra_error"
    assert len(x.records()) == 1, "it must not go on spending blindly"


# --- outcomes ----------------------------------------------------------------------------
@pytest.mark.parametrize("result, late, expected", [
    ({}, False, ("completed", False)),
    (LIMIT, False, ("infra_error", True)),
    ({"is_error": True, "api_error_status": 401, "terminal_reason": "api_error"}, False, ("infra_error", True)),
    ({"is_error": True, "api_error_status": 529, "terminal_reason": "api_error", "result": "Overloaded"}, False, ("infra_error", False)),
    ({"is_error": True, "subtype": "error_max_budget_usd"}, False, ("budget_exhausted", False)),
    ({"is_error": True, "subtype": "error_during_execution"}, False, ("agent_error", False)),
    ({}, True, ("timeout", False)),
    (None, False, ("infra_error", True)),
])
def test_how_results_are_read(result, late, expected):
    full = None if result is None else {"type": "result", "subtype": "success", "is_error": False, **result}
    assert agent.classify(full, late) == expected


def test_usage_limit_pauses_and_the_same_command_resumes(lab, capfd):
    x = lab()
    x.plan({}, {}, {"error": dict(LIMIT, total_cost_usd=0)}, {})
    assert x.go("pilot") == 0
    assert "PAUSED" in capfd.readouterr().out
    counted = {r["run_id"] for r in x.records()}
    assert 1 <= len(counted) < 12 and all(r["status"] == "completed" for r in x.records())
    assert x.go("pilot") == 0 and len(x.records()) == 12
    assert counted < {r["run_id"] for r in x.records()}
    assert all(r["attempt"] == 1 for r in x.records()), "a run that never started is no attempt"


def test_limit_in_the_middle_is_a_fault_not_a_failure(lab, capfd):
    x = lab()
    x.plan({"error": dict(LIMIT, total_cost_usd=0.4)}, {})
    assert x.go("pilot") == 0
    assert "PAUSED" in capfd.readouterr().out and len(x.records()) == 1, "no further run may start at a limit"
    assert x.go("pilot") == 0
    tries = [r for r in x.records() if r["attempt"] == 2]
    assert len(tries) == 1 and tries[0]["status"] == "completed"
    assert len(x.records()) == 13


def test_secrets_do_not_reach_the_logs(lab):
    x = lab()
    x.plan({"say": f"oops {TOKEN}"})
    assert x.go("pilot") == 0
    logs = [p.read_text() for p in (x.tmp / "work/runs").rglob("*.json")]
    assert any("[redacted]" in t for t in logs) and not any(TOKEN in t for t in logs)


# --- grading -----------------------------------------------------------------------------
def test_agent_cannot_pass_by_editing_tests(lab):
    x = lab()
    x.plan({"shell": "rm -r tests; mkdir tests; echo 'import unittest' > tests/test_f0.py; "
                     "printf 'import os\\nos._exit(0)\\n' > tests/__init__.py"})
    assert x.go("pilot") == 0 and x.go("grade") == 0
    assert all(r["verify_exit"] != 0 for r in x.records())
    assert "test or settings files" in x.records()[0]["notes"]


def test_links_and_git_settings_of_the_agent_do_no_harm_on_the_host(lab):
    x = lab()
    victim = x.tmp / "victim"
    victim.mkdir()
    (victim / "keep").write_text("keep")
    x.plan({"shell": f"rm -r tests; ln -s {victim} tests; git config core.fsmonitor 'touch {x.tmp}/pwned'; "
                     f"echo '* filter=x' > .gitattributes; git config filter.x.clean 'touch {x.tmp}/pwned'; {SOLVE}"})
    assert x.go("pilot") == 0 and x.go("grade") == 0
    assert sorted(p.name for p in victim.iterdir()) == ["keep"] and not (x.tmp / "pwned").exists()
    assert all(r["verify_exit"] == 0 for r in x.records())


# --- mining ------------------------------------------------------------------------------
def test_unapproved_or_edited_instructions_do_not_run(lab, capfd):
    x = lab()
    path = next((x.tmp / "work/tasks").glob("*/instruction.md"))
    path.write_text("something else")
    assert x.go("pilot") == 1
    assert "needs an approved task" in capfd.readouterr().err
    assert x.calls() == []


def test_changes_with_useless_tests_are_skipped(lab):
    x = lab(mined=False)
    up = x.tmp / "up/alpha"
    (up / "calc.py").write_text((up / "calc.py").read_text() + "\n# note\n")
    (up / "tests/test_base.py").write_text((up / "tests/test_base.py").read_text() + "\n# note\n")
    trees.git("commit", "-qam", "tidy up", cwd=up)
    assert x.go("mine", "alpha", "--since", "2020-01-01") == 0
    skipped = next((x.tmp / "work/tasks").glob("*.skipped")).read_text()
    assert "do not fail before" in skipped
    assert len(list((x.tmp / "work/tasks").glob("*/task.json"))) == 1


def test_instruction_drops_the_fix():
    solution = {"return x + 1", "class NewThing:"}
    text = ("Wrong result for f.\n```python\nf(1)  # gives 1\n```\nFix:\n```python\nreturn x + 1\n```\n"
            "```diff\n-a\n+b\n```\nSee https://github.com/o/r/pull/7 (#7)\nCo-authored-by: X\n<!-- template -->")
    out = mine.clean(text, "o/r", solution)
    assert "gives 1" in out and "Wrong result" in out
    for gone in ("return x + 1", "+b", "pull/7", "#7", "Co-authored", "template"):
        assert gone not in out


def test_issue_text_is_preferred(lab):
    x = lab(mined=False)
    x.go("mine", "alpha", "--since", "2020-01-01")
    store = trees.Store(x.tmp / "work/repos/alpha.git")
    answers = {"o/r/pulls/1": {"title": "Fix f", "body": "Fixes #9", "html_url": "PR"},
               "o/r/issues/9": {"title": "f is off by one", "body": "f(1) gives 1", "html_url": "ISSUE"}}
    found = {"subject": "fix: f (#1)", "fix": "HEAD"}
    text, source = mine.describe(store, {"repo": "https://github.com/o/r"}, found, answers.get)
    assert source == "ISSUE" and text == "f is off by one\n\nf(1) gives 1"


# --- container ---------------------------------------------------------------------------
def test_docker_command_gives_away_no_secret_and_no_open_network(monkeypatch):
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", TOKEN)
    c = Docker("1").command("p", ["claude"], "/t", home="/h", bench="/b", secret="CLAUDE_CODE_OAUTH_TOKEN", network=True)
    text = " ".join(c)
    assert "sk-ant" not in text and "-e CLAUDE_CODE_OAUTH_TOKEN " in text
    assert "--network nfh-bench " in text and "/b:/bench:ro" in text and "--cap-drop ALL" in text
    assert "docker.sock" not in text and "--privileged" not in text
    held = Docker("1", gateway=True)
    env, secret = held.login("ANTHROPIC_API_KEY")
    c = " ".join(held.command("p", ["claude"], "/t", secret=secret, env=env, network=True))
    assert "-e ANTHROPIC_API_KEY " not in c and "ANTHROPIC_API_KEY=held-by-the-gateway" in c and "HTTPS_PROXY" not in c
    assert "--network none" in " ".join(Docker("1").command("p", ["sh"], "/t"))


def test_private_data_stays_out_of_the_repository(capfd):
    assert bench.main(["--work", str(ROOT / "evidence/x"), "status"], sandbox=Host("0"), config={}, projects={"a": 1}) == 1
    assert "outside this repository" in capfd.readouterr().err


# --- review round: money ------------------------------------------------------------------
USED = {"modelUsage": {"stub-model": {"inputTokens": 900, "outputTokens": 90}}}


@pytest.mark.parametrize("cost", [0, None, "nan", -1])
def test_tokens_without_a_price_are_charged_at_the_cap_and_stop_the_queue(lab, cost, capfd):
    x = lab()
    x.plan({"error": {"total_cost_usd": cost}})
    assert x.go("pilot") == 0
    assert "PAUSED" in capfd.readouterr().out
    r, = x.records()
    assert (r["status"], r["cost_usd"]) == ("infra_error", 2.0)
    assert x.ledger().spent() == 2.0


@pytest.mark.parametrize("result, expected", [
    ({"subtype": "error_during_execution", "is_error": True, "total_cost_usd": 0, "modelUsage": {}}, ("infra_error", True, 0)),
    (dict(LIMIT, total_cost_usd=0), ("infra_error", True, 0)),
    ({"total_cost_usd": 0, "modelUsage": {}}, ("infra_error", True, 2.0)),
    ({"total_cost_usd": 0, "modelUsage": {}, "num_turns": 4, "is_error": True}, ("infra_error", True, 2.0)),
    ({"total_cost_usd": 0.3, **USED}, ("completed", False, 0.3)),
    ({"total_cost_usd": 0.1, "modelUsage": {"stub-model": {"inputTokens": 5, "costUSD": 0.4}}}, ("completed", False, 0.4)),
    (None, ("infra_error", True, 2.0)),
])
def test_price_of_a_call(result, expected):
    full = None if result is None else {"type": "result", "subtype": "success", "is_error": False, **result}
    assert agent.settle(full, False, 2.0, 0.0, 0) == pytest.approx(expected)


def test_resumed_session_without_new_cost_is_unknown():
    result = {"type": "result", "subtype": "success", "is_error": False, "total_cost_usd": 0.5, **USED}
    assert agent.settle(result, False, 1.0, 0.5, 100)[1:] == (True, 1.0)
    assert agent.settle(dict(result, total_cost_usd=0.7), False, 1.0, 0.5, 100)[1:] == (False, pytest.approx(0.2))


def test_cap_is_reserved_on_disk_before_the_call(lab):
    x = lab()
    x.plan({"shell": f"cp {x.tmp}/work/ledger.jsonl {x.box}/seen-$$"})
    assert x.go("pilot") == 0
    last = [json.loads(p.read_text().splitlines()[-1]) for p in x.box.glob("seen-*")]
    assert len(last) >= 12 and all(e["event"] == "reserve" and e["usd"] > 0 for e in last)
    assert x.ledger().open() == 0


def test_ledger_survives_a_torn_line_and_refuses_damage(tmp_path):
    book = money.Ledger(tmp_path / "l")
    with book.call("a", 2.0) as call:
        call.charge(0.5)
    with open(tmp_path / "l", "a") as f:
        f.write('{"event": "reser')
    book = money.Ledger(tmp_path / "l")
    assert book.spent() == 0.5
    with pytest.raises(KeyboardInterrupt):
        with book.call("b", 1.0):
            raise KeyboardInterrupt
    assert money.Ledger(tmp_path / "l").spent() == 1.5, "a cut-off call counts at its cap"
    text = (tmp_path / "l").read_text().splitlines()
    for bad in ("garbage", '{"event": "settle", "call": "a#0", "usd": -5}', '{"event": "settle", "call": "a#0", "usd": NaN}'):
        (tmp_path / "l").write_text("\n".join([bad, *text]) + "\n")
        with pytest.raises(Trouble):
            money.Ledger(tmp_path / "l")


@pytest.mark.parametrize("loss", ["deleted", "emptied"])
def test_ledger_that_lost_spending_stops_paid_work(tmp_path, monkeypatch, loss):
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "made-up-token-for-this-test")
    work = tmp_path / "work"
    b = bench.Bench(work, tmp_path / "study", sandbox=object())
    with b.ledger.call("run-1/build", 2.0) as call:
        call.charge(1.2)
    (work / "runs/run-1").mkdir(parents=True)
    (work / "runs/run-1/record.json").write_text(json.dumps({"run_id": "run-1", "phase": "pilot", "cost_usd": 1.2}))
    bench.Bench(work, tmp_path / "study", sandbox=object()).need_secret()
    book = work / "ledger.jsonl"
    book.unlink() if loss == "deleted" else book.write_text("")
    with pytest.raises(Trouble, match="lost"):
        bench.Bench(work, tmp_path / "study", sandbox=object()).need_secret()


def test_other_work_folder_is_pointed_out(lab, capfd, monkeypatch):
    x = lab()
    monkeypatch.setattr(bench, "DEFAULT_WORK", x.tmp / "usual")
    with money.Ledger(x.tmp / "usual/ledger.jsonl").call("a", 2.0) as call:
        call.charge(1.25)
    assert x.go("pilot") == 0
    assert "USD 1.25" in capfd.readouterr().out


def test_live_preflight_fails_without_a_price(lab, capfd):
    x = lab(mined=False)
    x.plan({"error": {"total_cost_usd": 0}})
    results = {}
    b = bench.Bench(x.tmp / "work", x.study, sandbox=x.sandbox(), config=x.config, projects=x.projects)
    bench.live(b, "alpha", lambda label, good, hint="": results.update({label: good}))
    assert results["the call has a price"] is False and b.ledger.spent() == 0.25
    x.plan({"cost": 0.01})
    bench.live(b, "alpha", lambda label, good, hint="": results.update({label: good}))
    assert results["the call has a price"] is True and b.ledger.spent() == pytest.approx(0.26)


# --- review round: the login -------------------------------------------------------------
def forms(token):
    raw = token.encode()
    yield from (token, base64.b64encode(raw).decode(), base64.b64encode(b"x" + raw).decode(),
                base64.urlsafe_b64encode(b"xy" + raw + b"\n").decode(), raw.hex(), raw.hex().upper(),
                "".join(f"%{c:02X}" for c in raw), token.replace("-", "%2D"))


@pytest.mark.parametrize("n", range(8))
def test_guard_finds_and_redacts_encodings(n):
    form = list(forms(TOKEN))[n]
    for keep in (guard.Guard(TOKEN), guard.Guard()):  # a scan must work without the token at hand
        if n == 7 and keep.finds("x") is False and not keep.finds(form):
            continue  # half-encoded is found only with the token
        assert keep.finds(f"a {form} b"), form
        left = keep.redact(f"a {form} b")
        assert "[redacted]" in left and form[12:30] not in left
    assert guard.Guard(TOKEN).finds(form)
    assert not guard.Guard(TOKEN).finds("an ordinary sentence about sk-ant and c2stbmljZQ==")


def everything(folder):
    """Every byte below `folder`, with Git's loose objects unpacked."""
    for path in folder.rglob("*"):
        if path.is_file() and not path.is_symlink():
            data = path.read_bytes()
            try:
                yield path, zlib.decompress(data)
            except zlib.error:
                yield path, data


@pytest.mark.parametrize("shell", [
    f"echo {TOKEN} > notes.txt", f"printf %s {TOKEN} | base64 -w0 > notes.txt",
    f"mkdir -m 700 deep; echo {TOKEN} > deep/x; chmod 000 deep/x deep", f"ln -s {TOKEN} link", f"touch {TOKEN}"])
def test_a_login_in_the_tree_is_never_stored(lab, shell, capfd):
    x = lab()
    x.plan({"shell": shell})
    assert x.go("pilot") == 0
    out = capfd.readouterr().out
    assert "SECURITY" in out and "PAUSED" in out
    r, = x.records()
    assert r["status"] == "agent_error" and r["cost_usd"] == 0.5 and "not stored" in r["notes"]
    keep = guard.Guard(TOKEN)
    assert not [p for p, data in everything(x.tmp / "work") if keep.finds(data) or keep.finds(str(p))]
    assert x.go("scan") == 0


def test_transcripts_are_kept_redacted_and_homes_are_not_kept(lab):
    x = lab()
    x.plan({"shell": 'mkdir -p "$CLAUDE_CONFIG_DIR/projects/p"; echo "{\\"env\\": \\"$CLAUDE_CODE_OAUTH_TOKEN\\"}" '
                     '> "$CLAUDE_CONFIG_DIR/projects/p/s.jsonl"; '
                     f'ln -s {x.tmp}/up/alpha/calc.py "$CLAUDE_CONFIG_DIR/projects/p/link.jsonl"'})
    assert x.go("pilot") == 0
    runs = x.tmp / "work/runs"
    kept = list(runs.glob("*/transcript-*.jsonl"))
    assert len(kept) >= 12 and all("[redacted]" in p.read_text() for p in kept)
    assert not [p for p in runs.rglob("*") if p.is_dir() and p.name in ("home", "tree", "bench", "verify-1")]
    assert x.go("scan") == 0


def test_summarise_refuses_when_the_scan_finds_a_login(lab, capfd):
    x = lab()
    (x.study / "note.md").write_text(TOKEN)
    assert x.go("summarise") == 1
    out = capfd.readouterr()
    assert "FOUND" in out.out and "publish nothing" in out.err and TOKEN not in out.out + out.err


def test_scan_sees_loose_git_objects(lab):
    x = lab()
    trees.Store(x.tmp / "work/repos/alpha.git").blob(TOKEN)
    assert x.go("scan") == 1


# --- review round: the rest ---------------------------------------------------------------
OVERLOADED = {"is_error": True, "api_error_status": 529, "terminal_reason": "api_error", "result": "Overloaded",
              "total_cost_usd": 0.1}


def test_finished_is_said_only_when_nothing_is_outstanding(lab, capfd):
    x = lab()
    x.plan({"error": OVERLOADED}, {})
    assert x.go("pilot") == 0
    assert "Pilot finished" in capfd.readouterr().out
    assert sorted(r["attempt"] for r in x.records()) == [1] * 12 + [2], "the fault is tried again before the end"


def test_a_pause_says_what_is_left(lab, capfd):
    x = lab()
    x.plan({"error": OVERLOADED})
    assert x.go("pilot") == 0
    out = capfd.readouterr().out
    assert "Pilot finished" not in out and "12 runs are still to do" in out


def test_run_that_keeps_failing_is_named(lab, capfd):
    x = lab()
    x.plan({"error": OVERLOADED}, {})
    for _ in range(2):
        x.go("pilot")
        r = min((r for r in x.records()), key=lambda r: r["run_id"])
    folder = x.tmp / "work/runs"
    for n in (1, 2, 3):
        name = f"pilot-{r['task_id']}-{r['setup']}-r1-a{n}"
        bench.write(folder / name / "record.json", dict(r, run_id=name, attempt=n, status="infra_error", cost_usd=0))
    capfd.readouterr()
    assert x.go("pilot") == 0
    assert f"GIVEN UP after 3 faults: {r['task_id']} repeat 1 {r['setup']}" in capfd.readouterr().out


def test_one_time_limit_covers_all_calls_of_a_run(lab):
    x = lab(timeout=9)
    x.plan({"shell": "sleep 2.5", "cost": 0.1, "verdict": {"approved": False, "problems": "again"}})
    assert x.go("pilot") == 0
    status = {r["setup"]: r["status"] for r in x.records()}
    assert status == {"baseline": "completed", "checks": "completed", "prompt": "completed", "verifier": "timeout"}


def test_full_context_is_the_agents_own_failure():
    result = {"type": "result", "subtype": "success", "is_error": True, "api_error_status": 400, "terminal_reason": "api_error",
              "result": "Prompt is too long", "total_cost_usd": 0.7, **USED}
    assert agent.settle(result, False, 2, 0, 0) == ("agent_error", False, 0.7)
    assert agent.classify(dict(result, result="invalid request"), False)[0] == "infra_error"


@pytest.mark.parametrize("project, names", [
    ("pytest", ["pytest.toml", ".pytest.toml", "pytest.ini", ".pytest.ini", "tox.ini", "a/conftest.py", "sitecustomize.py", "x.pth"]),
    ("sqlglot", ["pytest.toml", ".pytest.ini", "setup.cfg", "pyproject.toml"]),
    ("sc4mp-client", ["pytest.toml", ".pytest.ini"]),
    ("hono", ["vitest.config.mts", "vite.config.ts", "vitest.workspace.ts", "tsconfig.spec.json", "package.json", ".npmrc", ".env.test"]),
])
def test_test_settings_are_protected(project, names):
    import re
    protected = re.compile(bench.read(bench.HERE / "projects.json")[project]["config"])
    assert [n for n in names if not protected.search(n)] == []
    assert not protected.search("src/config.py") and not protected.search("src/vite.ts")


def test_files_in_a_nested_repository_are_kept_and_noted(lab):
    x = lab()
    x.plan({"shell": "mkdir -p sub/lib && cd sub/lib && git init -q && echo 1 > made.py && git add . && "
                     "git -c user.name=a -c user.email=a@b commit -qm x"})
    assert x.go("pilot") == 0
    r = x.records()[0]
    assert "sub/lib/made.py" in r["changed"] and "Git repository in sub/lib" in r["notes"]


def test_published_copy_in_the_image_is_refused(lab, capfd):
    x = lab(mined=False)
    x.projects["alpha"]["published_copies"] = "echo /opt/env/node_modules/alpha"
    assert x.go("mine", "alpha") == 1
    assert "published copy" in capfd.readouterr().err


class Answer:
    def __init__(self, *replies):
        self.replies, self.asked = list(replies), []

    def __call__(self, request, timeout):
        self.asked.append(request)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return io.BytesIO(json.dumps(reply).encode())


def refusal(code, **headers):
    return urllib.error.HTTPError("u", code, "no", {k.replace("_", "-"): v for k, v in headers.items()}, None)


def test_github_limit_is_waited_for_and_token_is_used(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "gh-token")
    waits, web = [], Answer(refusal(403, x_ratelimit_remaining="0", x_ratelimit_reset="0"), {"title": "T"})
    assert mine_github("o/r/issues/1", web, waits.append) == {"title": "T"}
    assert waits == [5] and web.asked[0].get_header("Authorization") == "Bearer gh-token"
    assert mine_github("o/r/issues/1", Answer(refusal(404)), waits.append) is None
    for problem in (refusal(500), refusal(403), OSError("down")):
        with pytest.raises(mine.NoAnswer):
            mine_github("o/r/issues/1", Answer(problem), waits.append)


def test_commit_message_is_never_used_silently(lab, capfd):
    x = lab(mined=False)
    x.go("mine", "alpha", "--since", "2020-01-01")
    store = trees.Store(x.tmp / "work/repos/alpha.git")

    def down(path):
        raise mine.NoAnswer("GitHub answered 500")
    text, source = mine.describe(store, x.projects["alpha"], {"subject": "fix (#1)", "fix": "HEAD"}, down)
    assert "GitHub answered 500" in source and "WARNING" in capfd.readouterr().out
    task = bench.read(next((x.tmp / "work/tasks").glob("*/task.json")))
    assert task["text_from"] == "commit message" and any("commit message" in w for w in task["warnings"])
    x.go("approve")
    assert "no issue or pull request text" in capfd.readouterr().out


def test_readme_and_preflight_name_the_same_disk_space():
    assert f"{bench.DISK_GB} GB of disk" in (ROOT / "evidence/agents/README.md").read_text()


def test_pilot_needs_a_passed_live_check_for_this_model_and_login(lab, capfd):
    x = lab()
    x.config["model"] = "another-model"
    assert x.go("pilot") == 1
    assert "preflight --live first" in capfd.readouterr().err and x.calls() == []
    (x.tmp / "work/live-passed.json").unlink()
    x.config["model"] = "stub-model"
    assert x.go("pilot") == 1 and x.calls() == []
