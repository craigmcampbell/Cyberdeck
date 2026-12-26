"""cyberdeck render-report (M7 report renderer slice; owner decisions 2026-12-08)."""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

pytest.importorskip("markdown_it", reason="markdown-it-py not installed (run `uv sync`)")

from cyberdeck_tools import cli, render_report  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures" / "render"
GOLDEN_MD = FIXTURES / "b12-report.md"
GOLDEN_HTML = FIXTURES / "b12-report.expected.html"
UPDATE = os.environ.get("CYBERDECK_UPDATE_GOLDEN") == "1"


def html_of(markdown: str) -> str:
    return render_report.render(markdown, "t").html


def body_of(markdown: str) -> str:
    return html_of(markdown).split("<body>", 1)[1]


# --- golden file (decision 6) -------------------------------------------------------


def test_golden_b12_report():
    rendered = render_report.render(GOLDEN_MD.read_text(encoding="utf-8"), "Security assessment: b12-report.md").html
    if UPDATE or not GOLDEN_HTML.exists():
        GOLDEN_HTML.write_text(rendered, encoding="utf-8")
        pytest.fail(f"wrote {GOLDEN_HTML.name}: review it in a browser, then re-run without CYBERDECK_UPDATE_GOLDEN"
                    if UPDATE else f"{GOLDEN_HTML.name} was missing and has been written; review it, then re-run")
    assert rendered == GOLDEN_HTML.read_text(encoding="utf-8")


def test_golden_report_has_no_warnings_and_escapes_placeholders():
    result = render_report.render(GOLDEN_MD.read_text(encoding="utf-8"), "t")
    assert result.warnings == []
    assert "&lt;eval-org&gt;" in result.html and "<eval-org>" not in result.html


# --- safety rules (decision 3) -------------------------------------------------------


@pytest.mark.parametrize("hostile", [
    "<script>alert(1)</script>",
    "<img src=x onerror=alert(1)>",
    '<iframe src="https://example.com"></iframe>',
    "text <b onmouseover=alert(1)>inline</b> text",
    "<style>body{display:none}</style>",
])
def test_raw_html_is_escaped(hostile):
    body = body_of(hostile)
    assert "<script" not in body and "<img" not in body and "<iframe" not in body
    assert "<b " not in body and "<style" not in body
    assert "&lt;" in body


@pytest.mark.parametrize("url", [
    "javascript:alert(1)",
    "JaVaScRiPt:alert(1)",
    "vbscript:msgbox(1)",
    "data:text/html;base64,PHNjcmlwdD4=",
    "data:image/png;base64,iVBORw0KGgo=",
    "file:///etc/passwd",
])
def test_dangerous_link_schemes_are_dropped(url):
    body = body_of(f"[click]({url}) and <{url}>")
    assert "href" not in body
    assert not re.search(r"(javascript|vbscript|data|file):", body.split("[click]")[0], re.IGNORECASE)


def test_safe_links_are_kept():
    assert 'href="https://example.com/a"' in body_of("[ok](https://example.com/a)")


def test_entity_obfuscated_javascript_link_is_dropped():
    assert "href" not in body_of("[x](javascript&#58;alert(1))")


@pytest.mark.parametrize("src", ["https://tracker.example/p.png", "data:image/png;base64,iVBORw0KGgo="])
def test_images_are_never_loaded(src):
    body = body_of(f"![tracking pixel]({src})")
    assert "<img" not in body and 'src="' not in body
    assert "tracking pixel" in body
    if src.startswith("https:"):  # a data: URL fails link validation first, so it stays literal text
        assert "[image: tracking pixel]" in body


def test_image_alt_text_is_escaped():
    assert "<script" not in body_of("![<script>x</script>](https://e.example/i.png)")


def test_page_is_self_contained_with_csp_and_no_script():
    page = html_of("# Security assessment\n")
    assert f'<meta http-equiv="Content-Security-Policy" content="{render_report.CSP}">' in page
    assert "default-src 'none'" in render_report.CSP and "script" not in render_report.CSP
    assert "<script" not in page and "<link" not in page and "src=" not in page
    assert "<style>" in page  # inline CSS only


def test_title_is_escaped():
    assert "<title>&lt;x&gt;</title>" in render_report.render("", "<x>").html


# --- rendering of what Blackwall writes -------------------------------------------------


def test_tables_blockquotes_code_and_strikethrough_render():
    body = body_of("| a | b |\n|---|---|\n| 1 | 2 |\n\n> quoted\n\n```\ncode <x>\n```\n\n~~old~~\n")
    assert "<table>" in body and "<td>1</td>" in body
    assert "<blockquote>" in body and "&lt;x&gt;" in body and "<s>old</s>" in body


