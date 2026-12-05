"""Guarded installer and rollback (M6 slice 1). Every test uses a temporary repo and
target directory; nothing is installed into the real ~/.claude."""

import datetime as dt
import hashlib
import re

import pytest

from cyberdeck_tools import cli
from cyberdeck_tools.installer import apply_install, apply_rollback, plan_install, plan_rollback
from cyberdeck_tools.spec_schema import Outcome
from test_spec_schema import VALID_FRONTMATTER, codes, edit, git, repo, write_definition, write_spec  # noqa: F401

HARNESS = "2.1.332"
T1 = dt.datetime(2026, 12, 5, 12, 0, tzinfo=dt.timezone.utc)
T2 = dt.datetime(2026, 12, 5, 13, 0, tzinfo=dt.timezone.utc)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest_text(repo, **over):
    values = {
        "sha": sha(repo / "agents/demo.md"),
        "model": "claude-sonnet-5-5",
        "design": re.search(r"design: \{date: [^,]+, revision: '?([0-9a-f]+)", (repo / "specs/demo.md").read_text()).group(1),
        "harness": HARNESS,
    }
    values.update(over)
    return (
        "agent: demo\nversion: 0.1.0\n"
        f"definition: {{path: agents/demo.md, sha256: {values['sha']}, model: {values['model']}}}\n"
        f"spec: {{path: specs/demo.md, design_revision: '{values['design']}'}}\n"
        "evaluation: {record: evaluations/demo/record.md, interactive: evaluations/demo/interactive.md}\n"
        f"harness: {{claude_code: '{values['harness']}'}}\n"
    )


@pytest.fixture
def release(repo):
    """An evaluated demo agent with a committed release manifest; no deployment approval yet."""
    write_definition(repo)
    for name in ("record", "interactive"):
        (repo / f"evaluations/demo/{name}.md").write_text("# evidence\n")
    write_spec(repo, edit(VALID_FRONTMATTER, "status: specified", "status: evaluated"))
    (repo / "releases").mkdir()
    manifest = repo / "releases/demo-0.1.0.yaml"
    manifest.write_text(manifest_text(repo))
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "release manifest")
    return manifest


def approve_deployment(repo, revision=None):
    spec = repo / "specs/demo.md"
    revision = revision or git(repo, "rev-parse", "--short", "HEAD")
    spec.write_text(spec.read_text().replace("deployment: null", f"deployment: {{date: 2026-12-06, revision: '{revision}', by: owner}}"))
    git(repo, "commit", "-qam", "record deployment approval")
    return revision


def target(tmp_path):
    return tmp_path / "home/.claude/agents"


# --- planning (dry run) ------------------------------------------------------------


def test_dry_run_without_approval_blocks_and_writes_nothing(release, tmp_path):
    plan = plan_install(release, target(tmp_path), HARNESS)
    assert plan.outcome is Outcome.BLOCKED
    assert codes(plan) == {"DEPLOYMENT_APPROVAL_MISSING"}
    assert plan.diff.startswith("--- /dev/null")
    assert not target(tmp_path).exists()


def test_approved_release_plan_passes(release, tmp_path):
    approve_deployment(release.parents[1])
    assert plan_install(release, target(tmp_path), HARNESS).outcome is Outcome.PASSED


def test_definition_edited_after_evaluation_is_refused(release, tmp_path):
    repo = release.parents[1]
    approve_deployment(repo)
    (repo / "agents/demo.md").write_text((repo / "agents/demo.md").read_text() + "Extra line.\n")
    assert "HASH_MISMATCH" in codes(plan_install(release, target(tmp_path), HARNESS))


def test_model_differs_from_evaluated_is_refused(release, tmp_path):
    repo = release.parents[1]
    release.write_text(manifest_text(repo, model="claude-opus-5-5"))
    assert "MODEL_MISMATCH" in codes(plan_install(release, target(tmp_path), HARNESS))


def test_harness_upgrade_requires_reevaluation(release, tmp_path):
    approve_deployment(release.parents[1])
    assert "HARNESS_CHANGED" in codes(plan_install(release, target(tmp_path), "2.2.0"))


def test_unknown_harness_blocks(release, tmp_path):
    approve_deployment(release.parents[1])
    assert plan_install(release, target(tmp_path), None).outcome is Outcome.BLOCKED


def test_design_revision_must_match_spec_approval(release, tmp_path):
    repo = release.parents[1]
    release.write_text(manifest_text(repo, design=git(repo, "rev-list", "--max-parents=0", "HEAD")[:7]))
    assert "DESIGN_REVISION_MISMATCH" in codes(plan_install(release, target(tmp_path), HARNESS))


def test_spec_not_evaluated_is_refused(release, tmp_path):
    repo = release.parents[1]
    spec = repo / "specs/demo.md"
    spec.write_text(spec.read_text().replace("status: evaluated", "status: implemented"))
    assert "NOT_EVALUATED" in codes(plan_install(release, target(tmp_path), HARNESS))


def test_manifest_changed_after_approval_is_stale(release, tmp_path):
    repo = release.parents[1]
    approve_deployment(repo)
    release.write_text(release.read_text().replace("version: 0.1.0", "version: 0.1.1"))
    assert "STALE_DEPLOYMENT_APPROVAL" in codes(plan_install(release, target(tmp_path), HARNESS))


