"""W4-B1: posts 2 to 4 and the paper: length, placeholder, every figure exists, no raw odds or betting advice words."""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
POSTS = ["posts/02-honest-xg.md", "posts/03-preregistration.md", "posts/04-eight-features-zero-winners.md"]


@pytest.mark.parametrize("p", POSTS)
def test_post_length_placeholder_and_figure(p):
    t = (ROOT / p).read_text()
    assert 800 <= len(t.split()) <= 1200
    assert "{{AUTHOR}}" in t
    figs = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", t)
    assert len(figs) == 1 and (ROOT / "posts" / figs[0]).resolve().exists()


@pytest.mark.parametrize("p", POSTS + ["paper/paper.md"])
def test_no_betting_advice_or_prices(p):
    t = (ROOT / p).read_text().lower()
    for w in ("you should bet", "place a bet", "sportsbook", "american odds", "bankroll"):
        assert w not in t


def test_paper_sections_and_figures():
    t = (ROOT / "paper/paper.md").read_text()
    for h in ("Abstract", "Data", "The shot model", "The goalie evaluator", "game-level model", "live forward test", "feature test", "Limits"):
        assert h.lower() in t.lower()
    assert "{{AUTHOR}}" in t
    for f in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", t):
        assert (ROOT / "paper" / f).resolve().exists(), f
    assert (ROOT / "paper/paper.pdf").exists()


def test_paper_numbers_match_the_feature_table():
    import pandas as pd
    t = (ROOT / "paper/paper.md").read_text()
    for _, r in pd.read_csv(ROOT / "reports/feature_test_table.csv").iterrows():
        assert f"{r['gain']:+.5f}" in t and f"{r['slope']:.3f}" in t