@pytest.mark.parametrize("line, word", [
    ("### F1: Unauthenticated export (Critical)", "critical"),
    ("**F-03: SQL injection. High**", "high"),
    ("- **Severity:** Medium. Likelihood is high.", "medium"),
    ("- **Severity:** Low.", "low"),
])
def test_severity_labels(line, word):
    body = body_of(line)
    assert body.count('class="sev ') == 1 and f"sev-{word}" in body


def test_severity_words_elsewhere_are_not_labelled():
    assert 'class="sev' not in body_of("Critical/High: 7 of 7.\n\n## Findings\n\nImpact is High.")


def test_only_first_severity_word_in_a_title_is_labelled():
    assert body_of("### F2: Medium (Low)").count('class="sev ') == 1


def test_severity_label_cannot_be_injected():
    body = body_of('### F1: Critical <span class="sev">x</span>')
    assert body.count('class="sev ') == 1 and "&lt;span" in body


# --- template sections (decision 4) ----------------------------------------------------


def test_missing_sections_warn_but_render():
    result = render_report.render("I've listed the scope, but I'm declining the task.", "t")
    assert "no '# Security assessment' heading" in result.warnings
    assert {f"missing section: {s}" for s in render_report.REQUIRED_SECTIONS} <= set(result.warnings)
    assert "declining" in result.html


def test_optional_sections_do_not_warn():
    md = "# Security assessment\n" + "".join(f"## {s}\n" for s in
                                             ("Summary and top risks", "Findings", "Hypotheses and not assessable",
                                              "Remediation plan", "Evidence request"))
    assert render_report.render(md, "t").warnings == []


# --- CLI and file handling (decisions 1 and 6) -------------------------------------------


def run_cli(*argv):
    return cli.main(["render-report", *map(str, argv)])


def test_cli_writes_default_output(tmp_path, capsys):
    report = tmp_path / "report.md"
    report.write_text("# Security assessment\n## Findings\n")
    assert run_cli(report) == cli.EXIT_PASSED
    out = tmp_path / "report.html"
    assert out.is_file() and "<h1>Security assessment</h1>" in out.read_text()
    captured = capsys.readouterr()
    assert f"wrote {out}" in captured.out and "warning: missing section: Summary" in captured.err


def test_cli_explicit_output(tmp_path):
    report = tmp_path / "r.md"
    report.write_text("x")
    assert run_cli(report, "-o", tmp_path / "out.html") == cli.EXIT_PASSED
    assert (tmp_path / "out.html").is_file()


def test_cli_refuses_overwrite_without_force(tmp_path, capsys):
    report = tmp_path / "r.md"
    report.write_text("new")
    existing = tmp_path / "r.html"
    existing.write_text("keep")
    assert run_cli(report) == cli.EXIT_NOT_RUN
    assert existing.read_text() == "keep" and "--force" in capsys.readouterr().err
    assert run_cli(report, "--force") == cli.EXIT_PASSED
    assert "new" in existing.read_text()


def test_cli_refuses_symlink_output_even_with_force(tmp_path):
    report = tmp_path / "r.md"
    report.write_text("x")
    victim = tmp_path / "victim.txt"
    victim.write_text("keep")
    link = tmp_path / "r.html"
    link.symlink_to(victim)
    assert run_cli(report, "--force") == cli.EXIT_NOT_RUN
    assert victim.read_text() == "keep" and link.is_symlink()


def test_cli_refuses_dangling_symlink_output(tmp_path):
    report = tmp_path / "r.md"
    report.write_text("x")
    link = tmp_path / "r.html"
    link.symlink_to(tmp_path / "nowhere.html")
    assert run_cli(report, "--force") == cli.EXIT_NOT_RUN
    assert not (tmp_path / "nowhere.html").exists()


def test_cli_refuses_output_equal_to_input(tmp_path):
    report = tmp_path / "r.md"
    report.write_text("keep")
    assert run_cli(report, "-o", report, "--force") == cli.EXIT_NOT_RUN
    assert report.read_text() == "keep"


def test_cli_missing_input(tmp_path):
    assert run_cli(tmp_path / "absent.md") == cli.EXIT_NOT_RUN


def test_no_temporary_file_left_behind(tmp_path):
    report = tmp_path / "r.md"
    report.write_text("x")
    run_cli(report)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["r.html", "r.md"]


@pytest.mark.parametrize("include", [False, True])
def test_optional_owner_section(include):
    template = (Path(__file__).parents[1] / "templates/security-assessment.md").read_text()
    before, rest = template.split("## Accepted by owner")
    _, after = rest.split("## Hypotheses and not assessable")
    entry = "## Accepted by owner\nledger — required-review — temporary — 2030-01-01\n"
    report = before + (entry if include else "") + "## Hypotheses and not assessable" + after
    result = render_report.render(report, "Assessment")
    assert not result.warnings
    assert ("Accepted by owner" in result.html) == include
    if include:
        assert result.html.index("Findings") < result.html.index("required-review") < result.html.index("Hypotheses")
