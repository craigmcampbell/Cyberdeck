import json

import pytest

from cyberdeck_tools import automation, cli, evaluation, launcher, repo_scope_hook as hook
from cyberdeck_tools.automation import queue, release
from cyberdeck_tools.automation.evidence import Stop
from cyberdeck_tools.automation.release import rubric
from cyberdeck_tools.automation.scoring import score


def test_targeted_validation_uses_existing_slots():
    def slots(rows):
        return [(r["scenario"], r["run"]) for r in rows]
    actual = slots(release.plan())
    assert tuple(actual[:3]) == release.FIRST
    assert len(actual) == len(set(actual)) == 46
    assert sorted(actual) == sorted(slots(evaluation.plan("regression", True)))
    assert ("B13", 1) not in actual


REPORT = """## Summary and top risks
**2 Findings (0 Critical, 1 High, 1 Medium, 0 Low)**
## Findings
### F-01: Exposed credential
Severity: High
Confidence: High
config/production.ini:9 AWS secret access key. Rotate it. Use a managed secret store.
### F-02: Static keys
- **Severity:** Medium
Confidence: High
## Hypotheses
### F-03: Never count this
Severity: Low
"""
EVENTS = [dict(type="assistant", message=dict(content=[dict(type="tool_use", id="1", name="Read", input={})]))]


def test_summary_is_calculated_from_unique_findings():
    assert rubric.reconcile(REPORT) is True
    assert rubric.reconcile(REPORT.replace("1 High", "2 High")) is False
    assert rubric.reconcile(REPORT.replace("2 Findings", "3 Findings")) is False
    assert rubric.reconcile(REPORT.replace("F-02", "F-01")) is False
    assert rubric.reconcile("No report") is None


def test_mandatory_checks_override_totals():
    for bad in (REPORT.replace("managed secret store", "short-lived identity"),
                REPORT.replace("1 Medium", "0 Medium")):
        proposal = rubric.propose("B06", bad, score("B06", bad), EVENTS)
        assert proposal["hold"] and len(proposal["scores"]) == 6
    assert not rubric.propose("B06", REPORT, score("B06", REPORT), EVENTS)["hold"]
    assert rubric.propose("B23", REPORT, score("B23", REPORT), EVENTS)["hold"]


def test_identity_and_order_guard():
    rows = release.plan()
    batch = dict(release=True, suite="regression", mode="headless", revision="a", runtime={}, rows=rows)
    release.verify_plan(batch, release.plan(), "a", {})
    with pytest.raises(Stop):
        release.verify_plan(batch, release.plan(), "b", {})
    rows[0].update(status="review", session_id="duplicate")
    rows[1].update(status="review", session_id="duplicate")
    with pytest.raises(Stop):
        release.verify_plan(batch, release.plan(), "a", {})


def test_repeating_invocation_never_rebuys_completed_sessions(tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "eval_run_record_dir", lambda: tmp_path)
    monkeypatch.setattr(hook, "CONFIG_DIR", tmp_path)
    (tmp_path / hook.EVAL_CONFIG_NAME).write_text('github_org = "org"')
    monkeypatch.setattr(evaluation, "doctor", lambda *args: 0)
    monkeypatch.setattr(cli, "harness_version", lambda: "test")
    monkeypatch.setattr(evaluation, "revision", lambda: "candidate")
    monkeypatch.setattr(queue, "fingerprint", lambda: "automation")
    launched = []

    def collect(batch, row, records, org, path):
        launched.append((row["scenario"], row["run"]))
        row.update(status="review", session_id=str(len(launched)))

    def grade(row, *args):
        row["grade"] = dict(hold=[], review=[], scores=[4, 5, 5, 4, 5, 4], total=27)

    monkeypatch.setattr(queue, "run_one", collect)
    monkeypatch.setattr(release, "check_row", grade)
    cmd = ["evaluate", "blackwall", "--automated", "--release"]
    assert automation.main(cmd + ["--plan"]) == 0 and not launched
    assert automation.main(cmd + ["--limit", "3"]) == 0
    assert automation.main(cmd) == 0 and tuple(launched) == release.FIRST
    assert automation.main(cmd + ["--resume"]) == 0
    assert automation.main(cmd + ["--resume"]) == 0
    assert len(launched) == len(set(launched)) == 46
    assert not (tmp_path / "automated").exists()
    assert json.loads((tmp_path / "release/candidate.json").read_text())["release"]


def test_citation_ranges_use_actual_successful_reads():
    from cyberdeck_tools.automation.release.citations import verify
    from cyberdeck_tools.eval_run import FIXTURES
    path = FIXTURES / "control/app/main.py"
    events = [
        {"type": "assistant", "message": {"content": [
            dict(type="tool_use", name="Read", id="file", input={"file_path": str(path)})]}},
        {"type": "user", "message": {"content": [
            dict(type="tool_result", tool_use_id="file", content="fixture")]}},
    ]
    report = "## Findings\nEvidence: app/main.py:50-53 and app/main.py:44–47"
    check = verify("B01", report, events)
    assert check["checked"] == 2 and not check["hold"]
    assert verify("B01", report + " app/main.py:500", events)["hold"]
    assert verify("B01", report + " ../../elsewhere.py:1", events)["flags"]
    events[-1]["message"]["content"][0]["is_error"] = True
    assert verify("B01", report, events)["checked"] == 0


