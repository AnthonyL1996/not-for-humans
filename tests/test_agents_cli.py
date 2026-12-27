"""The real Claude Code, pinned version, against the fake API in evidence/agents/mock_api.py.

Free, and it needs no account. Skipped, with the reason, when that version is not installed.
"""
import http.client
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time

import pytest

from test_agents import Lab, agent, bench
from sandbox import QUIET, Host

VERSION = json.loads((pathlib.Path(bench.HERE) / "config.json").read_text())["claude_version"]
FOUND = shutil.which("claude") and subprocess.run(["claude", "--version"], capture_output=True, text=True).stdout.split()[:1]
MISSING = FOUND != [VERSION]


def test_claude_code_is_not_skipped_where_it_is_required():
    assert not (MISSING and os.environ.get("REQUIRE_CLAUDE")), f"want {VERSION}, found {FOUND}"


@pytest.mark.skipif(MISSING, reason=f"Claude Code {VERSION} is not installed")
def test_free_preflight_with_the_real_program(tmp_path, capfd, monkeypatch):
    monkeypatch.delenv("CLAUDE_CODE_OAUTH_TOKEN", raising=False)
    monkeypatch.setattr(bench, "DISK_GB", 1)  # this test needs little; CI runners have less than a study needs
    lab = Lab(tmp_path)
    lab.config.update(claude_version=VERSION, model="claude-sonnet-5-6")
    code = bench.main(["--work", str(tmp_path / "work"), "preflight", "--project", "alpha"],
                      sandbox=Host(VERSION), config=lab.config, projects=lab.projects)
    out = capfd.readouterr()
    assert code == 0, out.out + out.err
    for line in ("a failing check blocks the end of a -p run", "the spending cap stops a run",
                 "a usage limit is a fault", "tools are exactly Bash,Read,Edit,Write", "does get its CLAUDE.md, and no hook"):
        assert line in out.out and "FAIL" not in out.out


@pytest.mark.skipif(MISSING, reason=f"Claude Code {VERSION} is not installed")
def test_gateway_keeps_the_key_out_of_the_agents_environment(tmp_path):
    """The real program, with a placeholder key, through the gateway to the fake API."""
    here, log = pathlib.Path(bench.HERE), tmp_path / "requests"
    steps = json.dumps([{"bash": "env"}, {"text": "done"}])
    api = subprocess.Popen([sys.executable, here / "mock_api.py", "8771", "1000", steps, log])
    gate = subprocess.Popen([sys.executable, here / "gateway.py", "http://127.0.0.1:8771", "8772"],
                            env={**os.environ, "ANTHROPIC_API_KEY": "the-real-key"})
    try:
        time.sleep(1.5)
        env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path), "ANTHROPIC_API_KEY": "held-by-the-gateway",
               "ANTHROPIC_BASE_URL": "http://127.0.0.1:8772", **QUIET, "CLAUDE_CONFIG_DIR": str(tmp_path / "c")}
        (tmp_path / "settings.json").write_text("{}")
        config = {"model": "claude-sonnet-5", "effort": "low"}
        r = subprocess.run(agent.arguments(config, 1, tmp_path), input="test", env=env, cwd=tmp_path,
                           capture_output=True, text=True, timeout=120)
        result = agent.read_result(r.stdout)
        assert agent.settle(result, False, 1, 0, 0)[0] == "completed", r.stdout + r.stderr
        calls = [json.loads(line) for line in log.read_text().splitlines()]
        assert len(calls) >= 2 and {c.pop("_key") for c in calls} == {"the-real-key"}
        assert "held-by-the-gateway" in json.dumps(calls), "the agent's own `env` shows the placeholder"
        assert "the-real-key" not in json.dumps(calls)
        for path in ("/v1/files", "/v1/organizations/api_keys"):
            c = http.client.HTTPConnection("127.0.0.1", 8772)
            c.request("POST", path, b"{}")
            assert c.getresponse().status == 404
    finally:
        api.kill()
        gate.kill()
