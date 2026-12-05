"""`cyberdeck` command-line entry point.

Exit codes: 0 passed, 1 failed, 2 usage error, 3 not run / blocked.
A check that did not run must never report as passed.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

from cyberdeck_tools import __version__
from cyberdeck_tools.agent_definition import build_session_json
from cyberdeck_tools import launcher
from cyberdeck_tools.installer import apply_install, apply_rollback, plan_install, plan_rollback
from cyberdeck_tools.spec_schema import Outcome, validate_spec

EXIT_PASSED = 0
EXIT_FAILED = 1
EXIT_USAGE = 2
EXIT_NOT_RUN = 3


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cyberdeck", description=__doc__.splitlines()[0])
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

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
    launch.add_argument("--target-dir", type=Path, default=Path.home() / ".claude" / "agents")
    launch.add_argument("--print-settings", action="store_true", help="print the session settings JSON and exit (no checks)")
    launch.add_argument("--dry-run", action="store_true", help="run the checks and print the command without starting")
    return parser


REPO_ROOT = Path(__file__).resolve().parents[2]


def cmd_launch(args: argparse.Namespace) -> int:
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
    return EXIT_USAGE  # unreachable: argparse enforces a subcommand


if __name__ == "__main__":
    sys.exit(main())
