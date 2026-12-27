#!/usr/bin/env python3
"""How big must a difference be before 20 tasks x 3 repeats can show it?

A simulation with assumed numbers, not a measurement of any agent. Assumptions:
most tasks are nearly always or nearly never solved (Beta(0.6, 0.6)), and the
second setup shifts each task's chance by EFFECT plus noise (sd 0.2), kept in 0..1.
"""
import random
import sys

from summarise import bootstrap, mean

TASKS, REPEATS, LEVEL, STUDIES, DRAWS = 20, 3, 0.975, 1000, 500  # `power.py 4000` runs more studies


def study(effect, rng):
    diffs = []
    for _ in range(TASKS):
        p = rng.betavariate(0.6, 0.6)
        q = min(1, max(0, p + effect + rng.gauss(0, 0.2)))
        diffs.append(mean(rng.random() < q for _ in range(REPEATS)) - mean(rng.random() < p for _ in range(REPEATS)))
    low, high = bootstrap(diffs, LEVEL, DRAWS, rng)
    return low > 0 or high < 0, (high - low) / 2


if __name__ == "__main__":
    print("effect  interval excludes zero  half-width")
    for effect in (0, 0.1, 0.2, 0.3, 0.4):
        rng = random.Random(f"power/{effect}")
        results = [study(effect, rng) for _ in range(int(sys.argv[1]) if sys.argv[1:] else STUDIES)]
        print(f"{effect:6.1f}  {mean(r[0] for r in results):22.0%}  {mean(r[1] for r in results):10.2f}")
