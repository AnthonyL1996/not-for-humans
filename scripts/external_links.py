#!/usr/bin/env python3
"""Check external links and write a Markdown report. Standard library only.

ok       the server answered 2xx or 3xx
dead     404 or 410, twice
unknown  anything else: rate limits, 401/403, 5xx, timeouts, DNS or TLS errors.
         Unknown is not a failure, because it often means "this runner is blocked".

Exit code 1 only when a link is dead. Also lists pages whose date is older than
--stale-days; that does not fail the run.
"""
import argparse
import collections
import concurrent.futures
import datetime
import os
import pathlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from check import files, targets  # noqa: E402

AGENT = "Mozilla/5.0 (compatible; docs-link-check)"


def classify(status):
    if 200 <= status < 400:
        return "ok"
    return "dead" if status in (404, 410) else "unknown"


def fetch(url, timeout):
    req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "*/*"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return classify(r.status), str(r.status)
    except urllib.error.HTTPError as e:
        return classify(e.code), str(e.code)
    except Exception as e:  # DNS, TLS, timeout, reset: says nothing about the page
        return "unknown", type(e).__name__


def probe(url, timeout, pause):
    result = fetch(url, timeout)
    if result[0] != "ok":
        time.sleep(pause)
        second = fetch(url, timeout)
        if second[0] == "ok" or result[0] != second[0]:
            return second if second[0] == "ok" else ("unknown", f"{result[1]} then {second[1]}")
    return result


def collect(root):
    found = collections.defaultdict(set)
    for page in files(root, "*.md") + [root / "llms.txt"]:
        for t in targets(page.read_text()):
            if t.startswith(("http://", "https://")):
                found[t.split("#")[0]].add(page.relative_to(root).as_posix())
    return found


def by_host(urls, timeout, pause):
    """One request at a time per host."""
    hosts = collections.defaultdict(list)
    for u in urls:
        hosts[urllib.parse.urlsplit(u).netloc].append(u)

    def run(group):
        out = {}
        for i, u in enumerate(group):
            if i:
                time.sleep(pause)
            out[u] = probe(u, timeout, pause)
        return out

    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        return {u: r for part in pool.map(run, hosts.values()) for u, r in part.items()}


def stale(root, days, today):
    for page in files(root, "*.md"):
        m = re.search(r"Last verified: (\d{4}-\d\d-\d\d)", page.read_text())
        if m and (today - datetime.date.fromisoformat(m.group(1))).days > days:
            yield page.relative_to(root).as_posix(), m.group(1)


def report(results, found, old):
    count = collections.Counter(state for state, _ in results.values())
    lines = ["## External links", "",
             f"ok {count['ok']}, dead {count['dead']}, unknown {count['unknown']}", ""]
    if count["unknown"] * 2 > len(results):
        lines += ["**More than half are unknown. This run says little about the links.**", ""]
    for state in ("dead", "unknown"):
        rows = [(u, d) for u, (s, d) in sorted(results.items()) if s == state]
        if rows:
            lines += [f"### {state}", "", "| Link | Answer | Pages |", "|---|---|---|"]
            lines += [f"| {u} | {d} | {', '.join(sorted(found[u]))} |" for u, d in rows] + [""]
    lines += ["### Pages to verify again", ""]
    lines += [f"- {p}: {d}" for p, d in old] or ["none"]
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=pathlib.Path, default=pathlib.Path(__file__).resolve().parent.parent)
    ap.add_argument("--timeout", type=float, default=20)
    ap.add_argument("--pause", type=float, default=2)
    ap.add_argument("--stale-days", type=int, default=90)
    args = ap.parse_args()
    root = args.root.resolve()
    found = collect(root)
    results = by_host(sorted(found), args.timeout, args.pause)
    text = report(results, found, list(stale(root, args.stale_days, datetime.date.today())))
    print(text)
    if path := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(path, "a") as f:
            f.write(text)
    return 1 if any(s == "dead" for s, _ in results.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
