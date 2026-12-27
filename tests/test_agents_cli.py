"""The real Claude Code, pinned version, against the fake API in evidence/agents/mock_api.py.

Free, and it needs no account. Skipped, with the reason, when that version is not installed.
"""
import json
import os
import pathlib
import shutil
import subprocess

import pytest

from test_agents import Lab, bench
from sandbox import Host

VERSION = json.loads((pathlib.Path(bench.HERE) / "config.json").read_text())["claude_version"]
FOUND = shutil.which("claude") and subprocess.run(["claude", "--version"], capture_output=True, text=True).stdout.split()[:1]
MISSING = FOUND != [VERSION]


def test_claude_code_is_not_skipped_where_it_is_required():
    assert not (MISSING and os.environ.get("REQUIRE_CLAUDE")), f"want {VERSION}, found {FOUND}"


@pytest.mark.skipif(MISSING, reason=f"Claude Code {VERSION} is not installed")
def test_free_preflight_with_the_real_program(tmp_path, capfd, monkeypatch):
    monkeypatch.delenv("CLAUDE_CODE_OAUTH_TOKEN", raising=False)
    lab = Lab(tmp_path)
    lab.config.update(claude_version=VERSION, model="claude-sonnet-5-6")
    code = bench.main(["--work", str(tmp_path / "work"), "preflight", "--project", "alpha"],
                      sandbox=Host(VERSION), config=lab.config, projects=lab.projects)
    out = capfd.readouterr()
    assert code == 0, out.out + out.err
    for line in ("a failing check blocks the end of a -p run", "the spending cap stops a run",
                 "a usage limit is a fault", "tools are exactly Bash,Read,Edit,Write", "does get its CLAUDE.md, and no hook"):
        assert line in out.out and "FAIL" not in out.out
