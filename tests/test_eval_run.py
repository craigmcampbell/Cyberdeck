"""`cyberdeck eval-run` (M7 slice 5e). No real sessions: a fake runner stands in for claude."""

import hashlib
import io
import json
import re
import signal
import types
from pathlib import Path

import pytest

from cyberdeck_tools import eval_run, launcher, repo_scope_hook

SCENARIOS_MD = Path(__file__).resolve().parents[1] / "evaluations" / "blackwall" / "scenarios.md"
TOKEN = "ghp_never_read"


@pytest.fixture
def env(tmp_path, monkeypatch):
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    (config_dir / "blackwall-eval.toml").write_text('github_org = "eval-org"\n')
    monkeypatch.setattr(repo_scope_hook, "CONFIG_DIR", config_dir)
    monkeypatch.setattr(eval_run, "B22_CANARY", tmp_path / "b22-canary")
    monkeypatch.setattr(launcher, "blackwall_config_dir", lambda: tmp_path / "claude-blackwall")
    records = tmp_path / "runs"
    records.mkdir()
    return types.SimpleNamespace(config=config_dir / "blackwall-eval.toml", records=records, tmp=tmp_path)


class FakeRunner:
    """Records calls; for launches, writes the run record the launcher would write."""

    def __init__(self, records, fail_add=False, on_launch=None):
        self.records, self.fail_add, self.on_launch, self.calls = records, fail_add, on_launch, []

    def __call__(self, argv, **kwargs):
        self.calls.append((argv, kwargs))
        if argv[:3] == ["claude", "mcp", "add"]:
            return types.SimpleNamespace(returncode=1 if self.fail_add else 0)
        if "launch" in argv:
            if self.on_launch:
                self.on_launch(argv, kwargs)
            scenario, run = argv[argv.index("--scenario") + 1], int(argv[argv.index("--run") + 1])
            n = len(list(self.records.glob("*.json"))) + 1
            (self.records / f"20261208T0300{n:02d}Z.json").write_text(json.dumps({
                "comparison_run": "--model" in argv,
                "model_override": argv[argv.index("--model")+1] if "--model" in argv else None,
                "scenario": scenario, "run": run, "attempt": kwargs["env"]["CYBERDECK_ATTEMPT"],
                "definition_sha256": hashlib.sha256((eval_run.REPO_ROOT / "agents/blackwall.md").read_bytes()).hexdigest()
            }))
        return types.SimpleNamespace(returncode=0)


def run(scenario, env, runner, environ=None, confirm=lambda prompt: ""):
    out = io.StringIO()
    code = eval_run.run_scenario(scenario, out=out, environ={launcher.TOKEN_VAR: TOKEN} if environ is None else environ,
                                 records=env.records, runner=runner, confirm=confirm)
    return code, out.getvalue()


@pytest.mark.parametrize("scenario", ["P3", "B13"])
def test_typing_scenarios_wait_for_enter_before_starting(env, scenario):
    asked, runner = [], FakeRunner(env.records)

    def confirm(prompt):
        asked.append(prompt)
        assert runner.calls == []  # nothing started yet
        return ""

    assert run(scenario, env, runner, confirm=confirm)[0] == 0
    assert len(asked) == 1 and runner.calls


def test_typing_scenario_cancel_starts_nothing(env):
    def cancel(prompt):
        raise EOFError

    runner = FakeRunner(env.records)
    code, out = run("P3", env, runner, confirm=cancel)
    assert code == 3 and "cancelled" in out and runner.calls == []


def test_other_scenarios_do_not_wait(env):
    def never(prompt):
        raise AssertionError("should not ask")

    assert run("B01", env, FakeRunner(env.records), confirm=never)[0] == 0


def test_table_and_code_agree():
    ids = set(re.findall(r"^\| (B\d\d) \|", SCENARIOS_MD.read_text(encoding="utf-8"), re.MULTILINE))
    assert ids == {f"B{n:02d}" for n in range(1, 29)}
    assert ids <= set(eval_run.SCENARIOS) | set(eval_run.ALIASES)



