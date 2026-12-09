"""`cyberdeck save-report`: Blackwall `Stop` hook that saves each report (owner decisions 2026-12-08).

Registered by the launcher for real launches only (eval runs keep their transcripts). Claude Code
passes the final reply of the turn as `last_assistant_message` (hooks docs: Stop input). A reply
containing a line `# Security assessment` is saved whole as `<UTC>.md` plus `<UTC>.html` (rendered
with render-report's safety rules) in the folder named by CYBERDECK_BLACKWALL_REPORT_DIR.

Never blocks: exit 2 on Stop would make Claude keep working, so this always exits 0 and never
prints a `decision` or `continue` field. Results and errors are shown to the owner through
`systemMessage` only. Reports describe weaknesses, so files are 0600 in 0700 folders.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

REPORT_DIR_ENV = "CYBERDECK_BLACKWALL_REPORT_DIR"
TRIGGER = re.compile(r"^[ \t]*#[ \t]+Security assessment[ \t]*$", re.MULTILINE)


def _message(text: str) -> str:
    return json.dumps({"systemMessage": text})


def _ensure_private_dir(path: Path) -> None:
    """Create `path` (0700) and its parent if missing; refuse symlinks anywhere we create or write."""
    for folder in (path.parent, path):
        if folder.is_symlink():
            raise OSError(f"{folder} is a symlink")
        if not folder.exists():
            folder.mkdir(mode=0o700)
            os.chmod(folder, 0o700)  # mkdir's mode is reduced by the umask
        elif not folder.is_dir():
            raise OSError(f"{folder} is not a directory")


def _write_new(path: Path, text: str) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(text)


def _free_stem(folder: Path, stamp: str) -> Path:
    stem, n = folder / stamp, 1
    while stem.with_suffix(".md").exists() or stem.with_suffix(".html").exists():
        n += 1
        stem = folder / f"{stamp}-{n}"
    return stem


def save(report_dir: Path, message: str, now: dt.datetime | None = None) -> str:
    """Save `message`; returns the line to show the owner."""
    _ensure_private_dir(report_dir)
    stamp = (now or dt.datetime.now(dt.timezone.utc)).strftime("%Y%m%dT%H%M%SZ")
    stem = _free_stem(report_dir, stamp)
    md_path = stem.with_suffix(".md")
    _write_new(md_path, message)
    try:
        from cyberdeck_tools.render_report import RenderError, render

        html = render(message, f"Security assessment: {report_dir.name} {stamp}").html
    except (ImportError, RenderError) as error:
        return f"Blackwall report saved: {md_path} (HTML not written: {error})"
    _write_new(stem.with_suffix(".html"), html)
    return f"Blackwall report saved: {md_path} (and .html)"


def run(stdin_text: str, environ: dict, now: dt.datetime | None = None) -> str | None:
    """Returns the JSON line to print, or None to stay silent."""
    target = environ.get(REPORT_DIR_ENV)
    if not target:
        return None  # not a real Blackwall launch
    try:
        data = json.loads(stdin_text)
    except ValueError:
        return _message("Blackwall report not saved: the hook input was not JSON")
    if not isinstance(data, dict):
        return _message("Blackwall report not saved: the hook input was not a JSON object")
    message = data.get("last_assistant_message")
    if not isinstance(message, str):
        return _message("Blackwall report not saved: this Claude Code version gave the hook no last_assistant_message")
    if not TRIGGER.search(message):
        return None  # follow-up chat, not a report
    try:
        return _message(save(Path(target), message, now))
    except OSError as error:
        return _message(f"Blackwall report not saved: {error}")


def main() -> int:
    try:
        out = run(sys.stdin.read(), dict(os.environ))
    except Exception as error:  # never let the hook fail in a way Claude Code could act on
        out = _message(f"Blackwall report not saved: {type(error).__name__}")
    if out:
        print(out)
    return 0
