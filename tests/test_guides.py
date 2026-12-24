"""Keep user-facing examples aligned with the CLI (Blackwall V19)."""
import argparse
import ast
import inspect
import re
from pathlib import Path

from cyberdeck_tools import cli, launcher, agent_definition, installer

ROOT = cli.REPO_ROOT
GUIDES = ROOT / "docs/guides"
BLACKWALL = (GUIDES / "blackwall.md").read_text()
RIPPERDOC = (GUIDES / "ripperdoc.md").read_text()


def test_reference_lists_every_command_and_guides_cover_flags():
    parser = cli.build_parser()
    commands = next(a.choices for a in parser._actions if isinstance(a, argparse._SubParsersAction))
    reference = (ROOT / "docs/cli.md").read_text()
    for name in commands:
        assert re.search(rf"`{re.escape(name)}(?: |`)", reference), name
    for action in commands["launch"]._actions:
        for flag in action.option_strings:
            if flag in ("-h", "--help"):
                continue
            guides = [BLACKWALL, RIPPERDOC]
            if flag == "--workspace":
                guides = [RIPPERDOC]
            elif flag not in {"--agent", "--target-dir", "--print-settings", "--dry-run"}:
                guides = [BLACKWALL]
            for guide in guides:
                assert re.search(rf"{flag}(?![\w-])", guide), flag


def diagnostics(source):
    for call in ast.walk(ast.parse(inspect.getsource(source))):
        if isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute):
            if call.func.attr in {"block", "fail"} and call.args and isinstance(call.args[0], ast.Constant):
                yield call.args[0].value


def test_guides_explain_launcher_diagnostics():
    shared = set(diagnostics(launcher.check_release)) | set(diagnostics(installer.load_manifest))
    for code in shared | set(diagnostics(launcher.check_launch)) | set(diagnostics(cli.cmd_launch)):
        assert f"`{code}`" in RIPPERDOC
    blackwall = set(diagnostics(launcher)) - set(diagnostics(launcher.check_launch))
    definitions = set(re.findall(r'"([A-Z_]{4,})"', inspect.getsource(agent_definition)))
    for code in shared | blackwall | set(diagnostics(cli.cmd_launch_blackwall)) | definitions:
        assert f"`{code}`" in BLACKWALL


def test_readme_links_to_guides():
    readme = (ROOT / "README.md").read_text()
    for name in ("blackwall", "ripperdoc"):
        assert f"(docs/guides/{name}.md)" in readme
