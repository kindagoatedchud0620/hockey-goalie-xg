"""W4-I1 (D97): the case study page. Built from docs/case_study.md; no price, no odds, no betting advice."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import case_page as cp  # noqa: E402


def test_page_has_the_five_parts_and_the_real_numbers(tmp_path):
    path = cp.write(tmp_path, css="", footer="")
    html = path.read_text()
    for part in ("Problem.", "Approach.", "What makes it honest.", "Results so far.", "Limits.", "Skills shown."):
        assert part in html, part
    assert "389,191" in html and "0.0059" in html and "2,638" in html


def test_page_names_no_price_odds_or_betting_advice(tmp_path):
    body = cp.write(tmp_path, css="", footer="").read_text().lower()
    for word in ("odds", "price", "moneyline", "bet ", "bets", "should bet", "wager"):
        assert word not in body, word


def test_the_title_is_written_once_and_the_nav_links_to_it(tmp_path):
    html = cp.write(tmp_path, css="", footer="").read_text()
    assert html.count("<h1>") == 1
    assert "Case study" in html and "case_study.html" in html   # nav link from the shared shell


def test_no_file_no_page(tmp_path):
    assert cp.write(tmp_path, src=tmp_path / "missing.md") is None


def test_case_study_is_a_short_one_page_read():
    words = len(re.findall(r"\w+", (ROOT / "docs" / "case_study.md").read_text()))
    assert words <= 600, words
