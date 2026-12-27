"""Build and read source trees through Git's index, never by following paths an agent made.

An agent can leave symlinks and Git settings behind. So its .git directory is never
used on the host, and hidden tests are put into a tree by blob id, not by writing files.
"""
import os
import pathlib
import re
import subprocess

AGENT_FILES = re.compile(r"(^|/)(CLAUDE(\.local)?\.md|AGENTS\.md|GEMINI\.md|\.mcp\.json|\.(claude|codex|cursor|gemini)(/.*)?)$")
JUNK = ["__pycache__/", "*.pyc", ".pytest_cache/", ".hypothesis/", ".ruff_cache/", ".mypy_cache/", "*.egg-info/",
        ".vite/", "node_modules", "node_modules/"]
SAFE = ["-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null", "-c", "core.quotePath=false",
        "-c", "protocol.ext.allow=never", "-c", "gc.auto=0", "-c", "maintenance.auto=false", "-c", "core.autocrlf=false"]
WHO = {"GIT_AUTHOR_NAME": "bench", "GIT_AUTHOR_EMAIL": "bench@example.com", "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z",
       "GIT_COMMITTER_NAME": "bench", "GIT_COMMITTER_EMAIL": "bench@example.com",
       "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z"}


def git(*args, cwd=None, env=None, data=None, text=True):
    clean = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    clean.update(WHO, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")
    clean.update(env or {})
    r = subprocess.run(["git", *SAFE, *map(str, args)], cwd=cwd, env=clean, input=data, capture_output=True, text=text)
    if r.returncode:
        raise RuntimeError(f"git {args[0]}: {r.stderr if text else r.stderr.decode()}")
    return r.stdout


class Store:
    """A bare clone of the project. Tree contents are dicts: path -> (mode, blob id)."""

    def __init__(self, path):
        self.path = pathlib.Path(path)

    def git(self, *args, **kw):
        return git("--git-dir", self.path, *args, **kw)

    def read(self, tree):
        out = {}
        for item in self.git("ls-tree", "-r", "-z", tree).split("\0"):
            if item:
                meta, path = item.split("\t", 1)
                mode, kind, blob = meta.split()
                if kind == "blob":  # submodules are left out
                    out[path] = (mode, blob)
        return out

    def blob(self, text):
        return self.git("hash-object", "-w", "--stdin", data=text).strip()

    def text(self, blob):
        return self.git("cat-file", "blob", blob, text=False).decode("utf-8", "replace")

    def write(self, files, dest):
        """Check `files` out into the new directory `dest`."""
        dest = pathlib.Path(dest)
        dest.mkdir(parents=True)
        index = dest.parent / f".{dest.name}.index"
        env = {"GIT_INDEX_FILE": str(index)}
        info = "".join(f"{mode} {blob}\t{path}\0" for path, (mode, blob) in files.items())
        self.git("update-index", "-z", "--index-info", env=env, data=info)
        git("--git-dir", self.path, "--work-tree", dest, "checkout-index", "-a", "-f", env=env, cwd=dest)
        index.unlink()

    def snapshot(self, folder, start):
        """Read what an agent left in `folder`, ignoring its own .git directory.

        The index begins with the start tree, so files that are tracked but also ignored are kept.
        """
        index = pathlib.Path(folder).parent / f".{pathlib.Path(folder).name}.index"
        env = {"GIT_INDEX_FILE": str(index)}
        exclude = index.with_suffix(".exclude")
        exclude.write_text("\n".join(JUNK) + "\n")
        info = "".join(f"{mode} {blob}\t{path}\0" for path, (mode, blob) in start.items())
        try:
            self.git("update-index", "-z", "--index-info", env=env, data=info)
            git("-c", f"core.excludesFile={exclude}", "--git-dir", self.path, "--work-tree", folder,
                "add", "-A", "--", ".", env=env, cwd=folder)
            return self.read(self.git("write-tree", env=env).strip())
        finally:
            exclude.unlink()
            if index.exists():
                index.unlink()


def put(files, path, entry):
    """Add a file, and drop whatever stands in its way (a file or link where a folder is needed)."""
    parts = path.split("/")
    for i in range(1, len(parts)):
        files.pop("/".join(parts[:i]), None)
    for other in [p for p in files if p.startswith(path + "/")]:
        del files[other]
    files[path] = entry


def start_tree(store, project, base, claude_md=None):
    """What the agent gets: the starting commit without agent instructions, plus the generated files."""
    files = {p: e for p, e in store.read(base).items() if not AGENT_FILES.search(p)}
    for path, text in project["files"].items():
        put(files, path, ("100644", store.blob(text)))
    if claude_md:
        put(files, "CLAUDE.md", ("100644", store.blob(claude_md)))
    return files


def graded_tree(store, project, result, fix):
    """The agent's source with the real fix's tests and test settings on top."""
    hidden = re.compile(f"(?:{project['tests']})|(?:{project['config']})")
    files = {p: e for p, e in result.items() if not hidden.search(p) and not AGENT_FILES.search(p)}
    for path, entry in store.read(fix).items():
        if hidden.search(path) and not AGENT_FILES.search(path):
            put(files, path, entry)
    for path, text in project["files"].items():
        put(files, path, ("100644", store.blob(text)))
    return files


def changed(project, before, after):
    return sorted(p for p in set(before) | set(after)
                  if before.get(p) != after.get(p) and not AGENT_FILES.search(p) and p not in project["files"])


def checkout(store, project, files, dest, with_git=True):
    """Write a tree and, for the agent, a new repository with one commit, no history and no remote."""
    store.write(files, dest)
    for path, target in project["links"].items():
        os.symlink(target, pathlib.Path(dest) / path)
    if with_git:
        git("init", "-q", "-b", "main", cwd=dest)
        ignored = JUNK + ["/" + p for p in list(project["links"]) + list(project["files"])]
        (pathlib.Path(dest) / ".git/info/exclude").write_text("\n".join(ignored) + "\n")
        git("add", "-A", cwd=dest)
        git("commit", "-q", "-m", "start", cwd=dest)