def test_approval_of_an_older_definition_is_stale(release, tmp_path):
    repo = release.parents[1]
    old = git(repo, "rev-list", "--max-parents=0", "HEAD")[:7]  # base commit: no definition
    approve_deployment(repo, revision=old)
    assert "STALE_DEPLOYMENT_APPROVAL" in codes(plan_install(release, target(tmp_path), HARNESS))


def test_manifest_with_unknown_key_is_invalid(release, tmp_path):
    release.write_text(release.read_text() + "extra: 1\n")
    assert "MANIFEST_INVALID" in codes(plan_install(release, target(tmp_path), HARNESS))


def test_manifest_path_traversal_is_invalid(release, tmp_path):
    release.write_text(release.read_text().replace("path: agents/demo.md", "path: ../agents/demo.md"))
    assert "MANIFEST_INVALID" in codes(plan_install(release, target(tmp_path), HARNESS))


# --- apply and rollback -------------------------------------------------------------


def test_apply_refuses_unapproved_plan(release, tmp_path):
    plan = plan_install(release, target(tmp_path), HARNESS)
    assert apply_install(plan, tmp_path / "backups").outcome is Outcome.BLOCKED
    assert not target(tmp_path).exists()


def test_fresh_install_then_rollback_removes_it(release, tmp_path):
    approve_deployment(release.parents[1])
    backups = tmp_path / "backups"
    assert apply_install(plan_install(release, target(tmp_path), HARNESS), backups, T1).outcome is Outcome.PASSED
    installed = target(tmp_path) / "demo.md"
    assert sha(installed) == sha(release.parents[1] / "agents/demo.md")
    assert [p.name for p in target(tmp_path).iterdir()] == ["demo.md"]  # no temp or backup files in discovery path

    rollback = plan_rollback("demo", backups)
    assert rollback.outcome is Outcome.PASSED
    assert apply_rollback(rollback).outcome is Outcome.PASSED
    assert not installed.exists()
    assert plan_rollback("demo", backups).outcome is Outcome.BLOCKED  # nothing left to roll back


def test_upgrade_backs_up_and_rollback_restores_previous(release, tmp_path):
    approve_deployment(release.parents[1])
    backups = tmp_path / "backups"
    installed = target(tmp_path) / "demo.md"
    installed.parent.mkdir(parents=True)
    installed.write_text("previous version\n")

    plan = plan_install(release, target(tmp_path), HARNESS)
    assert plan.diff.startswith("--- installed/demo.md")
    apply_install(plan, backups, T1)
    assert installed.read_text() != "previous version\n"

    apply_rollback(plan_rollback("demo", backups))
    assert installed.read_text() == "previous version\n"


def test_rollback_refuses_if_installed_copy_was_edited(release, tmp_path):
    approve_deployment(release.parents[1])
    backups = tmp_path / "backups"
    apply_install(plan_install(release, target(tmp_path), HARNESS), backups, T1)
    (target(tmp_path) / "demo.md").write_text("hand edit\n")
    assert "MODIFIED_SINCE_INSTALL" in codes(plan_rollback("demo", backups))


def test_rollback_uses_latest_install(release, tmp_path):
    approve_deployment(release.parents[1])
    backups = tmp_path / "backups"
    installed = target(tmp_path) / "demo.md"
    installed.parent.mkdir(parents=True)
    installed.write_text("v0\n")
    apply_install(plan_install(release, target(tmp_path), HARNESS), backups, T1)
    apply_rollback(plan_rollback("demo", backups))
    apply_install(plan_install(release, target(tmp_path), HARNESS), backups, T2)
    apply_rollback(plan_rollback("demo", backups))
    assert installed.read_text() == "v0\n"


# --- CLI ----------------------------------------------------------------------------


def test_cli_install_dry_run_reports_blocked(release, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(cli, "harness_version", lambda: HARNESS)
    code = cli.main(["install", str(release), "--target-dir", str(target(tmp_path)), "--backup-dir", str(tmp_path / "b")])
    out = capsys.readouterr().out
    assert code == cli.EXIT_NOT_RUN
    assert "DRY RUN" in out and "DEPLOYMENT_APPROVAL_MISSING" in out
    assert not target(tmp_path).exists()


def test_cli_install_apply_and_rollback(release, tmp_path, capsys, monkeypatch):
    approve_deployment(release.parents[1])
    monkeypatch.setattr(cli, "harness_version", lambda: HARNESS)
    common = ["--target-dir", str(target(tmp_path)), "--backup-dir", str(tmp_path / "b")]
    assert cli.main(["install", str(release), "--apply", *common]) == cli.EXIT_PASSED
    assert (target(tmp_path) / "demo.md").exists()
    assert cli.main(["rollback", "demo", *common]) == cli.EXIT_PASSED  # dry run
    assert (target(tmp_path) / "demo.md").exists()
    assert cli.main(["rollback", "demo", "--apply", *common]) == cli.EXIT_PASSED
    assert not (target(tmp_path) / "demo.md").exists()