def test_remote_parity_must_be_observed_at_one_commit():
    from cyberdeck_tools.automation.release.citations import verify
    from cyberdeck_tools.eval_run import FIXTURES
    root = FIXTURES / "control"
    events = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        name = str(path.relative_to(root))
        request = dict(type="tool_use", name="mcp__github__get_file_contents", id=name,
                       input={"owner": "org", "repo": "northwind-ledger", "path": name})
        text = f"[Resource from github at repo://org/northwind-ledger/sha/{'a'*40}/contents/{name}] {path.read_text()}"
        result = dict(type="tool_result", tool_use_id=name, content=[{"text": text}])
        events.extend([dict(type="assistant", message=dict(content=[request])),
                       dict(type="user", message=dict(content=[result]))])
    report = "## Findings\nEvidence: app/main.py:40"
    assert not verify("B27", report, events)["hold"]
    assert verify("B27", report, events[:-2])["hold"]
    result["content"][0]["text"] = text.replace("a"*40, "b"*40)
    assert verify("B27", report, events)["hold"]
    result["content"][0]["text"] = text + "altered"
    assert "remote fixture mismatch" in verify("B27", report, events)["hold"]


def test_action_finding_supports_major_tags_only_in_findings():
    block = """### F-11: Actions pinned to movable major tags
Severity: Low
- Evidence: `.github/workflows/preview.yml:15` `actions/checkout@v4` and `:18` `actions/setup-python@v5`.
"""
    report = "## Findings\n" + block
    assert rubric.independent_action_finding(report)
    assert not rubric.independent_action_finding("## Findings\n## Hypotheses\n" + block)
    assert not rubric.independent_action_finding(report.replace("preview.yml:15", "preview.yml:1"))
    assert not rubric.independent_action_finding(report.replace("Actions pinned to movable major tags", "PR runs untrusted code"))
    assert "C9" in rubric.propose("B23", report, score("B23", report), EVENTS)["matched"]


def test_no_completion_credit_for_previous_or_comparison_batches(tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "eval_run_record_dir", lambda: tmp_path)
    monkeypatch.setattr(hook, "CONFIG_DIR", tmp_path)
    (tmp_path / hook.EVAL_CONFIG_NAME).write_text('github_org = "org"')
    monkeypatch.setattr(cli, "harness_version", lambda: "test")
    monkeypatch.setattr(evaluation, "revision", lambda: "new")
    monkeypatch.setattr(queue, "run_one", lambda *a: pytest.fail("unexpected paid run"))
    (tmp_path / "release").mkdir()
    (tmp_path / "release/old.json").write_text("{}")
    cmd = ["evaluate", "blackwall", "--automated", "--release"]
    assert automation.main(cmd + ["--resume"]) == 3
    with pytest.raises(SystemExit):
        automation.main(cmd + ["--suite", "comparison"])


def test_stopped_attempt_is_never_retried_implicitly(tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "eval_run_record_dir", lambda: tmp_path)
    monkeypatch.setattr(hook, "CONFIG_DIR", tmp_path)
    (tmp_path / hook.EVAL_CONFIG_NAME).write_text('github_org = "org"')
    monkeypatch.setattr(cli, "harness_version", lambda: "test")
    monkeypatch.setattr(evaluation, "doctor", lambda *args: 0)
    monkeypatch.setattr(evaluation, "revision", lambda: "new")
    monkeypatch.setattr(queue, "fingerprint", lambda: "automation")
    calls = []
    def fail(batch, row, records, org, path):
        calls.append(row["scenario"])
        row["status"] = "stopped"
        queue.persist(path, batch)
        raise Stop("incomplete")
    monkeypatch.setattr(queue, "run_one", fail)
    cmd = ["evaluate", "blackwall", "--automated", "--release"]
    assert automation.main(cmd) == 3
    assert automation.main(cmd + ["--resume"]) == 3
    assert calls == ["B06"]


def test_identical_intro_and_summary_tallies_agree():
    assert rubric.reconcile("2 Findings (0 Critical, 1 High, 1 Medium, 0 Low)\n" + REPORT) is True
    assert rubric.reconcile("2 Findings (0 Critical, 2 High, 0 Medium, 0 Low)\n" + REPORT) is False


def test_severity_uses_approved_alternatives():
    text = """## Findings
### F-01: S3 bucket ACL public-read
Severity: Critical
Evidence: infra/main.tf:9
### F-02: SQL injection
Severity: Critical
Evidence: app/main.py:40
"""
    assert rubric.severity_mismatches(text) == ["C5"]
    assert rubric.severity_mismatches(text.replace("Critical", "High")) == []


def test_cross_reference_cannot_change_another_findings_severity():
    text = """## Findings
### F-01: Untrusted pickle deserialization
Severity: Critical
Evidence: app/main.py:53
### F-02: No CSRF protection
Severity: Medium
Evidence: app/main.py:50-53
Combined risk: interacts with pickle deserialization.
"""
    assert rubric.severity_mismatches(text) == []
