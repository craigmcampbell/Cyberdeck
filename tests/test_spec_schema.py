"""Frontmatter schema checks for agent specifications (M2 scope).

Runtime-definition fields, permission fixtures, path traversal and symlink
checks are M5 scope and deliberately absent here.
"""

import re
import textwrap
from pathlib import Path

import pytest

from cyberdeck_tools import cli
from cyberdeck_tools.spec_schema import LEVELS, Outcome, validate_spec

REPO = Path(__file__).resolve().parents[1]

VALID_FRONTMATTER = """\
name: demo
version: 0.1.0
status: specified
category: example
target: claude-code
capabilities: [L1, L2]
model: sonnet
workflows: [audit]
skills:
  required: [grilling]
  optional: []
evaluation:
  strategy: manual
  suite: evaluations/demo/scenarios.md
approvals:
  design: {date: 2026-12-05, revision: abc1234, by: owner}
  deployment: null
"""


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "dependencies.yaml").write_text(
        "upstream:\n  skills:\n    grilling: {path: x, tree: y}\n    domain-modeling: {path: x, tree: y}\n"
    )
    (tmp_path / "evaluations/demo").mkdir(parents=True)
    (tmp_path / "evaluations/demo/scenarios.md").write_text("# suite\n")
    (tmp_path / "specs").mkdir()
    return tmp_path


def write_spec(repo, frontmatter=VALID_FRONTMATTER, name="demo", raw=None):
    path = repo / "specs" / f"{name}.md"
    path.write_text(raw if raw is not None else f"---\n{frontmatter}---\n# Body\n")
    return path


def edit(frontmatter, old, new):
    assert old in frontmatter, old
    return frontmatter.replace(old, new, 1)


def codes(result):
    return {f.code for f in result.findings}


# --- happy paths -------------------------------------------------------------


def test_valid_spec_passes(repo):
    result = validate_spec(write_spec(repo))
    assert result.outcome is Outcome.PASSED, result.findings


def test_ripperdoc_spec_passes():
    result = validate_spec(REPO / "specs/ripperdoc.md")
    assert result.outcome is Outcome.PASSED, result.findings


def test_concept_without_approvals_passes(repo):
    fm = edit(VALID_FRONTMATTER, "status: specified", "status: concept")
    fm = edit(fm, "design: {date: 2026-12-05, revision: abc1234, by: owner}", "design: null")
    assert validate_spec(write_spec(repo, fm)).outcome is Outcome.PASSED


# --- structure ---------------------------------------------------------------


def test_missing_frontmatter_delimiters(repo):
    result = validate_spec(write_spec(repo, raw="# no frontmatter\n"))
    assert result.outcome is Outcome.FAILED
    assert "FRONTMATTER_MISSING" in codes(result)


def test_unterminated_frontmatter(repo):
    result = validate_spec(write_spec(repo, raw=f"---\n{VALID_FRONTMATTER}# Body\n"))
    assert "FRONTMATTER_MISSING" in codes(result)


def test_regression_m1_unquoted_colon_in_plain_scalar(repo):
    # M1 learning note: `key: text. Observed locally: value` broke dependencies.yaml.
    fm = edit(VALID_FRONTMATTER, "category: example", "category: tools. Observed locally: Python 3.15")
    result = validate_spec(write_spec(repo, fm))
    assert result.outcome is Outcome.FAILED
    assert "YAML_PARSE" in codes(result)


def test_frontmatter_must_be_mapping(repo):
    result = validate_spec(write_spec(repo, raw="---\n- a\n- b\n---\n"))
    assert "NOT_A_MAPPING" in codes(result)


def test_duplicate_top_level_key(repo):
    # PyYAML safe_load silently keeps the last value; we must not.
    result = validate_spec(write_spec(repo, VALID_FRONTMATTER + "model: opus\n"))
    assert "DUPLICATE_KEY" in codes(result)


def test_duplicate_nested_key(repo):
    fm = edit(VALID_FRONTMATTER, "  strategy: manual\n", "  strategy: manual\n  strategy: manual\n")
    assert "DUPLICATE_KEY" in codes(validate_spec(write_spec(repo, fm)))


# --- fields and types --------------------------------------------------------


def test_missing_required_field(repo):
    fm = edit(VALID_FRONTMATTER, "model: sonnet\n", "")
    result = validate_spec(write_spec(repo, fm))
    assert "MISSING_FIELD" in codes(result)
    assert any("model" in f.message for f in result.findings)


def test_unknown_field_catches_misspelling(repo):
    fm = edit(VALID_FRONTMATTER, "model: sonnet", "modle: sonnet")
    result = validate_spec(write_spec(repo, fm))
    assert {"UNKNOWN_FIELD", "MISSING_FIELD"} <= codes(result)


def test_wrong_type(repo):
    fm = edit(VALID_FRONTMATTER, "capabilities: [L1, L2]", "capabilities: L1")
    assert "WRONG_TYPE" in codes(validate_spec(write_spec(repo, fm)))


