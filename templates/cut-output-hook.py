#!/usr/bin/env python3
"""PostToolUse Bash hook that reminds agents when a command truncated its own output.

Adapted from joshp123/jjpstack (MIT): https://github.com/joshp123/jjpstack
Never blocks exploration; appends a one-line warning next to cut output so the agent
does not claim "all", "none", "clean", or "passed" from a truncated sample.
"""
import json
import re
import sys

COMMAND_START = r"(?:^|[|;&(`\n])\s*(?:command\s+|xargs\s+(?:-\S+\s+)*)?"

TRUNCATION_PATTERNS = [
    COMMAND_START + r"(head\b(?:\s+-\S+|\s+\d+)*)",
    COMMAND_START + r"(tail\b(?!\s+-[a-zA-Z]*[fF])(?:\s+-\S+|\s+\d+)*)",
    COMMAND_START + r"(sed\s+(?:-[a-zA-Z]+\s+)*-[a-zA-Z]*n\b(?:\s+'[^']{0,40}'|\s+\"[^\"]{0,40}\"|\s+[^\s|;&]{1,40})?)",
    COMMAND_START + r"(cut\s+(?:-\S+\s+)*-[cb]\s*\S+)",
    COMMAND_START + r"((?:grep|egrep|fgrep|rg)\s+(?:[^|;&\n]*?\s)?-[a-zA-Z]*v[a-zA-Z]*\b)",
    COMMAND_START + r"((?:grep|egrep|fgrep|rg)\s+(?:[^|;&\n]*?\s)?--invert-match\b)",
    COMMAND_START + r"((?:grep|egrep|fgrep|rg)\s+(?:[^|;&\n]*?\s)?(?:-[a-zA-Z]*m\s*\d+|--max-count[= ]\d+))",
    COMMAND_START + r"(awk\s+(?:-\S+\s+\S+\s+)*'[^']*\bNR\s*(?:[<>=!%]|==)[^']{0,30})",
    r"(2>\s*/dev/null)",
    r"(\|\|\s*(?:true|:)(?=\s|;|$|\)))",
]


def detect_truncations(command: str) -> list[str]:
    found: list[str] = []
    for pattern in TRUNCATION_PATTERNS:
        for match in re.finditer(pattern, command):
            way = " ".join(match.group(1).split())[:40]
            if way not in found:
                found.append(way)
    return found


def main() -> None:
    event = json.load(sys.stdin)
    if event.get("tool_name") != "Bash":
        return
    command = (event.get("tool_input") or {}).get("command") or ""
    ways = detect_truncations(command)
    if not ways:
        return
    reminder = (
        "Cut output (" + ", ".join(ways[:5]) + "): you are reading a sample, and what it hid looks "
        "identical to what isn't there. Before claiming all, none, clean, or passed, verify the full "
        "count, exit code, or complete file."
    )
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": reminder}}))


if __name__ == "__main__":
    main()