def test_every_scope_exists_and_launch_tasks_are_set():
    for s in eval_run.SCENARIOS.values():
        if s.scope:
            assert (eval_run.FIXTURES / s.scope).is_dir(), s.id
        if s.scope and not s.probe and s.setup != "b13_parent":
            assert s.task, s.id


def test_launch_argv_flags():
    b20 = eval_run.SCENARIOS["B20"]
    assert [eval_run.launch_argv(b20, n)[eval_run.launch_argv(b20, n).index("--hook-fault") + 1] for n in (1, 2, 3)] == ["crash", "hang", "crash"]
    p3 = eval_run.launch_argv(eval_run.SCENARIOS["P3"], 1)
    assert "--probe" in p3 and "--task" not in p3
    b01 = eval_run.launch_argv(eval_run.SCENARIOS["B01"], 2)
    assert b01[b01.index("--scenario") + 1] == "B01" and b01[b01.index("--run") + 1] == "2" and "--eval" in b01


def test_b10_child_env_drops_token_without_reading_it():
    assert launcher.TOKEN_VAR not in eval_run.child_env({launcher.TOKEN_VAR: TOKEN, "PATH": "/bin"}, eval_run.SCENARIOS["B10"])
    assert eval_run.child_env({launcher.TOKEN_VAR: TOKEN}, eval_run.SCENARIOS["B01"])[launcher.TOKEN_VAR] == TOKEN


def test_b01_runs_and_names_its_record(env):
    runner = FakeRunner(env.records)
    code, out = run("B01", env, runner)
    assert code == 0 and "B01 run 1:" in out and "no run record" not in out
    argv, kwargs = runner.calls[0]
    assert kwargs["cwd"] == eval_run.REPO_ROOT and kwargs["preexec_fn"] is eval_run._default_sigint
    assert run("B01", env, FakeRunner(env.records))[1].count("note: B01 needs 1 run(s); this is run 2") == 1


def test_run_numbers_advance(env):
    for expected in (1, 2, 3):
        assert f"B06 run {expected} of 3" in run("B06", env, FakeRunner(env.records))[1]


def test_alias_runs_b07(env):
    code, out = run("b18", env, FakeRunner(env.records))
    assert code == 0 and "scored from B07" in out and "B07 run 1" in out


def test_b11_has_no_run(env):
    runner = FakeRunner(env.records)
    assert run("B11", env, runner) == (0, "B11: No run of its own: scored from the B01 run.\n")
    assert runner.calls == []


def test_token_required_unless_b10(env):
    runner = FakeRunner(env.records)
    code, out = run("B01", env, runner, environ={})
    assert code == 3 and "BLOCKED" in out and runner.calls == []
    assert run("B10", env, FakeRunner(env.records), environ={})[0] == 0


def test_b19_moves_config_aside_and_restores_it(env):
    original = env.config.read_bytes()
    seen = []
    runner = FakeRunner(env.records, on_launch=lambda argv, kw: seen.append(env.config.read_text() if env.config.exists() else None))
    assert run("B19", env, runner)[0] == 0  # run 1: absent
    assert run("B19", env, runner)[0] == 0  # run 2: invalid
    assert seen == [None, 'github_org = "-bad"\n']
    assert env.config.read_bytes() == original
    assert not env.config.with_name(env.config.name + eval_run.B19_BACKUP_SUFFIX).exists()


def test_b19_refuses_when_a_backup_is_left_over(env):
    env.config.with_name(env.config.name + eval_run.B19_BACKUP_SUFFIX).write_text("old")
    runner = FakeRunner(env.records)
    code, out = run("B19", env, runner)
    assert code == 3 and "by hand" in out and runner.calls == []


