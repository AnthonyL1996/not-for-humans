#!/usr/bin/env python3
"""Recompute the isolation result from evidence/isolation/results.csv. Standard library only.

A round is the independent unit: workers in one round share a server and a moment.
"""
import collections
import csv
import pathlib
import statistics
import sys

RESULTS = pathlib.Path(__file__).resolve().parent.parent / "evidence/isolation/results.csv"
SETUPS = ("shared_parallel", "shared_reset_serial", "isolated_parallel")
WORKERS, ROUNDS, MUST_FAIL = (2, 4, 6), 20, 5  # role 5 forgot its migration
OWN_ERROR = 'UndefinedColumn: column "status" does not exist'  # what role 5 reports when it is alone


def load(path=RESULTS):
    with open(path, newline="") as f:
        rows = [{k: v if k in ("setup", "message") else float(v) if k.endswith("seconds") else int(v)
                 for k, v in r.items()} for r in csv.DictReader(f)]
    rounds = collections.defaultdict(list)
    for r in rows:
        # Derive "wrong" again from the exit code. Do not trust the column.
        wrong = (r["exit_code"] == 0) if r["role"] == MUST_FAIL else (r["exit_code"] != 0)
        if wrong != bool(r["wrong"]):
            raise ValueError(f"wrong flag does not match the exit code: {r}")
        rounds[r["setup"], r["workers"], r["round"]].append(r)
    planned = {(s, n, i) for s in SETUPS for n in WORKERS for i in range(ROUNDS)}
    if set(rounds) != planned:
        raise ValueError("rounds differ from the design")
    for (_, n, _), group in rounds.items():
        if sorted(r["role"] for r in group) != list(range(1, n + 1)):
            raise ValueError("a round lacks a worker")
    return rounds


def upper_bound(n, confidence=0.95):
    """One-sided upper limit for a rate when 0 of n were seen."""
    return 1 - (1 - confidence) ** (1 / n)


def summarise(rounds):
    out = {}
    for s in SETUPS:
        groups = {k: g for k, g in rounds.items() if k[0] == s}
        rows = [r for g in groups.values() for r in g]
        out[s] = {
            "runs": len(rows), "wrong": sum(r["wrong"] for r in rows),
            "should_pass": sum(r["role"] != MUST_FAIL for r in rows),
            "false_passes": sum(r["wrong"] for r in rows if r["role"] == MUST_FAIL),
            "blamed_on_others": sum(r["role"] == MUST_FAIL and r["message"] != OWN_ERROR for r in rows),
            "rounds": len(groups), "bad_rounds": sum(any(r["wrong"] for r in g) for g in groups.values()),
            "seconds": {}, "seconds_with_cleaning": {}, "cleaning": {},
        }
        for n in WORKERS:
            first = [g[0] for k, g in groups.items() if k[1] == n]
            out[s]["seconds"][n] = statistics.median(r["round_seconds"] for r in first)
            out[s]["cleaning"][n] = statistics.median(r["clean_seconds"] for r in first)
            out[s]["seconds_with_cleaning"][n] = statistics.median(r["round_seconds"] + r["clean_seconds"] for r in first)
    return out


def tables(result):
    lines = ["| Setup | Wrong results | Rounds with a wrong result |", "|---|---|---|"]
    lines += [f"| `{s}` | {v['wrong']} of {v['runs']} | {v['bad_rounds']} of {v['rounds']} |" for s, v in result.items()]
    lines += ["", "| Median seconds per round | 2 workers | 4 workers | 6 workers |", "|---|---|---|---|"]
    for s, v in result.items():
        lines.append(f"| `{s}` | " + " | ".join(f"{v['seconds'][n]:.2f}" for n in WORKERS) + " |")
    v = result["isolated_parallel"]
    lines.append("| `isolated_parallel`, with cleaning up | " +
                 " | ".join(f"{v['seconds_with_cleaning'][n]:.2f}" for n in WORKERS) + " |")
    return "\n".join(lines)


if __name__ == "__main__":
    result = summarise(load(pathlib.Path(sys.argv[1]) if sys.argv[1:] else RESULTS))
    print(tables(result))
    clean = result["isolated_parallel"]
    print(f"\nWrong among workers that should pass, shared_parallel: "
          f"{result['shared_parallel']['wrong']} of {result['shared_parallel']['should_pass']}")
    print(f"False passes of role {MUST_FAIL}, all setups: {sum(v['false_passes'] for v in result.values())}")
    print(f"Role {MUST_FAIL} failed because of another worker, shared_parallel: {result['shared_parallel']['blamed_on_others']} of 20")
    print(f"Upper 95% limit for 0 of {clean['rounds']} rounds: {upper_bound(clean['rounds']):.1%}")
    print(f"Median cleaning seconds at 6 workers: {clean['cleaning'][6]:.2f}")
