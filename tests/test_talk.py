"""W4-I2 (D97): the talk. Marp Markdown (talk/talk.md) and its PDF (talk/talk.pdf, built with @marp-team/marp-cli 4.5.1 + Chrome)."""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TALK = ROOT / "talk" / "talk.md"
PDF = ROOT / "talk" / "talk.pdf"


def _slides():
    text = TALK.read_text()
    body = text.split("\n---\n", 1)[1]               # drop the front matter
    return [s for s in body.split("\n---\n") if s.strip()]


def test_about_fifteen_slides_and_marp_front_matter():
    if not TALK.exists():
        pytest.skip("no talk yet")
    assert TALK.read_text().startswith("---\nmarp: true"), "Marp front matter is missing"
    assert 13 <= len(_slides()) <= 17, len(_slides())


def test_every_slide_has_a_title():
    for s in _slides():
        assert any(line.startswith("# ") for line in s.splitlines()), s[:60]


def test_the_build_command_is_written_in_the_talk():
    text = TALK.read_text()
    assert "@marp-team/marp-cli@4.5.1 --pdf talk/talk.md" in text


def test_pdf_exists_and_is_a_pdf():
    if not PDF.exists():
        pytest.skip("talk/talk.pdf not built yet")
    assert PDF.read_bytes()[:5] == b"%PDF-"


def test_pdf_page_count_matches_the_slides_and_no_source_comment_shows():
    fitz = pytest.importorskip("fitz")               # PyMuPDF; not in the venv, so this runs only where it is installed
    if not PDF.exists():
        pytest.skip("talk/talk.pdf not built yet")
    doc = fitz.open(PDF)
    assert doc.page_count == len(_slides())
    text = "".join(p.get_text() for p in doc)
    assert "src:" not in text and "<!--" not in text
