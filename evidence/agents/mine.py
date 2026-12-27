"""Turn merged changes into tasks: find them, prove their tests, and write an instruction to review."""
import json
import os
import pathlib
import re
import shutil
import tempfile
import time
import urllib.error
import urllib.request

import trees

SKIP = re.compile(r"\b(bump|release|deps|revert|changelog)\b", re.I)
CLOSES = re.compile(r"\b(?:fix(?:e[sd])?|close[sd]?|resolve[sd]?)\b[:\s]+(?:[\w./-]*#|https?://\S+/issues/)(\d+)", re.I)
NUMBER = re.compile(r"\(#(\d+)\)|pull request #(\d+)")
NAMES = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]{5,}\b")
MAX_SOURCES = 6


def candidates(store, project, since, until):
    """Newest first: one-parent-line changes with a test file and a few source files."""
    source, tests, runnable = (re.compile(project[k]) for k in ("source", "tests", "test_files"))
    out = store.git("log", "--first-parent", "-m", f"--since={since}", f"--until={until}",
                    "--format=%x01%H%x02%P%x02%cs%x02%s", "--name-only", "HEAD")
    for chunk in out.split("\x01")[1:]:
        head, *names = [line for line in chunk.split("\n") if line]
        fix, parents, date, subject = head.split("\x02")
        sources = [n for n in names if source.search(n) and not tests.search(n)]
        run = [n for n in names if runnable.search(n)]
        if parents and sources and run and len(sources) <= MAX_SOURCES and not SKIP.search(subject):
            yield {"fix": fix, "base": parents.split()[0], "date": date, "subject": subject,
                   "sources": sources, "test_files": run}


def why(text):
    """The lines that name a failure, else the end of the output."""
    text = re.sub(r"\x1b\[[0-9;]*m", "", text)
    lines = [line.strip()[:160] for line in text.splitlines() if re.search(r"\bFAIL(ED|URE)?\b|^ERROR|error TS|SyntaxError", line)]
    return " / ".join(lines[:4]) or text.strip()[-200:]


def validate(sandbox, store, name, project, found, work):
    """None if the task is usable, else the reason. Every state is built from scratch."""
    fix_tree = store.read(found["fix"])
    run = [p for p in found["test_files"] if p in fix_tree]
    if not run:
        return "its test files no longer exist after the change"
    found["test_files"] = run
    start = trees.start_tree(store, project, found["base"])
    solved = trees.start_tree(store, project, found["fix"])  # the real fix with its own tests

    def outcome(files, command):
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            tree = pathlib.Path(tmp) / "tree"
            trees.checkout(store, project, files, tree)
            code, out, err, late = sandbox.run(name, ["sh", "-c", command], tree, 1500)
            return (124 if late else code), why(out + err)

    verify = verify_command(project, found)
    for attempt in (1, 2):
        code, _ = outcome(trees.graded_tree(store, project, start, found["fix"]), verify)
        if code in (0, 124):
            return f"its tests do not fail before the change (exit {code}, try {attempt})"
        code, tail = outcome(trees.graded_tree(store, project, fix_tree, found["fix"]), verify)
        if code:
            return f"its tests do not pass after the change (exit {code}, try {attempt}): {tail}"
    for label, files in (("the starting commit", start), ("the real fix", solved)):
        for check in project["checks"]:
            code, tail = outcome(files, check)
            if code:
                return f"check fails on {label} (exit {code}): {check}: {tail}"
    return None


def verify_command(project, task):
    return project["verify"] + " " + " ".join("'" + p.replace("'", "'\\''") + "'" for p in task["test_files"])


# --- the instruction ---------------------------------------------------------------------
class NoAnswer(Exception):
    """GitHub could not be asked. That is not the same as "there is no such issue"."""


def github(path, opener=urllib.request.urlopen, sleep=time.sleep):
    """An issue or pull request, or None if it does not exist.

    Anonymous: 60 requests an hour. With GITHUB_TOKEN (read-only is enough): 5000. At the limit, wait for the reset.
    """
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "nfh-bench"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    for _ in range(3):
        try:
            with opener(urllib.request.Request(f"https://api.github.com/repos/{path}", headers=headers), timeout=20) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                return None
            if e.code in (403, 429) and e.headers.get("x-ratelimit-remaining") == "0":
                wait = max(5, min(3700, int(e.headers.get("x-ratelimit-reset") or 0) - int(time.time()) + 5))
                print(f"\nGitHub's hourly limit is reached; waiting {wait // 60 + 1} minutes. GITHUB_TOKEN raises the limit.",
                      flush=True)
                sleep(wait)
                continue
            raise NoAnswer(f"GitHub answered {e.code}") from None
        except (OSError, ValueError) as e:
            raise NoAnswer(f"GitHub did not answer ({type(e).__name__})") from None
    raise NoAnswer("GitHub's limit did not reset")


