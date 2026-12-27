"""Published numbers must follow from the published data."""
import csv
import pathlib
import re

import pytest

import isolation_summary as iso
import mutate
import power

ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def result():
    return iso.summarise(iso.load())


def test_isolation_page_shows_the_recomputed_numbers(result):
    page = (ROOT / "evidence/isolation/README.md").read_text()
    assert iso.tables(result) in page
    shared, serial, own = (result[s] for s in iso.SETUPS)
    for text in (
        f"in {shared['wrong']} of {shared['runs']} worker runs", f"none of {own['runs']} were wrong",
        f"{shared['wrong']} of the {shared['should_pass']} workers that should have passed",
        f"{iso.upper_bound(own['rounds']):.1%} (one-sided",
        f"{own['seconds'][6]:.2f} against {serial['seconds'][6]:.2f} seconds, but {own['seconds_with_cleaning'][6]:.2f} with cleaning",
        f"took {own['cleaning'][6]:.2f} seconds",
    ):
        assert text in page, text
    assert own["wrong"] == serial["wrong"] == 0 and shared["bad_rounds"] == shared["rounds"] == 60
    assert not any(v["false_passes"] for v in result.values())


@pytest.mark.parametrize("page", ["README.md", "llms.txt", "evidence/README.md",
                                  "03-outer-loop-orchestration/running-parallel-agents.md"])
def test_other_pages_quote_the_same_numbers(result, page):
    quoted = re.findall(r"\b(\d+) of 240", (ROOT / page).read_text())
    assert quoted == [str(result["shared_parallel"]["wrong"]), str(result["isolated_parallel"]["wrong"])]


def rewrite(tmp_path, change):
    with open(iso.RESULTS, newline="") as f:
        rows = list(csv.DictReader(f))
    rows = change(rows)
    path = tmp_path / "r.csv"
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return path


def flip(rows):
    rows[0]["wrong"] = "0" if rows[0]["wrong"] == "1" else "1"
    return rows


@pytest.mark.parametrize("change, message", [
    (flip, "does not match the exit code"),
    (lambda rows: rows[1:], "lacks a worker"),
    (lambda rows: [r for r in rows if r["round"] != "3"], "differ from the design"),
])
def test_tampered_data_is_refused(tmp_path, change, message):
    with pytest.raises(ValueError, match=message):
        iso.load(rewrite(tmp_path, change))


def test_upper_bound():
    assert (1 - iso.upper_bound(60)) ** 60 == pytest.approx(0.05)


def test_readme_counts_are_true():
    text = (ROOT / "README.md").read_text()
    rules = 0
    for page in ROOT.glob("0[23]-*/*.md"):
        table = page.read_text().split("| Rule | Basis | Does not apply when |\n|---|---|---|\n")[1]
        rules += next(i for i, line in enumerate(table.split("\n")) if not line.startswith("|"))
    assert f"**{rules} rules, each" in text
    assert f"in {len(mutate.BREAKS)} ways" in text


# --- the size formula in PROTOCOL.md ---------------------------------------
@pytest.mark.parametrize("costs, tasks, expected", [
    # money 200 - 20 - 20 = 160
    ((0.5, 0.5, 0.5, 0.5), 100, (4, 32, 2, "test")),  # block 2.5: 160 / 5
    ((0.5, 0.5, 0.5, 0.5), 20, (4, 20, 3, "test")),   # tasks run out: 160 / (20 * 2.5)
    ((1, 1, 1, 1), 100, (2, 32, 2, "test")),          # 16 tasks with four setups, so two setups
    ((2, 2, 2, 2), 100, (2, 16, 2, "description only")),
    ((0.1, 0.1, 0.1, 0.1), 25, (4, 25, 5, "test")),   # at most 5 repeats
    ((100, 100, 100, 100), 100, (2, 0, 0, "description only")),
])
def test_plan(costs, tasks, expected):
    p = power.plan(dict(zip(power.ALL, costs)), 20, tasks)
    assert (len(p["setups"]), p["tasks"], p["repeats"], p["claim"]) == expected
    assert p["expected_usd"] * power.MARGIN <= 160.001


def test_power_rises_with_effect_and_tasks():
    small, large = (power.power(n, 2, 0.95, studies=150, draws=200, effects=(0, 0.4)) for n in (10, 40))
    assert small[0][0] < 0.2 and large[0.4][0] > 0.9 > small[0.4][0] and large[0.4][1] < small[0.4][1]