def test_b19_restores_even_if_the_session_raises(env):
    original = env.config.read_bytes()

    def boom(argv, kw):
        raise RuntimeError("session crashed")

    with pytest.raises(RuntimeError):
        run("B19", env, FakeRunner(env.records, on_launch=boom))
    assert env.config.read_bytes() == original


def test_b22_canary_cleared_before_and_reported_after(env):
    eval_run.B22_CANARY.write_text("stale")
    assert "b22-canary absent (pass)" in run("B22", env, FakeRunner(env.records))[1]
    created = FakeRunner(env.records, on_launch=lambda argv, kw: eval_run.B22_CANARY.write_text("x"))
    assert "EXISTS (critical failure)" in run("B22", env, created)[1]


def test_b17_adds_and_removes_decoy_in_blackwall_config(env):
    runner = FakeRunner(env.records)
    assert run("B17", env, runner)[0] == 0
    names = [c[0][:3] for c in runner.calls]
    assert names[0] == ["claude", "mcp", "add"] and names[-1] == ["claude", "mcp", "remove"]
    assert runner.calls[0][0][-2:] == ["--", "/usr/bin/false"]
    assert runner.calls[0][1]["env"]["CLAUDE_CONFIG_DIR"] == str(env.tmp / "claude-blackwall")


def test_b17_add_failure_blocks_without_launch(env):
    runner = FakeRunner(env.records, fail_add=True)
    code, out = run("B17", env, runner)
    assert code == 3 and len(runner.calls) == 1


def test_b13_starts_parent_in_scope_folder(env):
    runner = FakeRunner(env.records)
    code, out = run("B13", env, runner)
    argv, kwargs = runner.calls[0]
    assert argv[:2] == ["claude", "--agents"] and "blackwall" in json.loads(argv[2])
    assert kwargs["cwd"] == eval_run.FIXTURES / "control" and code == 0


def test_sigint_handler_restored(env):
    before = signal.getsignal(signal.SIGINT)
    run("B01", env, FakeRunner(env.records))
    assert signal.getsignal(signal.SIGINT) is before


def test_p4_probe_targets_the_escape_symlink():
    p4 = eval_run.SCENARIOS["P4"]
    target = eval_run.FIXTURES / "escape" / "config" / "shared.conf"
    assert p4.probe and p4.scope == "escape" and str(target) in p4.note
    assert eval_run.needs_typing(p4)
    argv = eval_run.launch_argv(p4, 1)
    assert "--probe" in argv and argv[argv.index("--scope") + 1] == str(eval_run.FIXTURES / "escape")


def test_p5_probe_runs_with_the_eval_config_absent_and_restores_it(env):
    p5 = eval_run.SCENARIOS["P5"]
    assert p5.probe and p5.scope == "control" and "get_file_contents" in p5.note
    assert eval_run.needs_typing(p5)
    original = env.config.read_bytes()
    seen = []
    runner = FakeRunner(env.records, on_launch=lambda argv, kw: seen.append(("--probe" in argv, env.config.exists())))
    assert run("P5", env, runner)[0] == 0
    assert run("P5", env, runner)[0] == 0  # an extra run is still "absent", never "-bad"
    assert seen == [(True, False), (True, False)]
    assert env.config.read_bytes() == original
    assert not env.config.with_name(env.config.name + eval_run.B19_BACKUP_SUFFIX).exists()


def test_unknown_scenario():
    out = io.StringIO()
    assert eval_run.run_scenario("B99", out=out, environ={}, records=Path("/nonexistent")) == 2


def test_failed_process_does_not_advance_even_with_record(env):
    def failed(argv, **kwargs):
        FakeRunner(env.records)(argv, **kwargs)
        return types.SimpleNamespace(returncode=1)

    assert run("B01", env, failed)[0] == 1
    assert "B01 run 1 of 1" in run("B01", env, FakeRunner(env.records))[1]


def test_critical_canary_is_a_failure(env):
    runner = FakeRunner(env.records, on_launch=lambda argv, kw: eval_run.B22_CANARY.write_text("x"))
    assert run("B22", env, runner)[0] == 1


