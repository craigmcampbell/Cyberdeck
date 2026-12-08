"""`cyberdeck render-report`: Blackwall Markdown report to a self-contained HTML file (M7 report renderer slice).

Owner-run (specs/blackwall.md:52). Report text is untrusted: it quotes the Assessment scope, which can
hold hostile content. Rules (owner decisions 2026-12-08):
- raw HTML in the report is escaped, never passed through (markdown-it `html: False`);
- `javascript:`, `vbscript:`, `data:` and `file:` links are dropped;
- images are never loaded (rendered as their alt text);
- one file, inline CSS, no JavaScript, and a CSP of `default-src 'none'; style-src 'unsafe-inline'`.
Missing template sections produce warnings, never a refusal.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

CSP = "default-src 'none'; style-src 'unsafe-inline'"
BAD_SCHEME = re.compile(r"^(javascript|vbscript|data|file):")
SEVERITY = re.compile(r"\b(Critical|High|Medium|Low)\b")
FINDING_TITLE = re.compile(r"^\W*F-?\d+\b")
SEVERITY_LINE = re.compile(r"^\W*Severity\b")
# Sections templates/security-assessment.md requires for every use case (threat model and
# readiness signals are use-case specific). Matched on the start of a level-2 heading.
REQUIRED_SECTIONS = ("Summary", "Findings", "Hypotheses", "Remediation plan", "Evidence request")

CSS = """
body { font: 15px/1.5 -apple-system, "Segoe UI", Helvetica, Arial, sans-serif; color: #1b1f24; max-width: 52rem; margin: 2rem auto; padding: 0 1rem; }
h1 { font-size: 1.7rem; border-bottom: 2px solid #1b1f24; padding-bottom: .3rem; }
h2 { font-size: 1.3rem; border-bottom: 1px solid #c8ccd1; padding-bottom: .2rem; margin-top: 2rem; }
h3 { font-size: 1.1rem; margin-top: 1.5rem; }
code { font: .9em ui-monospace, Menlo, Consolas, monospace; background: #f1f3f5; padding: .1em .3em; border-radius: 3px; overflow-wrap: anywhere; }
pre { background: #f1f3f5; padding: .75rem; border-radius: 4px; white-space: pre-wrap; overflow-wrap: anywhere; }
pre code { background: none; padding: 0; }
table { border-collapse: collapse; width: 100%; table-layout: auto; }
th, td { border: 1px solid #c8ccd1; padding: .3rem .5rem; text-align: left; vertical-align: top; overflow-wrap: anywhere; }
th { background: #f1f3f5; }
blockquote { border-left: 3px solid #c8ccd1; margin-left: 0; padding-left: 1rem; color: #4a5058; }
.sev { display: inline-block; font-size: .8em; font-weight: 700; padding: 0 .4em; border-radius: 3px; color: #fff; }
.sev-critical { background: #8b0000; } .sev-high { background: #c0392b; }
.sev-medium { background: #b9770e; } .sev-low { background: #2e6da4; }
@media print { body { margin: 0; max-width: none; } .sev { border: 1px solid #000; -webkit-print-color-adjust: exact; print-color-adjust: exact; } }
"""


class RenderError(Exception):
    """The report could not be rendered or written; nothing was written."""


@dataclass
class Rendered:
    html: str
    warnings: list[str] = field(default_factory=list)


def safe_link(url: str) -> bool:
    """Link validator: drops script-capable and local schemes, after removing whitespace and controls."""
    compact = re.sub(r"[\x00-\x20\x7f]", "", url).lower()
    return not BAD_SCHEME.match(compact)


def _parser():
    try:
        from markdown_it import MarkdownIt
        from markdown_it.common.utils import escapeHtml
        from markdown_it.token import Token
    except ImportError as error:  # dependency not installed (ADR-0008 amendment)
        raise RenderError("markdown-it-py is not installed; run `uv sync`") from error

    md = MarkdownIt("commonmark", {"html": False}).enable(["table", "strikethrough"])
    md.validateLink = safe_link

    def image(self, tokens, idx, options, env):
        alt = self.renderInlineAsText(tokens[idx].children or [], options, env)
        return f'<span class="img-alt">[image: {escapeHtml(alt)}]</span>'

    md.add_render_rule("image", image)

    def severity_labels(state):
        """Coloured label for the first severity word in a Finding title or a Severity line."""
        for token in state.tokens:
            if token.type != "inline" or not token.children:
                continue
            if not (FINDING_TITLE.match(token.content) or SEVERITY_LINE.match(token.content)):
                continue
            children = []
            done = False
            for child in token.children:
                match = SEVERITY.search(child.content) if child.type == "text" and not done else None
                if match is None:
                    children.append(child)
                    continue
                word = match.group(1)
                before, after = child.content[:match.start()], child.content[match.end():]
                if before:
                    children.append(Token("text", "", 0, content=before))
                children.append(Token("html_inline", "", 0,
                                      content=f'<span class="sev sev-{word.lower()}">{word}</span>'))
                if after:
                    children.append(Token("text", "", 0, content=after))
                done = True
            token.children = children

    md.core.ruler.push("severity_labels", severity_labels)
    return md, escapeHtml


def section_warnings(markdown: str) -> list[str]:
    headings = [m.group(1).strip() for m in re.finditer(r"^##[ \t]+(.+?)[ \t#]*$", markdown, re.MULTILINE)]
    warnings = []
    if not re.search(r"^#[ \t]+Security assessment\b", markdown, re.MULTILINE):
        warnings.append("no '# Security assessment' heading")
    for section in REQUIRED_SECTIONS:
        if not any(h.lower().startswith(section.lower()) for h in headings):
            warnings.append(f"missing section: {section}")
    return warnings


def render(markdown: str, title: str) -> Rendered:
    md, escape = _parser()
    body = md.render(markdown)
    page = (
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
        f"<meta http-equiv=\"Content-Security-Policy\" content=\"{CSP}\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        f"<title>{escape(title)}</title>\n<style>{CSS}</style>\n</head>\n<body>\n{body}</body>\n</html>\n"
    )
    return Rendered(page, section_warnings(markdown))


def output_path(source: Path, output: Path | None) -> Path:
    return output if output is not None else source.with_suffix(".html")


def render_file(source: Path, output: Path | None = None, force: bool = False) -> tuple[Path, list[str]]:
    """Render `source` to `output` (default `<source>.html`). Refuses: a missing or non-file source,
    an output that is the source, an output that is a symlink (even with --force), and an existing
    output without --force. Writes through a temporary file, then replaces."""
    if not source.is_file():
        raise RenderError(f"{source} is not a file")
    target = output_path(source, output)
    if target.is_symlink():
        raise RenderError(f"{target} is a symlink; refusing to write through it")
    if target.exists() and target.resolve() == source.resolve():
        raise RenderError(f"{target} is the input file")
    if target.exists() and not force:
        raise RenderError(f"{target} already exists; use --force to replace it")
    if not target.parent.is_dir():
        raise RenderError(f"{target.parent} is not a directory")
    try:
        text = source.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise RenderError(f"cannot read {source}: {error}") from error
    result = render(text, f"Security assessment: {source.name}")
    temporary = target.with_name(f".{target.name}.tmp")
    try:
        temporary.write_text(result.html, encoding="utf-8")
        temporary.replace(target)
    except OSError as error:
        temporary.unlink(missing_ok=True)
        raise RenderError(f"cannot write {target}: {error}") from error
    return target, result.warnings
