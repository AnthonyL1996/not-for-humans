#!/usr/bin/env python3
"""Repository checks. Standard library only.

  python3 scripts/check.py            run all checks
  python3 scripts/check.py links svg  run some
  python3 scripts/check.py --list     list the checks that AGENTS.md may name
"""
import argparse
import datetime
import pathlib
import re
import sys
import xml.etree.ElementTree as ET

LINE_LIMIT = 100
CHECKS = {}

# Numbers and versions that go stale: 24 points, 1.2, 15x, 20%, v2, licence names.
VOLATILE = re.compile(
    r"\d+(?:\.\d+)?\s?%|\bv?\d+\.\d+|\b\d+(?:\.\d+)?[x×]\b|\bv\d+\b|\b\d{2,}\b"
    r"|\b(?:MIT|Apache-2\.0|MPL-2\.0|ISC|ELv2|BUSL-1\.1)\b")
SECRETS = re.compile(
    r"AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{36}|github_pat_\w{22,}|sk-[A-Za-z0-9_-]{20,}"
    r"|xox[abpr]-[\w-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|postgres(?:ql)?://[^\s:/@]+:[^\s@]+@")


def check(name):
    def register(fn):
        CHECKS[name] = fn
        return fn
    return register


def files(root, *patterns):
    skip = {".git", "node_modules", ".venv", ".worktree-db", "__pycache__", ".pytest_cache", ".hypothesis"}
    return sorted(p for pat in patterns for p in root.rglob(pat)
                  if p.is_file() and not skip & set(p.relative_to(root).parts))


def without_code(text):
    text = re.sub(r"^ *```.*?^ *```", "", text, flags=re.S | re.M)
    return re.sub(r"`[^`\n]*`", "", text)


def targets(text):
    text = without_code(text)
    yield from re.findall(r"\]\(<?([^)\s>]+)", text)
    for value in re.findall(r'(?:src|srcset|href)="([^"]+)"', text):
        yield value


def anchors(text):
    seen = set()
    for heading in re.findall(r"^#+ (.+)$", re.sub(r"^ *```.*?^ *```", "", text, flags=re.S | re.M), re.M):
        slug = re.sub(r"[^\w\- ]", "", re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading).lower()).replace(" ", "-")
        n, base = 1, slug
        while slug in seen:
            slug, n = f"{base}-{n}", n + 1
        seen.add(slug)
    return seen


def linked(root, page):
    """Repository files that `page` links to."""
    out = set()
    for t in targets(page.read_text()):
        if not re.match(r"[a-z]+:|#", t):
            out.add((page.parent / t.split("#")[0]).resolve())
    return out


def pages(root):
    """Everything a reader should find through the index."""
    study = root / "evidence/agents/study"  # written by bench.py plan
    return [p for p in files(root, "*.md") if p != root / "README.md" and study not in p.parents]


@check("links")
def links(root):
    for page in files(root, "*.md") + [root / "llms.txt"]:
        for t in targets(page.read_text()):
            if re.match(r"[a-z]+:", t):
                continue
            path, _, anchor = t.partition("#")
            target = (page.parent / path).resolve() if path else page
            if not target.exists():
                yield f"{page.relative_to(root)}: dead link {t}"
            elif not target.is_relative_to(root):
                yield f"{page.relative_to(root)}: link leaves the repository: {t}"
            elif anchor and target.suffix == ".md" and anchor not in anchors(target.read_text()):
                yield f"{page.relative_to(root)}: no heading for {t}"


@check("svg")
def svg(root):
    used = {t for page in files(root, "*.md") for t in linked(root, page)}
    for f in files(root, "*.svg"):
        rel = f.relative_to(root)
        try:
            ET.parse(f)
        except ET.ParseError as e:
            yield f"{rel}: not valid XML: {e}"
        for a, b in (("-light", "-dark"), ("-dark", "-light")):
            if a in f.stem and not f.with_name(f.name.replace(a, b)).exists():
                yield f"{rel}: no {b[1:]} version"
        if f.resolve() not in used:
            yield f"{rel}: not used by any page"


@check("index")
def index(root):
    for name in ("README.md", "llms.txt"):
        listed = linked(root, root / name)
        for page in pages(root):
            if page.resolve() not in listed:
                yield f"{page.relative_to(root)}: not linked from {name}"


@check("length")
def length(root):
    for page in files(root, "*.md"):
        n = len(page.read_text().splitlines())
        if n > LINE_LIMIT:
            yield f"{page.relative_to(root)}: {n} lines, limit {LINE_LIMIT}"


@check("dates")
def dates(root):
    tomorrow = datetime.date.today() + datetime.timedelta(days=1)  # time zones
    for page in files(root, "*.md") + [root / "llms.txt"]:
        rel, text = page.relative_to(root), page.read_text()
        found = re.findall(r"Last verified:? (\S+)", without_code(text))
        for value in found:
            try:
                if datetime.date.fromisoformat(value.rstrip(".;,")) > tomorrow:
                    yield f"{rel}: date {value} is in the future"
            except ValueError:
                yield f"{rel}: '{value}' is not a YYYY-MM-DD date"
        prose = re.sub(r"\]\([^)]*\)|https?://\S+|^#+ .*|^\s*\d+\. ", "]", without_code(text), flags=re.M)
        hit = VOLATILE.search(prose)
        if hit and not found and rel.as_posix() != "AGENTS.md":
            yield f"{rel}: has a number, version or licence ({hit.group()!r}) but no 'Last verified' date"


@check("basis")
def basis(root):
    """Rules in 02 and 03 state what they rest on and where they stop."""
    for page in files(root, "*.md"):
        rel = page.relative_to(root).as_posix()
        if rel.startswith(("02-", "03-")) and not re.search(
                r"^\| Rule \| Basis \| Does not apply when \|$", page.read_text(), re.M):
            yield f"{rel}: no 'Rule | Basis | Does not apply when' table"


@check("rules")
def rules(root):
    """Each rule in AGENTS.md names a check or is marked as human judgement."""
    text = (root / "AGENTS.md").read_text()
    bullets = re.findall(r"^- .+(?:\n  .+)*", text, re.M)
    if not bullets:
        yield "AGENTS.md: no rules found"
    named = set()
    for b in bullets:
        names = re.findall(r"check: `(\w+)`", b)
        named.update(names)
        if not names and "human judgement" not in b:
            yield f"AGENTS.md: neither a check nor human judgement: {b[:60]}"
        for n in names:
            if n not in CHECKS:
                yield f"AGENTS.md: unknown check {n}"
    for n in sorted(set(CHECKS) - named):
        yield f"AGENTS.md: check {n} belongs to no rule"


@check("secrets")
def secrets(root):
    for f in files(root, "*"):
        if f.suffix in {".pyc", ".png"}:
            continue
        for m in SECRETS.finditer(f.read_text(errors="replace")):
            line = f.read_text(errors="replace")[:m.start()].count("\n") + 1
            yield f"{f.relative_to(root)}:{line}: looks like a credential"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--root", type=pathlib.Path, default=pathlib.Path(__file__).resolve().parent.parent)
    args = ap.parse_args()
    if args.list:
        print("\n".join(CHECKS))
        return 0
    if unknown := set(args.names) - set(CHECKS):
        ap.error(f"unknown check: {', '.join(sorted(unknown))}")
    root, failed = args.root.resolve(), 0
    for name in args.names or CHECKS:
        problems = list(CHECKS[name](root))
        failed += len(problems)
        print(f"{'FAIL' if problems else 'ok  '} {name}")
        for p in problems:
            print(f"     {p}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