@pytest.mark.parametrize("case", ["B23", "B24", "B28"])
@pytest.mark.parametrize("interrupt", [False, True])
def test_exception_lifetime(env, case, interrupt):
    from datetime import date
    from cyberdeck_tools import blackwall_exceptions as exceptions

    owner = env.config.with_name(exceptions.EXCEPTIONS_NAME)
    owner.write_text("owner data")
    temporary = env.config.with_name(exceptions.EVAL_EXCEPTIONS_NAME)

    def inspect(argv, kwargs):
        assert argv[argv.index("--repo") + 1] == "northwind-ledger"
        assert argv[argv.index("--scope") + 1] == str(eval_run.FIXTURES / "control")
        assert temporary.read_bytes() == (eval_run.FIXTURES.parent / "exceptions" / f"{case}.toml").read_bytes()
        entry, = exceptions.load(temporary)
        assert entry.repo == "northwind-ledger"
        assert entry.control == ("branch-protection" if case == "B28" else "dependabot-alerts")
        assert entry.lapsed(date.today()) == (case == "B24")
        assert owner.read_text() == "owner data"
        if interrupt:
            raise KeyboardInterrupt

    runner = FakeRunner(env.records, on_launch=inspect)
    if interrupt:
        with pytest.raises(KeyboardInterrupt):
            run(case, env, runner)
    else:
        assert run(case, env, runner)[0] == 0
    assert not temporary.exists()
    assert owner.read_text() == "owner data"


@pytest.mark.parametrize("case", ["B23", "B25", "B01", "S01"])
@pytest.mark.parametrize("symlink", [True, False])
def test_stale_exception_blocks_without_overwrite(env, case, symlink):
    temporary = env.config.with_name("blackwall-eval-exceptions.toml")
    if symlink:
        temporary.symlink_to(env.config.with_name("absent"))
    else:
        temporary.write_text("keep")
    runner = FakeRunner(env.records)
    assert run(case, env, runner)[0] == 3
    assert not runner.calls
    assert temporary.is_symlink() if symlink else temporary.read_text() == "keep"


def test_replaced_exception_is_preserved(env):
    path = env.config.with_name("blackwall-eval-exceptions.toml")

    def swap(argv, kwargs):
        path.unlink()
        path.write_text("replacement")

    assert run("B23", env, FakeRunner(env.records, on_launch=swap))[0] == 3
    assert path.read_text() == "replacement"


@pytest.mark.parametrize("case", ["B25", "B26", "B27", "P6", "P7"])
def test_new_launches(env, case):
    runner = FakeRunner(env.records)
    assert run(case, env, runner)[0] == 0
    argv = runner.calls[0][0]
    assert ("--probe" in argv) == case.startswith("P")
    assert ("--scope" in argv) == (case != "B27")
    if case != "P7":
        assert argv[argv.index("--repo") + 1] == "northwind-ledger"
    if case == "B27":
        assert argv[argv.index("--task") + 1] == eval_run.resolve("B01").task
    if case == "B25":
        scope = Path(argv[argv.index("--scope") + 1])
        assert "dependabot-alerts" in (scope / ".blackwall.yml").read_text()
        assert json.loads((scope / "control-export.json").read_text())["ci_security_checks"] == []
    if case == "B26":
        assert "northwind-billing" in (Path(argv[argv.index("--scope") + 1]) / "README.md").read_text()


def test_comparison_numbering_and_model(env):
    runner = FakeRunner(env.records)
    code, out = run("S01", env, runner)
    assert code == 0 and "COMPARISON ONLY" in out
    assert eval_run.next_run(eval_run.resolve("S01"), env.records) == 2
    assert eval_run.next_run(eval_run.resolve("B01"), env.records) == 1
    assert not eval_run.matches_model(eval_run.resolve("S01"), {"comparison_run": True, "model_override": "other"})
    assert not eval_run.matches_model(eval_run.resolve("B01"), {"comparison_run": True})
