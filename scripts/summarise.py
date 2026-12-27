#!/usr/bin/env python3
"""Summarise a results CSV (evidence/schema.json). Standard library only.

  python3 scripts/summarise.py results.csv --expect-tasks 20 [--exclude-task ID ...]

The task is the unit. Repeats are averaged within a task and setup, setups are
compared within a task, and the bootstrap resamples tasks, not runs.
"""
import argparse
import collections
import csv
import json
import math
import pathlib
import random
import re
import sys

SCHEMA = pathlib.Path(__file__).resolve().parent.parent / "evidence/schema.json"
BASELINE = "one_agent"
METRICS = ["accepted", "cost_usd", "tokens", "tokens_uncached", "wall_seconds", "rework_rounds", "review_minutes"]


class BadData(Exception):
    pass


def convert(value, name, spec):
    kinds = spec.get("type", "string")
    kinds = kinds if isinstance(kinds, list) else [kinds]
    if value == "" and "null" in kinds:
        return None
    try:
        if "boolean" in kinds:
            out = {"true": True, "false": False}[value]
        elif "integer" in kinds:
            out = int(value)
        elif "number" in kinds:
            out = float(value)
            if not math.isfinite(out):
                raise ValueError
        else:
            out = value
    except (KeyError, ValueError):
        raise BadData(f"{name}: {value!r} is not {'/'.join(kinds)}") from None
    if "enum" in spec and out not in spec["enum"]:
        raise BadData(f"{name}: {value!r} is not one of {spec['enum']}")
    if "minimum" in spec and out < spec["minimum"]:
        raise BadData(f"{name}: {value} is below {spec['minimum']}")
    if "maximum" in spec and out > spec["maximum"]:
        raise BadData(f"{name}: {value} is above {spec['maximum']}")
    if "pattern" in spec and not re.search(spec["pattern"], out):
        raise BadData(f"{name}: {value!r} does not match {spec['pattern']}")
    return out


def load(path):
    props = json.loads(SCHEMA.read_text())["properties"]
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        if set(reader.fieldnames or []) != set(props):
            raise BadData(f"columns differ from schema: {set(reader.fieldnames or []) ^ set(props)}")
        rows = []
        for raw in reader:
            line = reader.line_num
            if None in raw or None in raw.values():
                raise BadData(f"line {line}: wrong number of cells")
            try:
                row = {k: convert(raw[k], k, props[k]) for k in props}
            except BadData as e:
                raise BadData(f"line {line}: {e}") from None
            if row["accepted"] and (row["status"] != "completed" or row["verify_exit"] != 0):
                raise BadData(f"line {line}: accepted without a completed run and verify_exit 0")
            if row["tokens"] > row["token_budget"] and row["status"] != "budget_exhausted":
                raise BadData(f"line {line}: {row['tokens']} tokens is over the budget, but status is {row['status']}")
            if row["tokens_cached"] > row["tokens"]:
                raise BadData(f"line {line}: tokens_cached is more than tokens")
            row["tokens_uncached"] = row["tokens"] - row["tokens_cached"]
            rows.append(row)
    if not rows:
        raise BadData("no rows")
    if len({r["run_id"] for r in rows}) != len(rows):
        raise BadData("run_id is not unique")
    if len({r["synthetic"] for r in rows}) != 1:
        raise BadData("synthetic and real rows are mixed")
    check_attempts(rows)
    return rows


def check_attempts(rows):
    """Attempts of a repeat run 1..k, and only a fault outside the setup allows another."""
    repeats = collections.defaultdict(dict)
    for r in rows:
        key = f"{r['task_id']}/{r['setup']} repeat {r['repeat']}"
        if r["attempt"] in repeats[key]:
            raise BadData(f"{key}: attempt {r['attempt']} appears twice")
        repeats[key][r["attempt"]] = r["status"]
    for key, attempts in repeats.items():
        if sorted(attempts) != list(range(1, len(attempts) + 1)):
            raise BadData(f"{key}: attempts {sorted(attempts)} do not count up from 1. Keep every row")
        if any(attempts[n] != "infra_error" for n in range(1, len(attempts))):
            raise BadData(f"{key}: run again although an earlier attempt was not an infra_error")


def cells(rows, min_repeats):
    """{task: {setup: [runs]}}. infra_error rows are left out, everything else counts."""
    setups = json.loads(SCHEMA.read_text())["properties"]["setup"]["enum"]
    out = collections.defaultdict(lambda: {s: {} for s in setups})
    for r in rows:
        cell = out[r["task_id"]][r["setup"]]
        if r["status"] == "infra_error":
            continue
        cell[r["repeat"]] = r
    problems = []
    for task, by_setup in sorted(out.items()):
        repeats = {s: sorted(c) for s, c in by_setup.items()}
        most = max(min_repeats, *(max(n, default=0) for n in repeats.values()))
        if any(n != list(range(1, most + 1)) for n in repeats.values()):
            problems.append(f"{task}: valid repeats {repeats}, expected 1 to {most} in each setup")
        for field in ("token_budget", "base_sha", "model"):
            if len({r[field] for c in by_setup.values() for r in c.values()}) > 1:
                problems.append(f"{task}: {field} differs between runs")
    if problems:
        raise BadData("incomplete or unequal tasks (fix, or --exclude-task and report it):\n  "
                      + "\n  ".join(problems))
    return {t: {s: list(c.values()) for s, c in b.items()} for t, b in out.items()}


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs)


