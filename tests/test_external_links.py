import http.server
import threading

import pytest

import external_links as el


class Handler(http.server.BaseHTTPRequestHandler):
    seen = {}

    def do_GET(self):
        self.seen[self.path] = self.seen.get(self.path, 0) + 1
        code = {"/ok": 200, "/gone": 404, "/limited": 429, "/broken": 503, "/private": 403,
                "/flaky": 404 if self.seen[self.path] == 1 else 200,
                "/unsure": 404 if self.seen[self.path] == 1 else 503}[self.path]
        self.send_response(code)
        self.end_headers()

    def log_message(self, *args):
        pass


@pytest.fixture
def server(monkeypatch):
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    Handler.seen = {}
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_port}"
    s.shutdown()


@pytest.mark.parametrize("path, state", [
    ("/ok", "ok"), ("/gone", "dead"), ("/limited", "unknown"), ("/broken", "unknown"),
    ("/private", "unknown"), ("/flaky", "ok"), ("/unsure", "unknown"),
])
def test_states(server, path, state):
    assert el.probe(server + path, 5, 0)[0] == state


def test_no_answer_is_unknown():
    assert el.probe("http://name.invalid/", 5, 0)[0] == "unknown"


def run(tmp_path, monkeypatch, body):
    (tmp_path / "README.md").write_text(body)
    (tmp_path / "llms.txt").write_text("")
    summary = tmp_path / "summary"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    monkeypatch.setattr("sys.argv", ["x", "--root", str(tmp_path), "--pause", "0"])
    return el.main(), summary.read_text()


def test_dead_link_fails_and_is_reported(server, tmp_path, monkeypatch):
    code, text = run(tmp_path, monkeypatch, f"[a]({server}/gone) [b]({server}/limited)")
    assert code == 1 and "dead 1, unknown 1" in text and "README.md" in text


def test_unknown_does_not_fail_and_old_pages_are_listed(server, tmp_path, monkeypatch):
    code, text = run(tmp_path, monkeypatch, f"Last verified: 2020-01-01\n[b]({server}/limited)")
    assert code == 0 and "- README.md: 2020-01-01" in text and "says little" in text
