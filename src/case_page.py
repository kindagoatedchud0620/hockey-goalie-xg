"""W4-I1 (D97): the case study as a site page, built from docs/case_study.md. Information only: nothing here reads or writes a live file.

  site/case_study.html   the one-page case study (its numbers are checked by tests/test_number_audit.py)
"""
import re
from pathlib import Path

from markdown_it import MarkdownIt

import site_pages as sp

ROOT = Path(__file__).resolve().parent.parent
CASE = ROOT / "docs" / "case_study.md"
MD = MarkdownIt("commonmark").enable("table")


def case_body(text: str) -> str:
    """The Markdown body without its first title line (the page shell writes the title)."""
    return MD.render(re.sub(r"\A# [^\n]*\n", "", text, count=1))


def write(out, css: str = "", footer: str = "", src: Path = CASE) -> Path | None:
    if not Path(src).exists():
        return None
    path = Path(out) / "case_study.html"
    path.write_text(sp.shell("Case study: Leafs goaltending", case_body(Path(src).read_text()), 0, css, footer))
    return path
