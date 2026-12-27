"""Where commands run. Docker for everything real; the host variant exists for this repository's own tests."""
import os
import pathlib
import platform
import shlex
import shutil
import signal
import subprocess

HERE = pathlib.Path(__file__).resolve().parent
NETWORK, PROXY = "nfh-bench", "nfh-bench-proxy"
# Settings that keep the owner's own Claude Code setup and optional services out of every run.
QUIET = {
    "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "DISABLE_AUTOUPDATER": "1",
    "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1", "ENABLE_CLAUDEAI_MCP_SERVERS": "false",
    "CLAUDE_CODE_DISABLE_ARTIFACT": "1", "CLAUDE_CODE_DISABLE_OFFICIAL_MARKETPLACE_AUTOINSTALL": "1",
    "CLAUDE_CODE_MAX_RETRIES": "4", "BASH_DEFAULT_TIMEOUT_MS": "900000", "BASH_MAX_TIMEOUT_MS": "1200000",
}


class Trouble(Exception):
    """A problem to show to the person, without a traceback."""


def finish(process, data, timeout, stop):
    """Wait; on timeout ask politely, so that Claude Code can still report its cost."""
    try:
        out, err = process.communicate(data, timeout=timeout)
        return process.returncode, out, err, False
    except subprocess.TimeoutExpired:
        stop(signal.SIGINT)
        try:
            out, err = process.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            stop(signal.SIGKILL)
            out, err = process.communicate()
        return process.returncode, out, err, True


class Docker:
    work, bench, home = "/work", "/bench", "/home/agent"

    def __init__(self, version, gateway=False):
        self.version, self.gateway = version, gateway

    def login(self, secret):
        """(settings, name of the credential to pass in). With the gateway, the container gets no credential."""
        if self.gateway:
            return {"ANTHROPIC_BASE_URL": f"http://{PROXY}:3128", "ANTHROPIC_API_KEY": "held-by-the-gateway",
                    "NO_PROXY": PROXY}, None
        return {}, secret

    @staticmethod
    def call(*args, ok=False, **kw):
        r = subprocess.run(["docker", *args], capture_output=True, text=True, **kw)
        if r.returncode and not ok:
            raise Trouble(f"docker {args[0]} failed: {r.stderr.strip()[-800:]}")
        return r

    def image(self, name):
        return f"nfh-bench:{name}-{self.version}"

    def ready(self):
        if not shutil.which("docker"):
            raise Trouble("Docker is not installed. On a Mac: Docker Desktop, OrbStack or Colima. Then run this again.")
        r = self.call("info", "--format", "{{.OSType}}/{{.Architecture}}", ok=True)
        if r.returncode:
            raise Trouble("Docker is installed but not running. Start it, then run this again.")
        return r.stdout.strip()

    def has_image(self, name):
        return self.call("image", "inspect", self.image(name), ok=True).returncode == 0

    def build(self, name, project, source):
        """Dependencies need the internet, so they are installed now, before any agent runs."""
        folder = pathlib.Path(source)
        for f in ("Dockerfile", "proxy.py", "gateway.py", "mock_api.py"):
            shutil.copy(HERE / f, folder / f)
        (folder / "setup.sh").write_text("\n".join(project["setup"]) + "\n")
        args = ["docker", "build", "-t", self.image(name), "--build-arg", f"CLAUDE_VERSION={self.version}",
                "--build-arg", f"APT={project.get('apt', '')}"]
        args += shlex.split(os.environ.get("BENCH_BUILD_ARGS", ""))  # for example a proxy or another base image
        if subprocess.run([*args, str(folder)]).returncode:
            raise Trouble(f"Building the image for {name} failed; see above.")

    def open_network(self, name):
        """An internal network without a route out, and a proxy on it that only reaches the model API."""
        if self.call("network", "inspect", NETWORK, ok=True).returncode:
            self.call("network", "create", "--internal", NETWORK)
        running = self.call("ps", "-q", "--filter", f"name=^{PROXY}$").stdout.strip()
        if not running:
            self.call("rm", "-f", PROXY, ok=True)
            way_out = ["proxy.py", "api.anthropic.com"]
            key = []
            if self.gateway:
                way_out, key = ["gateway.py", "https://api.anthropic.com"], ["-e", "ANTHROPIC_API_KEY"]
            self.call("run", "-d", "--name", PROXY, "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
                      "--user", "65534:65534", *key, self.image(name), "python3", f"/opt/bench/{way_out[0]}", way_out[1])
            self.call("network", "connect", NETWORK, PROXY)

    def close_network(self):
        self.call("rm", "-f", PROXY, ok=True)
        self.call("network", "rm", NETWORK, ok=True)

    def command(self, project, command, tree, home=None, bench=None, secret=None, env=None, network=False, label="x"):
        args = ["docker", "run", "--rm", "-i", "--init", "--name", label, "--cap-drop", "ALL",
                "--security-opt", "no-new-privileges", "--pids-limit", "4096", "--memory", "6g",
                "--user", f"{os.getuid()}:{os.getgid()}", "-v", f"{tree}:{self.work}", "-w", self.work]
        if network:
            # The dead DNS server keeps names from leaking out; Docker still answers for the proxy's own name.
            args += ["--network", NETWORK, "--dns", "127.0.0.1"]
            if not self.gateway:
                args += ["-e", f"HTTPS_PROXY=http://{PROXY}:3128"]
        else:
            args += ["--network", "none"]
        if home:
            args += ["-v", f"{home}:{self.home}"]
        else:
            args += ["--tmpfs", f"{self.home}:mode=1777"]
        if bench:
            args += ["-v", f"{bench}:{self.bench}:ro"]
        for key, value in dict(env or {}, HOME=self.home, USER="agent", LOGNAME="agent", CI="1").items():
            args += ["-e", f"{key}={value}"]
        if secret:
            args += ["-e", secret]  # name only: the value comes from this process and shows up in no command line
        return [*args, self.image(project), *command]

    def run(self, project, command, tree, timeout, stdin="", label="nfh-bench-run", **kw):
        self.call("rm", "-f", label, ok=True)
        p = subprocess.Popen(self.command(project, command, tree, label=label, **kw), stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace")
        try:
            return finish(p, stdin, timeout, lambda s: self.call("kill", "-s", signal.Signals(s).name, label, ok=True))
        finally:
            self.call("rm", "-f", label, ok=True)


class Host:
    """No isolation. For tests with a stub only: bench.py refuses it without BENCH_TEST_HOST=1."""

    def __init__(self, version, path=None):
        self.version, self.path = version, path or os.environ["PATH"]

    def ready(self):
        return f"host/{platform.machine()}"

    def login(self, secret):
        return {}, secret

    def has_image(self, name):
        return True

    def open_network(self, name):
        pass

    def close_network(self):
        pass

    def run(self, project, command, tree, timeout, stdin="", home=None, bench=None, secret=None, env=None,
            network=False, label=""):
        environment = dict(env or {}, PATH=self.path, HOME=str(home or tree), CI="1", PYTHONDONTWRITEBYTECODE="1")
        if secret and secret in os.environ:
            environment[secret] = os.environ[secret]
        p = subprocess.Popen([str(c) for c in command], cwd=tree, env=environment, stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
        return finish(p, stdin, timeout, lambda s: os.killpg(p.pid, s))