def describe(store, project, found, fetch=github):
    """(text, where it is from)"""
    try:
        return ask(store, project, found, fetch)
    except NoAnswer as e:
        print(f"\nWARNING: {e}. The commit message is used instead; it often describes the fix.", flush=True)
        return store.git("log", "-1", "--format=%B", found["fix"]).strip(), f"commit message, because {e}"


def ask(store, project, found, fetch):
    """Issue text if the change closes an issue, else the pull request, else the commit message."""
    slug = project["repo"].split("github.com/")[-1]
    message = store.git("log", "-1", "--format=%B", found["fix"]).strip()
    match = NUMBER.search(found["subject"])
    pull = fetch(f"{slug}/pulls/{next(filter(None, match.groups()))}") if match else None
    text, source = message, "commit message"
    if pull:
        text, source = f"{pull['title']}\n\n{pull.get('body') or ''}", pull["html_url"]
    closed = CLOSES.search(text) or CLOSES.search(message)
    issue = fetch(f"{slug}/issues/{closed.group(1)}") if closed else None
    if issue:
        text, source = f"{issue['title']}\n\n{issue.get('body') or ''}", issue["html_url"]
    return text, source


def lines_of(store, before, after, paths):
    """Lines that the real change added to `paths`."""
    old, new = store.read(before), store.read(after)
    added = set()
    for p in paths:
        was = set(store.text(old[p][1]).splitlines()) if p in old else set()
        if p in new:
            added |= {line.strip() for line in store.text(new[p][1]).splitlines() if line not in was}
    return {line for line in added if len(line) >= 12}


def clean(text, slug, solution):
    """Remove what would hand over the fix. A person still has to read the result."""
    text = re.sub(r"<!--.*?-->", "", text.replace("\r\n", "\n"), flags=re.S)
    text = re.sub(r"^(co-authored-by|signed-off-by|generated with).*$", "", text, flags=re.I | re.M)

    def block(m):
        return "" if m.group(1) in ("diff", "patch") or any(s in m.group(0) for s in solution) else m.group(0)
    text = re.sub(r"^```(\w*)[^\n]*\n.*?^```[ \t]*$", block, text, flags=re.S | re.M)
    text = "\n".join(line for line in text.split("\n") if not any(s in line for s in solution))
    text = re.sub(rf"https?://(?:www\.)?github\.com/{re.escape(slug)}\S*", "[link removed]", text)
    text = re.sub(r"\(#\d+\)", "", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def warnings(store, project, found, instruction):
    """Hints for the reviewer: leaked names, and names the hidden tests need but nobody mentions."""
    base = store.read(found["base"])
    known = set()
    for path in base:
        if re.search(project["source"], path):
            known |= set(NAMES.findall(store.text(base[path][1])))
    fix = {n for line in lines_of(store, found["base"], found["fix"], found["sources"]) for n in NAMES.findall(line)} - known
    test = {n for line in lines_of(store, found["base"], found["fix"], found["test_files"]) for n in NAMES.findall(line)}
    said = set(NAMES.findall(instruction))
    out = []
    if fix & said:
        out.append("new in the real fix and mentioned here, is that fair? " + ", ".join(sorted(fix & said)[:12]))
    if (fix & test) - said:
        out.append("the hidden tests use these new names, but the text does not mention them: "
                   + ", ".join(sorted((fix & test) - said)[:12]))
    if len(instruction) < 120:
        out.append("very short: does it say enough to solve the task?")
    return out


def make_task(store, name, project, found, folder, fetch=github):
    text, source = describe(store, project, found, fetch)
    solution = lines_of(store, found["base"], found["fix"], found["sources"])
    instruction = clean(text, project["repo"].split("github.com/")[-1], solution)
    folder = pathlib.Path(folder)
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    (folder / "instruction.md").write_text(instruction + "\n")
    task = {"id": folder.name, "project": name, "origin": project["origin"], "set": project["set"], "text_from": source,
            "verify": verify_command(project, found),
            "warnings": warnings(store, project, found, instruction) + (
                [] if source.startswith("http") else [f"taken from the {source}: does it give the fix away?"]),
            "approved_sha256": None, **found}
    (folder / "task.json").write_text(json.dumps(task, indent=2) + "\n")
    return task
