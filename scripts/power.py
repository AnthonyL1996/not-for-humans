#!/usr/bin/env python3
"""Turn the pilot's cost into a plan, and say what that plan can show.

  python3 scripts/power.py --tasks 40 --spent 18 --costs 1.10,2.00,1.15,2.25
  python3 scripts/power.py --table

--costs   mean pilot cost in USD of one run of baseline, checks, prompt, verifier
--spent   USD used by the pilot
--tasks   validated tasks that are ready

The power figures are a simulation with assumed numbers, not a measurement of any
agent. Assumptions: most tasks are nearly always or nearly never solved
(Beta(0.6, 0.6)), and the second setup shifts each task's chance by EFFECT plus
noise (sd 0.2), kept in 0..1.
"""
import argparse
import math
import random

from summarise import bootstrap, mean

BUDGET, RESERVE, MARGIN, REPEATS, MAX_REPEATS, ENOUGH = 200, 20, 1.25, 2, 5, 20
ALL, FEWER = ("baseline", "checks", "prompt", "verifier"), ("checks", "prompt")


def plan(costs, spent, tasks, budget=BUDGET):
    """The formula of PROTOCOL.md section 5. RESERVE pays for repeated faults."""
    money = budget - RESERVE - spent
    for setups in (ALL, FEWER):
        block = MARGIN * sum(costs[s] for s in setups)  # one task, one repeat, each setup
        n = min(tasks, max(0, math.floor(money / (REPEATS * block))))
        if n >= ENOUGH or n == tasks:  # fewer setups help only when money is the limit, not tasks
            break
    repeats = min(MAX_REPEATS, math.floor(money / (n * block))) if n else 0
    return {"setups": setups, "tasks": n, "repeats": repeats, "runs": n * repeats * len(setups),
            "expected_usd": n * repeats * block / MARGIN, "claim": "test" if n >= ENOUGH else "description only"}


def study(effect, tasks, repeats, level, draws, rng):
    diffs = []
    for _ in range(tasks):
        p = rng.betavariate(0.6, 0.6)
        q = min(1, max(0, p + effect + rng.gauss(0, 0.2)))
        diffs.append(mean(rng.random() < q for _ in range(repeats)) - mean(rng.random() < p for _ in range(repeats)))
    low, high = bootstrap(diffs, level, draws, rng)
    return low > 0 or high < 0, (high - low) / 2


def power(tasks, repeats, level, studies=1000, draws=500, effects=(0, 0.1, 0.2, 0.3, 0.4)):
    out = {}
    for effect in effects:
        rng = random.Random(f"power/{effect}/{tasks}/{repeats}/{level}")
        results = [study(effect, tasks, repeats, level, draws, rng) for _ in range(studies)]
        out[effect] = mean(r[0] for r in results), mean(r[1] for r in results)
    return out


def show_power(tasks, repeats, level, studies):
    found = power(tasks, repeats, level, studies)
    half = mean(h for _, h in found.values())
    print(f"| {tasks} | {repeats} | {level:.1%} | " + " | ".join(f"{hit:.0%}" for hit, _ in found.values()) + f" | {half:.2f} |")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--costs")
    ap.add_argument("--spent", type=float, default=0)
    ap.add_argument("--tasks", type=int)
    ap.add_argument("--studies", type=int, default=2000)
    ap.add_argument("--table", action="store_true")
    a = ap.parse_args()
    designs = [(20, 2, 0.975), (30, 2, 0.975), (40, 2, 0.975), (20, 2, 0.95), (40, 2, 0.95)]
    if not a.table:
        if not a.costs or a.tasks is None:
            ap.error("give --costs and --tasks, or --table")
        costs = dict(zip(ALL, map(float, a.costs.split(","))))
        if len(costs) != len(ALL):
            ap.error("--costs needs four numbers")
        p = plan(costs, a.spent, a.tasks)
        print(f"Setups: {', '.join(p['setups'])}. {p['tasks']} tasks x {p['repeats']} repeats = {p['runs']} runs, "
              f"about USD {p['expected_usd']:.0f}. Claim: {p['claim']}.\n")
        if p["tasks"] < 2:
            return
        designs = [(p["tasks"], p["repeats"], 0.975 if p["setups"] == ALL else 0.95)]
    print("| Tasks | Repeats | Interval | No effect | +10 points | +20 | +30 | +40 | Half-width |")
    print("|" + "---|" * 9)
    for d in designs:
        show_power(*d, a.studies)


if __name__ == "__main__":
    main()