def quantile(sorted_xs, q):
    pos = q * (len(sorted_xs) - 1)
    lo = math.floor(pos)
    hi = min(lo + 1, len(sorted_xs) - 1)
    return sorted_xs[lo] + (sorted_xs[hi] - sorted_xs[lo]) * (pos - lo)


def bootstrap(values, level, draws, rng):
    """Percentile interval of the mean; `values` holds one number per task."""
    n = len(values)
    means = sorted(mean(rng.choices(values, k=n)) for _ in range(draws))
    return quantile(means, (1 - level) / 2), quantile(means, (1 + level) / 2)


def summarise(rows, level=0.975, draws=10_000, seed=1, min_repeats=3):
    data = cells(rows, min_repeats)
    tasks = sorted(data)
    if len(tasks) < 2:
        raise BadData("need at least two tasks")
    setups = list(data[tasks[0]])
    out = {"synthetic": rows[0]["synthetic"], "tasks": len(tasks), "level": level, "seed": seed,
           "runs": sum(len(c) for b in data.values() for c in b.values()),
           "over_budget": sum(r["tokens"] > r["token_budget"] for t in data.values() for c in t.values() for r in c),
           "infra_errors": sum(r["status"] == "infra_error" for r in rows),
           "setups": {}, "differences": []}
    for s in setups:
        runs = [r for t in tasks for r in data[t][s]]
        accepted = sum(r["accepted"] for r in runs)
        out["setups"][s] = {m: mean(mean(r[m] for r in data[t][s]) for t in tasks) for m in METRICS}
        out["setups"][s]["cost_per_accepted"] = (
            sum(r["cost_usd"] for r in runs) / accepted if accepted else None)
    for s in setups:
        if s == BASELINE:
            continue
        for m in METRICS:
            diffs = [mean(r[m] for r in data[t][s]) - mean(r[m] for r in data[t][BASELINE]) for t in tasks]
            low, high = bootstrap(diffs, level, draws, random.Random(f"{seed}/{s}/{m}"))
            out["differences"].append({"setup": s, "metric": m, "difference": mean(diffs),
                                       "low": low, "high": high, "same_in_all_tasks": len(set(diffs)) == 1})
    return out


def show(result, excluded, expected):
    lines = []
    if result["synthetic"]:
        lines += ["**SYNTHETIC DATA. Made up to test this script. Not a result.**", ""]
    lines += [f"{result['tasks']} tasks, {result['runs']} valid runs, {result['infra_errors']} infra errors left out. "
              f"{result['over_budget']} runs ended over budget. "
              f"{result['level']:.1%} intervals from a bootstrap over tasks, seed {result['seed']}."]
    if expected is None:
        lines += ["The number of tasks was not checked (--expect-tasks)."]
    if excluded:
        lines += [f"Excluded by hand: {', '.join(excluded)}."]
    lines += ["", "| Setup | " + " | ".join(METRICS) + " | cost_per_accepted |", "|---" * (len(METRICS) + 2) + "|"]
    for s, v in result["setups"].items():
        cost = v["cost_per_accepted"]
        lines.append(f"| {s} | " + " | ".join(f"{v[m]:.3g}" if v[m] < 1000 else f"{v[m]:.0f}" for m in METRICS)
                     + f" | {'none accepted' if cost is None else f'{cost:.3g}'} |")
    lines += ["", f"| Compared with {BASELINE} | Metric | Difference | Low | High |", "|---|---|---|---|---|"]
    for d in result["differences"]:
        role = " (primary)" if d["metric"] == "accepted" else ""
        note = " (same in all tasks: the interval means nothing)" if d["same_in_all_tasks"] else ""
        lines.append(f"| {d['setup']} | {d['metric']}{role} | {d['difference']:+.3g} | {d['low']:+.3g} | {d['high']:+.3g}{note} |")
    lines += ["", "Only `accepted` is a planned comparison. Read the other rows as description."]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv", type=pathlib.Path)
    ap.add_argument("--exclude-task", action="append", default=[], metavar="ID")
    ap.add_argument("--expect-tasks", type=int, metavar="N", help="planned tasks, counting excluded ones")
    ap.add_argument("--level", type=float, default=0.975, help="0.975 because two setups are compared")
    ap.add_argument("--draws", type=int, default=10_000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--min-repeats", type=int, default=3)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    try:
        rows = load(a.csv)
        found = {r["task_id"] for r in rows}
        if a.expect_tasks is not None and len(found) != a.expect_tasks:
            raise BadData(f"found {len(found)} tasks, expected {a.expect_tasks}. Missing tasks need a row or an explanation")
        if unknown := set(a.exclude_task) - found:
            raise BadData(f"no such task: {', '.join(sorted(unknown))}")
        rows = [r for r in rows if r["task_id"] not in a.exclude_task]
        if not rows:
            raise BadData("every task was excluded")
        result = summarise(rows, a.level, a.draws, a.seed, a.min_repeats)
    except (BadData, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(json.dumps(result | {"excluded": a.exclude_task}, indent=2) if a.json else show(result, a.exclude_task, a.expect_tasks))
    return 0


if __name__ == "__main__":
    sys.exit(main())
