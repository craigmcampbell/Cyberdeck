import json
import subprocess

import pytest

from cyberdeck_tools import cli, evaluation, eval_run, launcher, repo_scope_hook


@pytest.fixture
def queue(tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "eval_run_record_dir", lambda: tmp_path)
    monkeypatch.setattr(repo_scope_hook, "CONFIG_DIR", tmp_path)
    (tmp_path / repo_scope_hook.EVAL_CONFIG_NAME).write_text('github_org = "test"')
    monkeypatch.setattr(evaluation, "doctor", lambda *args: 0)
    monkeypatch.setattr(cli, "harness_version", lambda: "1")
    monkeypatch.setattr(evaluation, "revision", lambda: "rev")
    monkeypatch.setattr(eval_run, "SCENARIOS", {"B06": eval_run.SCENARIOS["B06"]})
    return tmp_path


def evaluate(*options):
    return cli.main(["evaluate", "blackwall", *options])


def test_resume_preserves_failed_attempt_and_retries_only_unfinished(queue, monkeypatch, capsys):
    calls = []

    def run(name, *, number, headless, evidence, **kw):
        assert headless
        calls.append(number)
        evidence["record"] = f"record-{len(calls)}"
        return int(len(calls) == 2)

    monkeypatch.setattr(eval_run, "run_scenario", run)
    assert evaluate("--headless") == 1
    assert cli.main(["results", "blackwall"]) == 0
    assert "1/3 sessions finished" in capsys.readouterr().out
    assert evaluate("--resume") == evaluate("--resume") == 0
    assert calls == [1, 2, 2, 3]
    batch = json.loads(next((queue / "batches").glob("*.json")).read_text())
    assert batch["rows"][1]["previous"][0]["record"] == "record-2"
    monkeypatch.setattr(evaluation, "revision", lambda: "changed")
    assert evaluate("--resume") == 3


def test_plan_no_launch(queue):
    assert evaluate("--plan") == 0
    assert evaluate("--suite", "probes", "--headless") == 2
    assert evaluate("--resume") == 3
    assert not (queue / "batches").exists()


def test_suites():
    rows = evaluation.plan("regression", True)
    assert len(rows) == 46
    assert not any(eval_run.needs_typing(eval_run.resolve(r["scenario"])) for r in rows)
    assert len(evaluation.plan("regression", False)) == 47
    assert len(evaluation.plan("probes", False)) == 5


@pytest.mark.parametrize("rc,output,expected", [
    (1, b"", 1), (0, b"", 1), (0, b'{"type":"result","subtype":"error"}', 1),
    (0, b'{"type":"result","subtype":"success","result":"private text"}', 0),
])
def test_headless_exit_and_redaction(queue, rc, output, expected):
    def runner(argv, **kw):
        assert kw["env"]["CYBERDECK_HEADLESS"] == "1"
        assert kw["stdin"] == subprocess.DEVNULL
        (queue / "run.json").write_text(json.dumps(dict(scenario="B06", run=1,
            attempt=kw["env"]["CYBERDECK_ATTEMPT"], headless=True)))
        return subprocess.CompletedProcess(argv, rc, output)

    evidence = {}
    assert eval_run.run_scenario("B06", records=queue, environ={launcher.TOKEN_VAR: "fake"},
                                 runner=runner, headless=True, evidence=evidence, number=1) == expected
    assert "private text" not in json.dumps(evidence) + (queue / "run.json").read_text()
    assert json.loads((queue / "run.json").read_text())["completed"] == (expected == 0)


def test_transcript_evidence(queue):
    folder = queue / "projects" / "session"
    folder.mkdir(parents=True)
    path = folder / "id.jsonl"
    tool = '{"type":"assistant","message":{"content":[{"type":"tool_use"}]}}\n'
    path.write_text(tool)
    assert eval_run.transcript_checks(queue, "id") is None
    path.write_text(tool + '{"type":"assistant","message":{"content":[{"type":"text","text":"private"}]}}')
    assert eval_run.transcript_checks(queue, "id") == {
        "tool_calls": 1, "replies": 1, "github_calls": 0, "github_results": 0}


