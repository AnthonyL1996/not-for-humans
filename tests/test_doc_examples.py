"""Run the code blocks as they stand in the pages."""
import json
import pathlib
import re
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
ESLINT = ROOT / "tests/eslint/node_modules/.bin/eslint"


def block(page, language):
    found = re.findall(rf"^```{language}\n(.*?)^```", (ROOT / page).read_text(), re.S | re.M)
    assert len(found) == 1, f"{page}: expected one {language} block, found {len(found)}"
    return found[0]


# --- data science ----------------------------------------------------------
@pytest.fixture(scope="module")
def ds():
    space = {}
    exec(block("04-workflows/data-science.md", "python"), space)
    return space


def frame(ds, ids, feature=None):
    return ds["pd"].DataFrame({"entity_id": ids, "target": [0, 1] * (len(ids) // 2),
                               "feature_x": feature or [1.0] * len(ids)})


def test_clean_split_passes(ds):
    ds["assert_clean_split"](frame(ds, [1, 2]), frame(ds, [3, 4]), 4)


def test_shared_ids_are_caught(ds):
    with pytest.raises(AssertionError, match="leakage"):
        ds["assert_clean_split"](frame(ds, [1, 2]), frame(ds, [2, 3]), 4)


def test_changed_row_count_is_caught(ds):
    with pytest.raises(AssertionError, match="row count"):
        ds["assert_clean_split"](frame(ds, [1, 2]), frame(ds, [3, 4]), 3)


@pytest.mark.parametrize("ids, feature", [([1, 1], None), ([1, 2], [1.0, None])])
def test_schema_catches_duplicates_and_missing_values(ds, ids, feature):
    import pandera.errors
    with pytest.raises(pandera.errors.SchemaError):
        ds["assert_clean_split"](frame(ds, ids, feature), frame(ds, [3, 4]), 4)


# --- judge parser ----------------------------------------------------------
def test_parser_fuzz_example(tmp_path):
    (tmp_path / "test_example.py").write_text(block("04-workflows/llm-analysis-and-evals.md", "python"))
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "test_example.py"], cwd=tmp_path,
                       capture_output=True, text=True)
    assert r.returncode == 0 and "2 passed" in r.stdout, r.stdout


# --- research manifest -----------------------------------------------------
def test_manifest_is_json():
    assert json.loads(block("04-workflows/research.md", "json"))["sanity_checks"]["passed"] is True


# --- Rego ------------------------------------------------------------------
def change(after):
    return {"address": "aws_db_instance.x", "type": "aws_db_instance", "change": {"after": after}}


@pytest.mark.parametrize("after, denied", [
    ({"storage_encrypted": False}, True),
    ({"storage_encrypted": None}, True),
    ({}, True),
    ({"storage_encrypted": True}, False),
    (None, False),  # the resource is being deleted
], ids=["false", "null", "absent", "true", "deleted"])
def test_rego_policy(after, denied):
    import regopy
    rego = regopy.Interpreter()
    rego.add_module("policy", block("02-inner-loop-verification/stack-guardrails.md", "rego"))
    rego.set_input({"resource_changes": [change(after)]})
    out = str(rego.query("data.main.deny"))
    assert ("must set storage_encrypted = true" in out) == denied, out


# --- ESLint ----------------------------------------------------------------
@pytest.mark.parametrize("path, target, blocked", [
    ("src/ui/a.js", "../db/client", True),
    ("src/ui/a.js", "../db/client.js", True),
    ("src/routes/deep/a.js", "../../db/client/pool", True),
    ("src/ui/a.js", "../data/users", False),
    ("src/data/a.js", "../db/client", False),
])
def test_eslint_rule(tmp_path, path, target, blocked):
    assert ESLINT.exists(), "run: npm ci --prefix tests/eslint"
    config = json.loads(block("04-workflows/software-development.md", "json"))
    config |= {"root": True, "parserOptions": {"ecmaVersion": 2022, "sourceType": "module"}}
    (tmp_path / ".eslintrc.json").write_text(json.dumps(config))
    file = tmp_path / path
    file.parent.mkdir(parents=True)
    file.write_text(f'import x from "{target}";\nexport default x;\n')
    r = subprocess.run([ESLINT, "--format", "json", path], cwd=tmp_path, capture_output=True, text=True)
    messages = [m["message"] for m in json.loads(r.stdout)[0]["messages"]]
    if blocked:
        assert len(messages) == 1 and "Call a typed repository helper" in messages[0]
    else:
        assert messages == [] and r.returncode == 0
