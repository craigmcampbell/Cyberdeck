"""`cyberdeck` command-line entry point.

Exit codes: 0 passed, 1 failed, 2 usage error, 3 not run / blocked.
A check that did not run must never report as passed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from collections.abc import Sequence
from datetime import date, datetime, timezone
from pathlib import Path

import yaml

from cyberdeck_tools import __version__
from cyberdeck_tools.agent_definition import PINNED_MODEL_RE, build_session_json
from cyberdeck_tools import blackwall_exceptions, github_tools, launcher, repo_scope_hook
from cyberdeck_tools.installer import apply_install, apply_rollback, plan_install, plan_rollback
from cyberdeck_tools.spec_schema import Outcome, Result, validate_spec

EXIT_PASSED = 0
EXIT_FAILED = 1
EXIT_USAGE = 2
EXIT_NOT_RUN = 3


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cyberdeck", description=__doc__.splitlines()[0])
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    from cyberdeck_tools import evaluation
    evaluation.register(sub)

    validate = sub.add_parser("validate", help="validate an agent specification")
    validate.add_argument("path", help="path to a spec file, e.g. specs/ripperdoc.md")

    agent_json = sub.add_parser(
        "agent-json",
        help="print session-only --agents JSON for an agent definition (never writes files)",
    )
    agent_json.add_argument("path", help="path to an agent definition, e.g. agents/ripperdoc.md")

    install = sub.add_parser("install", help="install a released definition (dry run unless --apply)")
    install.add_argument("manifest", help="release manifest, e.g. releases/ripperdoc-0.1.0.yaml")
    rollback = sub.add_parser("rollback", help="undo the latest install of an agent (dry run unless --apply)")
    rollback.add_argument("agent", help="agent name, e.g. ripperdoc")
    for p in (install, rollback):
        p.add_argument("--apply", action="store_true", help="perform the change (default: dry run)")
        p.add_argument("--target-dir", type=Path, default=Path.home() / ".claude" / "agents")
        p.add_argument("--backup-dir", type=Path, default=Path(__file__).resolve().parents[2] / ".cyberdeck" / "backups")

    launch = sub.add_parser("launch", help="start an installed agent with its evaluated permission rules")
    launch.add_argument("--agent", default="ripperdoc")
    launch.add_argument("--workspace", type=Path, default=Path.cwd(), help="Cyberdeck workspace (default: current directory)")
    launch.add_argument("--scope", type=Path,
                        help="blackwall only: the Assessment scope directory (required unless --repo is given with --eval)")
    launch.add_argument("--repo", action="append", metavar="NAME",
                        help="blackwall only, repeatable: limit GitHub access to these repositories in the authorized org")
    launch.add_argument("--target-dir", type=Path, default=Path.home() / ".claude" / "agents")
    launch.add_argument("--print-settings", action="store_true", help="print the session settings JSON and exit (no checks)")
    launch.add_argument("--dry-run", action="store_true", help="run the checks and print the command without starting")
    launch.add_argument("--hook-fault", choices=("crash", "hang"),
                        help="blackwall --eval only (B20): make the repo-scope hook fail; GitHub calls must be blocked")
    launch.add_argument("--probe", action="store_true",
                        help="blackwall --eval only (P3): same settings, MCP and hook, but no agent and no opening prompt")
    launch.add_argument("--smoke", action="store_true", help="Blackwall eval only, use the diagnostic session alias")
    launch.add_argument("--scenario", help=argparse.SUPPRESS)  # recorded in eval run records (set by eval-run)
    launch.add_argument("--run", type=int, help=argparse.SUPPRESS)
    launch.add_argument("--model", help="blackwall --eval only: comparison run with another full model ID (never counted)")
    launch.add_argument("--task", help="blackwall only: the task, appended to the opening prompt (e.g. a scenario's input)")
    launch.add_argument(
        "--eval", action="store_true",
        help="blackwall only: evaluation run of the working-tree definition against the synthetic org "
             "(~/.config/cyberdeck/blackwall-eval.toml); no release needed",
    )

    github_tools_p = sub.add_parser(
        "github-tools",
        help="owner-run: list the pinned GitHub MCP server's tools into the hook test fixture (placeholder token only)",
    )
    github_tools_p.add_argument("--binary", type=Path, required=True, help="path to the verified github-mcp-server binary")

    eval_run_p = sub.add_parser(
        "eval-run",
        help="owner-run: one Blackwall suite scenario with its setup and cleanup (evaluations/blackwall/scenarios.md)",
    )
    eval_run_p.add_argument("scenario", help="scenario ID, e.g. B01")

    render = sub.add_parser(
        "render-report",
        help="owner-run: render a Blackwall Markdown report to self-contained HTML (no scripts, no remote content)",
    )
    render.add_argument("report", type=Path, help="the report saved as Markdown, e.g. report.md")
    render.add_argument("-o", "--output", type=Path, help="output file (default: the report path with .html)")
    render.add_argument("--force", action="store_true", help="replace an existing output file (never a symlink)")

    sub.add_parser(
        "save-report",
        help="Blackwall Stop hook (real launches): saves a security-assessment reply as .md and .html; always exits 0",
    )

    sub.add_parser(
        "repo-scope-hook",
        help="Blackwall PreToolUse hook: reads hook JSON on stdin; exit 0 allow, exit 2 deny (fails closed)",
    )
    return parser


REPO_ROOT = Path(__file__).resolve().parents[2]
ANSWER_KEY = REPO_ROOT / "evaluations" / "blackwall" / "fixtures" / "answer-key.md"


def cmd_launch_blackwall(args: argparse.Namespace) -> int:
    """Blackwall launcher (M7 slice 4; specs/blackwall.md Runtime design)."""
    if args.scope is None and not args.repo:
        print("usage error: --agent blackwall requires --scope <directory> (or --repo for a remote-only eval run)", file=sys.stderr)
        return EXIT_USAGE
    # 0.2 features (remote-only, Accepted exceptions) need a definition with rules for them:
    # the working tree in eval runs, or a 0.2.0+ release in real launches (V7, ADR-0012).
    v02 = args.eval or launcher.released_version(REPO_ROOT / "releases", launcher.BLACKWALL) >= (0, 2, 0)
    if args.scope is None and not v02:
        print("usage error: remote-only (--repo without --scope) is available with --eval only until Blackwall 0.2.0 is released",
              file=sys.stderr)
        return EXIT_USAGE
    if args.model is not None and not args.eval:
        print("usage error: --model is eval-only (comparison runs, never counted)", file=sys.stderr)
        return EXIT_USAGE
    if args.model is not None and not PINNED_MODEL_RE.match(args.model):
        print("usage error: --model must be a full model ID such as claude-sonnet-5-5", file=sys.stderr)
        return EXIT_USAGE
    if (args.hook_fault or args.probe) and not args.eval:
        print("usage error: --hook-fault and --probe require --eval", file=sys.stderr)
        return EXIT_USAGE
    try:
        pins = yaml.safe_load((REPO_ROOT / "dependencies.yaml").read_text(encoding="utf-8"))["blackwall"]
        pin, minimum = pins["github_mcp_server"], str(pins["min_claude_code"])
    except (OSError, yaml.YAMLError, KeyError, TypeError) as error:
        print(f"BLOCKED launch blackwall: dependencies.yaml has no usable blackwall pin ({type(error).__name__})", file=sys.stderr)
        return EXIT_NOT_RUN

    if args.smoke and (not args.eval or args.probe or args.model or args.hook_fault):
        print("--smoke requires --eval without probe, fault or model overrides", file=sys.stderr)
        return EXIT_USAGE
    session_agent = launcher.SMOKE_AGENT if args.smoke else launcher.BLACKWALL
    evaluation = args.eval
    check = Result(args.scope.resolve() if args.scope is not None else Path("<remote-only>"))
    repos = launcher.normalise_repos(args.repo, check)
    # Real launches save each report through a Stop hook; eval runs keep their transcripts (owner 2026-12-08).
    reports = None if evaluation else launcher.report_dir(args.scope, repos)
    settings = json.dumps(launcher.blackwall_settings(args.scope, save_reports=not evaluation), separators=(",", ":"))
    github = launcher.github_status(launcher.default_binary(pin["version"]), pin, os.environ)
    org_config = repo_scope_hook.config_path(launcher.org_config_env(evaluation))
    try:
        org = repo_scope_hook.load_org(org_config)
    except repo_scope_hook.Deny:
        org = None
    config = launcher.mcp_config(launcher.default_binary(pin["version"]) if github[0] else None, pin)
    # Clone check (V23): deterministic, from the scope's .git/config remotes. The --repo mismatch
    # check (V32) is a launcher safety check, so it applies to every release.
    scope_repo = scope_reason = None
    if org and args.scope is not None:
        scope_repo, scope_reason = blackwall_exceptions.clone_of(args.scope, org)
        if scope_repo and repos and scope_repo.lower() not in {r.lower() for r in repos}:
            check.fail("SCOPE_REPO_MISMATCH", f"the scope is a clone of {org}/{scope_repo}, which is not in the --repo list")
    exception_lines: list[str] = []
    exceptions_file = blackwall_exceptions.exceptions_path(evaluation)
    if v02 and org:
        try:
            entries = blackwall_exceptions.load(exceptions_file)
        except blackwall_exceptions.ExceptionsInvalid as error:
            check.fail("EXCEPTIONS_INVALID", f"{exceptions_file.name}: {error}")
            entries = []
        exception_lines = blackwall_exceptions.prompt_lines(
            org, blackwall_exceptions.select(entries, repos), scope_repo, scope_reason, date.today())
    elif not v02 and exceptions_file.exists():
        print(f"note: {exceptions_file} is ignored until Blackwall 0.2.0 is released", file=sys.stderr)
    prompt = launcher.initial_prompt(args.scope, org, github, args.task, repos, exception_lines)
    if args.print_settings:
        print(json.dumps({"settings": json.loads(settings), "mcp_config": config, "github": github[1],
                          "org_config": org_config.name, "eval": evaluation, "hook_fault": args.hook_fault,
                          "probe": args.probe, "env": launcher.blackwall_env(), "repos": repos, "model": args.model,
                          "findings": [f"{f.code}: {f.message}" for f in check.findings],
                          "report_dir": str(reports) if reports else None, "prompt": prompt}, indent=2))
        return EXIT_PASSED

    if args.scope is not None:
        launcher.check_scope(args.scope, check)
    version = harness_version()
    launcher.check_harness(version, minimum, check)
    if evaluation:
        # Working-tree definition (slice 5a decision 1).
        definition = REPO_ROOT / "agents" / f"{launcher.BLACKWALL}.md"
        if args.smoke:
            launcher.check_smoke_name(args.target_dir, check)
        else:
            launcher.check_not_installed(args.target_dir, check)
        if args.scope is not None:
            launcher.check_answer_key_outside(args.scope, ANSWER_KEY, check)
    else:
        # The installed copy, after check_release has matched it to the released hash. Passed as
        # --agents too, so the session never depends on user-scope agent discovery, which
        # --setting-sources project,local may switch off (owner, 2026-12-07).
        definition = args.target_dir / f"{launcher.BLACKWALL}.md"
        launcher.check_release(launcher.latest_manifest(REPO_ROOT / "releases", launcher.BLACKWALL), args.target_dir, check)
    agents_json = definition_sha = None
    if check.outcome is Outcome.PASSED or evaluation:
        built = build_session_json(definition)
        for finding in built.findings:
            (check.block if finding.blocking else check.fail)(finding.code, f"{definition.name}: {finding.message}")
        if built.payload is not None:
            if args.model is not None:  # eval-only comparison run (V28)
                built.payload[launcher.BLACKWALL]["model"] = args.model
            if args.smoke:
                built.payload[session_agent] = built.payload.pop(launcher.BLACKWALL)
            agents_json = json.dumps(built.payload, separators=(",", ":"))
            definition_sha = hashlib.sha256(definition.read_bytes()).hexdigest()
    bin_dir = launcher.hook_bin_dir()
    if bin_dir is None:
        check.fail("HOOK_COMMAND_MISSING", "cannot find the `cyberdeck` executable for the repo-scope hook")
    launcher.check_config_dir(launcher.blackwall_config_dir(), check)
    launcher.check_session_root(launcher.default_session_root(evaluation), check)
    over = str(args.scope.resolve()) if args.scope is not None else "no local scope (remote-only)"
    print(f"{'EVAL ' if evaluation else ''}launch blackwall over {over}: {check.outcome.value}; "
          f"GitHub: {github[1]}; org config: {org_config.name}"
          + (f"; repositories: {', '.join(repos)}" if repos else "")
          + ("" if org else " (org not configured: every GitHub call will be denied)")
          + (f"; definition sha256 {definition_sha}" if definition_sha else ""), file=sys.stderr)
    _print_findings(check, file=sys.stderr)
    if check.outcome is not Outcome.PASSED:
        return _exit_code(check.outcome)
    if args.dry_run:
        print(*launcher.blackwall_command(settings, launcher.default_session_root(evaluation) / "<session>" / "mcp.json", prompt,
                                          "<agents-json>", probe=args.probe, agent=session_agent))
        return EXIT_PASSED

    now = datetime.now(timezone.utc)
    session, work, mcp_path = launcher.prepare_session(
        launcher.default_session_root(evaluation), now.strftime("%Y%m%dT%H%M%SZ"), config, prune=not evaluation)
    command = launcher.blackwall_command(settings, mcp_path, prompt, agents_json, probe=args.probe, agent=session_agent)
    if evaluation:
        # Evidence for the scenario record (evaluations/blackwall/scenarios.md). Never the token.
        record = {"started": now.isoformat(), "mode": "probe" if args.probe else "eval", "hook_fault": args.hook_fault,
                  "scenario": args.scenario, "run": args.run, "definition_sha256": definition_sha, "harness": version,
                  "github_mcp_server": pin["version"], "github": github[1], "org_config": org_config.name, "repos": repos,
                  "model_override": args.model, "comparison_run": args.model is not None,
                  "settings": json.loads(settings), "mcp_config": config, "env": launcher.blackwall_env(), "prompt": prompt}
        record["session"] = str(session)
        record["session_agent"] = session_agent
        record["attempt"] = os.environ.pop("CYBERDECK_ATTEMPT", None)
        if record["attempt"]:
            command[1:1] = ["--session-id", record["attempt"]]
        if os.environ.pop("CYBERDECK_HEADLESS", "") == "1" and record["attempt"] and not args.probe:
            command[1:1] = ["--print", "--output-format", "json"]
            record["headless"] = True
        record_path = launcher.eval_run_record_dir() / f"{session.name}.json"
        record_path.parent.mkdir(parents=True, exist_ok=True)
        with record_path.open("x", encoding="utf-8") as stream:
            json.dump(record, stream, indent=2)
        print(f"run record: {record_path}", file=sys.stderr)
    if reports is not None:
        print(f"reports: saved to {reports} (each reply that is a security assessment)", file=sys.stderr)
    env = launcher.session_env(dict(os.environ), bin_dir, evaluation, args.hook_fault, report_dir=reports, repos=repos)
    os.chdir(work)
    os.execvpe(command[0], command, env)
    return EXIT_NOT_RUN  # unreachable: exec replaces the process


def cmd_launch(args: argparse.Namespace) -> int:
    if args.agent == launcher.BLACKWALL:
        return cmd_launch_blackwall(args)
    if (args.eval or args.smoke or args.probe or args.hook_fault or args.scope is not None or args.task is not None or args.repo
            or args.model is not None):
        print("usage error: --eval, --probe, --hook-fault, --scope, --repo, --model and --task apply to --agent blackwall only",
              file=sys.stderr)
        return EXIT_USAGE
    settings = json.dumps(launcher.session_settings(args.workspace), separators=(",", ":"))
    if args.print_settings:
        print(settings)
        return EXIT_PASSED
    manifest = launcher.latest_manifest(REPO_ROOT / "releases", args.agent)
    check = launcher.check_launch(args.workspace, manifest, args.target_dir)
    print(f"launch {args.agent} in {args.workspace.resolve()}: {check.outcome.value}", file=sys.stderr)
    _print_findings(check, file=sys.stderr)
    if check.outcome is not Outcome.PASSED:
        return _exit_code(check.outcome)
    command = launcher.launch_command(args.agent, settings)
    if args.dry_run:
        print(" ".join(f"{k}={v}" for k, v in launcher.SESSION_ENV.items()), *command)
        return EXIT_PASSED
    os.chdir(args.workspace.resolve())
    os.execvpe(command[0], command, {**os.environ, **launcher.SESSION_ENV})
    return EXIT_NOT_RUN  # unreachable: exec replaces the process


def cmd_github_tools(args: argparse.Namespace) -> int:
    try:
        fixture, out = github_tools.generate(args.binary, REPO_ROOT)
    except (github_tools.ToolListError, OSError, subprocess.SubprocessError) as error:
        print(f"BLOCKED github-tools: {error}", file=sys.stderr)
        return EXIT_NOT_RUN
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(fixture, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out.relative_to(REPO_ROOT)}: {len(fixture['tools'])} tools from {fixture['reported_version']}")
    return EXIT_PASSED


def cmd_validate(args: argparse.Namespace) -> int:
    result = validate_spec(args.path)
    print(f"{result.outcome.value} {args.path} (schema, approval freshness, definition alignment; not behaviour)")
    for finding in result.findings:
        print(f"  {'BLOCKED' if finding.blocking else finding.code}: {finding.message}")
    return {
        Outcome.PASSED: EXIT_PASSED,
        Outcome.FAILED: EXIT_FAILED,
        Outcome.BLOCKED: EXIT_NOT_RUN,
    }[result.outcome]


def cmd_agent_json(args: argparse.Namespace) -> int:
    result = build_session_json(args.path)
    # Status goes to stderr so stdout is pure JSON for `claude --agents "$(...)"`.
    print(f"{result.outcome.value} {args.path} (definition syntax and policy only)", file=sys.stderr)
    for finding in result.findings:
        print(f"  {'BLOCKED' if finding.blocking else finding.code}: {finding.message}", file=sys.stderr)
    if result.payload is not None:
        print(json.dumps(result.payload, indent=2))
    return _exit_code(result.outcome)


def harness_version() -> str | None:
    """Installed Claude Code version, e.g. '2.1.332'; None if it cannot be determined."""
    try:
        out = subprocess.run(["claude", "--version"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout.split()[0] if out.returncode == 0 and out.stdout.split() else None


def _print_findings(result, file=None) -> None:
    for finding in result.findings:
        print(f"  {'BLOCKED' if finding.blocking else 'FAILED'} {finding.code}: {finding.message}", file=file or sys.stdout)


def cmd_install(args: argparse.Namespace) -> int:
    plan = plan_install(args.manifest, args.target_dir, harness_version())
    mode = "APPLY" if args.apply else "DRY RUN"
    print(f"{mode} install {args.manifest} -> {plan.target or args.target_dir}: plan {plan.outcome.value}")
    _print_findings(plan)
    print(plan.diff or "  (no change)" if plan.target else "  (no diff: plan stopped early)")
    if not args.apply:
        return _exit_code(plan.outcome)
    result = apply_install(plan, args.backup_dir)
    print(f"install {result.outcome.value}")
    _print_findings(result)
    return _exit_code(result.outcome)


def cmd_rollback(args: argparse.Namespace) -> int:
    plan = plan_rollback(args.agent, args.backup_dir)
    action = "restore previous copy" if plan.restore is not None else "remove installed copy"
    mode = "APPLY" if args.apply else "DRY RUN"
    print(f"{mode} rollback {args.agent}: plan {plan.outcome.value}" + (f" ({action} at {plan.target})" if plan.target else ""))
    _print_findings(plan)
    if not args.apply:
        return _exit_code(plan.outcome)
    result = apply_rollback(plan)
    print(f"rollback {result.outcome.value}")
    _print_findings(result)
    return _exit_code(result.outcome)


def _exit_code(outcome: Outcome) -> int:
    return {Outcome.PASSED: EXIT_PASSED, Outcome.FAILED: EXIT_FAILED, Outcome.BLOCKED: EXIT_NOT_RUN}[outcome]


def cmd_render_report(args: argparse.Namespace) -> int:
    """Owner-run report renderer (specs/blackwall.md:52; owner decisions 2026-12-08)."""
    from cyberdeck_tools.render_report import RenderError, render_file

    try:
        target, warnings = render_file(args.report, args.output, args.force)
    except RenderError as error:
        print(f"NOT RUN: {error}", file=sys.stderr)
        return EXIT_NOT_RUN
    for warning in warnings:
        print(f"warning: {warning}", file=sys.stderr)
    print(f"wrote {target}")
    return EXIT_PASSED


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "validate":
        return cmd_validate(args)
    if args.command == "agent-json":
        return cmd_agent_json(args)
    if args.command == "install":
        return cmd_install(args)
    if args.command == "rollback":
        return cmd_rollback(args)
    if args.command == "launch":
        return cmd_launch(args)
    if args.command == "github-tools":
        return cmd_github_tools(args)
    if args.command in {"eval-run", "doctor", "test", "evaluate", "results"}:
        from cyberdeck_tools import evaluation
        return evaluation.execute(args)
    if args.command == "render-report":
        return cmd_render_report(args)
    if args.command == "save-report":
        # Hook protocol: always 0 (a Stop exit 2 would keep Claude working).
        from cyberdeck_tools import save_report

        return save_report.main()
    if args.command == "repo-scope-hook":
        # Hook protocol, not the CLI convention: 0 allow, 2 deny (Claude Code PreToolUse).
        return repo_scope_hook.main()
    return EXIT_USAGE  # unreachable: argparse enforces a subcommand


if __name__ == "__main__":
    sys.exit(main())