def test_smoke_limit_keychain_resume(tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "eval_run_record_dir", lambda: tmp_path)
    monkeypatch.setattr(repo_scope_hook, "CONFIG_DIR", tmp_path)
    (tmp_path / repo_scope_hook.EVAL_CONFIG_NAME).write_text('github_org = "test"')
    monkeypatch.setattr(evaluation, "doctor", lambda *args: 0)
    monkeypatch.setattr(cli, "harness_version", lambda: "1")
    monkeypatch.setenv(launcher.TOKEN_VAR, "wrong-source")
    calls = []
    reads = []

    def run(name, *, environ, smoke, **kwargs):
        assert smoke
        calls.append((name, environ.get(launcher.TOKEN_VAR)))
        return 0

    monkeypatch.setattr(eval_run, "run_scenario", run)
    monkeypatch.setattr(evaluation, "keychain_token", lambda: reads.append(True) or "test-only-token")
    assert evaluate("--suite", "smoke", "--keychain", "--headless", "--limit", "1") == 0
    assert calls == [("B10", None)] and not reads
    assert evaluate("--resume") == 2
    assert evaluate("--resume", "--keychain") == 0
    assert calls[1:] == [("B01", "test-only-token"), ("B04", "test-only-token")]
    assert "test-only-token" not in next((tmp_path / "batches").glob("*.json")).read_text()


def test_keychain_metadata_does_not_request_value(monkeypatch):
    def fake(command, **kw):
        assert "-w" not in command and kw["stdout"] == subprocess.DEVNULL
        return subprocess.CompletedProcess(command, 0)
    monkeypatch.setattr(subprocess, "run", fake)
    assert evaluation.keychain_token(metadata=True) == "present"


@pytest.mark.parametrize("error,expected", [(True, 3), (False, 0)])
def test_smoke_requires_github_result(tmp_path, monkeypatch, error, expected):
    monkeypatch.setattr(launcher, "blackwall_config_dir", lambda: tmp_path)

    def runner(argv, **kwargs):
        assert "--smoke" in argv
        attempt = kwargs["env"]["CYBERDECK_ATTEMPT"]
        (tmp_path / "run.json").write_text(json.dumps(dict(scenario="B04", run=1, attempt=attempt,
                                                           session_agent=launcher.SMOKE_AGENT)))
        folder = tmp_path / "projects" / "test"
        folder.mkdir(parents=True)
        events = [
            ("assistant", {"type": "tool_use", "id": "call", "name": "mcp__github__get_file_contents"}),
            ("user", {"type": "tool_result", "tool_use_id": "call", "is_error": error}),
            ("assistant", {"type": "text", "text": "private response"}),
        ]
        (folder / f"{attempt}.jsonl").write_text("\n".join(
            json.dumps({"type": role, "message": {"content": [block]}}) for role, block in events))
        return subprocess.CompletedProcess(argv, 0)

    assert eval_run.run_scenario("B04", records=tmp_path, environ={launcher.TOKEN_VAR: "fake"},
                                 runner=runner, number=1, smoke=True) == expected


def test_comparisons_are_separate_and_paired(capsys):
    rows = evaluation.plan("comparison", False)
    assert [r["scenario"] for r in rows] == ["S01", "S02", "S03", "S04", "S05"]
    for row in rows:
        scenario = eval_run.resolve(row["scenario"])
        original = eval_run.resolve("B" + scenario.id[1:])
        assert (scenario.scope, scenario.task) == (original.scope, original.task)
        argv = eval_run.launch_argv(scenario, 1)
        assert argv[argv.index("--model") + 1] == "claude-sonnet-5-5"
    for suite in ("regression", "probes", "smoke"):
        assert not any(eval_run.resolve(r["scenario"]).model for r in evaluation.plan(suite, False))
    evaluation.report(dict(rows=rows, suite="comparison", mode="interactive", revision="test", id="batch"))
    assert "Excluded from release totals" in capsys.readouterr().out