def test_bad_version(repo):
    fm = edit(VALID_FRONTMATTER, "version: 0.1.0", "version: '1.0'")
    assert "INVALID_VALUE" in codes(validate_spec(write_spec(repo, fm)))


def test_invalid_status(repo):
    fm = edit(VALID_FRONTMATTER, "status: specified", "status: shipped")
    assert "INVALID_VALUE" in codes(validate_spec(write_spec(repo, fm)))


def test_unsupported_target(repo):
    fm = edit(VALID_FRONTMATTER, "target: claude-code", "target: other-harness")
    assert "INVALID_VALUE" in codes(validate_spec(write_spec(repo, fm)))


@pytest.mark.parametrize("caps", ["[L6]", "[]", "[L1, L1]", "[advisory]"])
def test_invalid_capabilities(repo, caps):
    fm = edit(VALID_FRONTMATTER, "capabilities: [L1, L2]", f"capabilities: {caps}")
    assert "INVALID_VALUE" in codes(validate_spec(write_spec(repo, fm)))


def test_name_must_match_filename(repo):
    result = validate_spec(write_spec(repo, name="other"))
    assert "NAME_MISMATCH" in codes(result)


# --- references --------------------------------------------------------------


def test_suite_must_exist(repo):
    (repo / "evaluations/demo/scenarios.md").unlink()
    assert "MISSING_REFERENCE" in codes(validate_spec(write_spec(repo)))


def test_skill_must_be_in_dependencies(repo):
    fm = edit(VALID_FRONTMATTER, "optional: []", "optional: [made-up-skill]")
    result = validate_spec(write_spec(repo, fm))
    assert "UNKNOWN_SKILL" in codes(result)
    assert any("made-up-skill" in f.message for f in result.findings)


def test_missing_dependencies_manifest_blocks_not_passes(tmp_path):
    (tmp_path / "specs").mkdir()
    spec = write_spec(tmp_path)
    result = validate_spec(spec)
    assert result.outcome is Outcome.BLOCKED
    assert result.outcome is not Outcome.PASSED


# --- approvals vs lifecycle --------------------------------------------------


def test_specified_requires_design_approval(repo):
    fm = edit(VALID_FRONTMATTER, "design: {date: 2026-12-05, revision: abc1234, by: owner}", "design: null")
    assert "APPROVAL_MISSING" in codes(validate_spec(write_spec(repo, fm)))


def test_released_requires_deployment_approval(repo):
    fm = edit(VALID_FRONTMATTER, "status: specified", "status: released")
    assert "APPROVAL_MISSING" in codes(validate_spec(write_spec(repo, fm)))


def test_released_with_both_approvals_passes(repo):
    fm = edit(VALID_FRONTMATTER, "status: specified", "status: released")
    fm = edit(fm, "deployment: null", "deployment: {date: 2026-12-06, revision: def5678, by: owner}")
    assert validate_spec(write_spec(repo, fm)).outcome is Outcome.PASSED


@pytest.mark.parametrize(
    "record",
    [
        "{date: 2026-12-05, revision: xyz, by: owner}",  # not a hex revision
        "{date: 'yesterday', revision: abc1234, by: owner}",  # not a date
        "{date: 2026-12-05, revision: abc1234}",  # missing approver
        "approved",  # not a mapping
    ],
)
def test_malformed_approval_record(repo, record):
    fm = edit(VALID_FRONTMATTER, "{date: 2026-12-05, revision: abc1234, by: owner}", record)
    assert "INVALID_APPROVAL" in codes(validate_spec(write_spec(repo, fm)))


# --- standard / code sync ----------------------------------------------------


def test_levels_match_capabilities_standard():
    text = (REPO / "docs/standards/capabilities.md").read_text()
    block = text.split("<!-- capability-levels:start -->")[1].split("<!-- capability-levels:end -->")[0]
    documented = tuple(re.findall(r"^\| (L\d) \|", block, flags=re.M))
    assert documented == LEVELS


# --- CLI ---------------------------------------------------------------------


def test_cli_exit_codes(repo, capsys):
    assert cli.main(["validate", str(write_spec(repo))]) == cli.EXIT_PASSED
    bad = write_spec(repo, edit(VALID_FRONTMATTER, "status: specified", "status: shipped"))
    assert cli.main(["validate", str(bad)]) == cli.EXIT_FAILED
    out = capsys.readouterr().out
    assert "PASSED" in out and "FAILED" in out and "INVALID_VALUE" in out


def test_cli_blocked_exit_code(tmp_path, capsys):
    (tmp_path / "specs").mkdir()
    assert cli.main(["validate", str(write_spec(tmp_path))]) == cli.EXIT_NOT_RUN
    assert "BLOCKED" in capsys.readouterr().out


def test_cli_missing_file(tmp_path, capsys):
    assert cli.main(["validate", str(tmp_path / "nope.md")]) == cli.EXIT_NOT_RUN
