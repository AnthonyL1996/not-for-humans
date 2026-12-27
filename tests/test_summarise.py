"""All numbers here are SYNTHETIC. They test the arithmetic, not any agent."""
import csv
import math
import pathlib
import subprocess
import sys

import numpy as np
import pytest

import summarise

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIXTURE = ROOT / "tests/fixtures/synthetic-results.csv"


def diff(result, setup, metric):
    return next(d for d in result["differences"] if (d["setup"], d["metric"]) == (setup, metric))


def write(path, rows):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return path


@pytest.fixture
def raw():
    with open(FIXTURE, newline="") as f:
        return list(csv.DictReader(f))


def make(effects, repeats=3):
    """Rows where one_agent always fails and agent_verifier follows `effects` per task."""
    base = summarise.load(FIXTURE)[0]
    return [base | {"task_id": f"synthetic-{i}", "setup": s, "repeat": r,
                    "accepted": s == "agent_verifier" and bool(e), "status": "completed", "verify_exit": 0}
            for i, e in enumerate(effects) for s in ("one_agent", "agent_verifier", "three_parallel")
            for r in range(1, repeats + 1)]


def test_known_differences():
    out = summarise.summarise(summarise.load(FIXTURE))
    assert out["tasks"] == 4 and out["runs"] == 36
    assert out["setups"]["one_agent"]["accepted"] == 0.25
    assert diff(out, "agent_verifier", "accepted")["difference"] == 0.5
    assert diff(out, "three_parallel", "accepted")["difference"] == 0.5
    # three_parallel per task: +1, +1, -1, +1, so its interval must reach below zero
    assert diff(out, "three_parallel", "accepted")["low"] < 0
    # 12 runs at 1.0 with 3 accepted
    assert out["setups"]["one_agent"]["cost_per_accepted"] == 4.0
    assert diff(out, "agent_verifier", "cost_usd")["same_in_all_tasks"]


def test_interval_width_follows_tasks_not_runs():
    effects = [1, 0] * 20
    widths = []
    for repeats in (3, 9):
        d = diff(summarise.summarise(make(effects, repeats), level=0.95), "agent_verifier", "accepted")
        widths.append(d["high"] - d["low"])
    expected = 2 * 1.96 * 0.5 / math.sqrt(len(effects))
    assert widths[0] == pytest.approx(expected, rel=0.12)
    assert widths[1] == pytest.approx(widths[0], rel=0.05), "more repeats must not fake precision"


def test_bootstrap_matches_an_independent_version():
    values = [0.0, 1.0, 1.0, -1 / 3, 2 / 3, 0.0, 1 / 3, 1.0]
    import random
    low, high = summarise.bootstrap(values, 0.975, 20_000, random.Random(3))
    rng = np.random.default_rng(3)
    means = rng.choice(values, (20_000, len(values))).mean(axis=1)
    assert (low, high) == pytest.approx(tuple(np.quantile(means, [0.0125, 0.9875])), abs=0.03)


def test_infra_errors_are_left_out_and_replaced(raw, tmp_path):
    broken = {"status": "infra_error", "verify_exit": "", "accepted": "false", "cost_usd": "999"}
    raw.append(raw[0] | {"run_id": "synthetic-retry", "attempt": "2"})
    raw[0] |= broken
    out = summarise.summarise(summarise.load(write(tmp_path / "r.csv", raw)))
    assert out["infra_errors"] == 1 and out["setups"]["one_agent"]["cost_usd"] == 1.0


@pytest.mark.parametrize("change, message", [
    ({"setup": "five_agents"}, "not one of"),
    ({"cost_usd": "nan"}, "not number"),
    ({"accepted": "true", "verify_exit": "1"}, "accepted without"),
    ({"synthetic": "false"}, "mixed"),
    ({"token_budget": "200000"}, "token_budget differs"),
    ({"status": "infra_error", "accepted": "false"}, "valid repeats"),
    ({"tokens": "300001"}, "over the budget"),
    ({"tokens": "300001", "status": "timeout"}, "over the budget"),
    ({"tokens_cached": "100001"}, "more than tokens"),
    ({"attempt": "2"}, "do not count up from 1"),
    ({"attempt": "4"}, "above 3"),
    ({"repeat": "4"}, "valid repeats"),
    ({"run_id": "synthetic-a-one_agent-2"}, "not unique"),
])
def test_bad_data_is_refused(raw, tmp_path, change, message):
    raw[0] |= change
    with pytest.raises(summarise.BadData, match=message):
        summarise.summarise(summarise.load(write(tmp_path / "r.csv", raw)))


def test_budget_exhausted_may_overshoot_and_is_reported(raw, tmp_path):
    raw[0] |= {"tokens": "300500", "status": "budget_exhausted"}
    out = summarise.summarise(summarise.load(write(tmp_path / "r.csv", raw)))
    assert out["over_budget"] == 1


def test_a_valid_run_may_not_be_run_again(raw, tmp_path):
    raw.append(raw[0] | {"run_id": "synthetic-second-try", "attempt": "2"})
    with pytest.raises(summarise.BadData, match="not an infra_error"):
        summarise.load(write(tmp_path / "r.csv", raw))


def test_cached_tokens_are_reported_apart():
    setup = summarise.summarise(summarise.load(FIXTURE))["setups"]["one_agent"]
    assert (setup["tokens"], setup["tokens_uncached"]) == (100_000, 50_000)


@pytest.mark.parametrize("expected, code", [("4", 0), ("20", 1)])
def test_missing_tasks_are_noticed(expected, code):
    r = subprocess.run([sys.executable, ROOT / "scripts/summarise.py", FIXTURE, "--expect-tasks", expected],
                       capture_output=True, text=True)
    assert r.returncode == code
    assert "expected 20" in r.stderr if code else "not checked" not in r.stdout


def test_output_says_synthetic_and_names_exclusions():
    r = subprocess.run([sys.executable, ROOT / "scripts/summarise.py", FIXTURE, "--exclude-task", "synthetic-d"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert r.stdout.startswith("**SYNTHETIC DATA") and "Excluded by hand: synthetic-d" in r.stdout


def test_no_result_files_are_published_without_an_update_here():
    """evidence/README.md says there are no runs. Change both together."""
    assert not list((ROOT / "evidence").rglob("*.csv"))
    assert "No runs yet" in (ROOT / "evidence/README.md").read_text()
