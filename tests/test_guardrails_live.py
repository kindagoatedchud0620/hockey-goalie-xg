"""V5 guardrails for the live pipeline (D58, D62). Append-only, made before start, no data tracked, no odds."""
import re
import subprocess
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
PRED = ROOT / "live" / "predictions.csv"
BANNED = ("odds", "moneyline", "sportsbook")


def _git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def test_predictions_are_append_only_against_last_commit():
    # Rows already committed must be an exact prefix of the current file.
    if not PRED.exists():
        pytest.skip("live/predictions.csv not there yet")
    try:
        old = _git("show", "HEAD:live/predictions.csv")
    except subprocess.CalledProcessError:
        pytest.skip("live/predictions.csv not in the last commit yet")
    assert PRED.read_text().startswith(old), "live/predictions.csv changed a committed row"


def test_every_prediction_made_before_its_start():
    if not PRED.exists():
        pytest.skip("live/predictions.csv not there yet")
    df = pd.read_csv(PRED)
    made = pd.to_datetime(df["made_at_utc"], utc=True)
    start = pd.to_datetime(df["start_utc"], utc=True)
    late = df.loc[made >= start, "game_id"].tolist()
    assert not late, f"predictions made at or after start: {late[:5]}"


def test_nothing_under_data_is_tracked():
    assert _git("ls-files", "data").strip() == "", "files under data/ are tracked in git"


def test_no_odds_in_live_code_or_csv_headers():
    # Quoted strings in live code hold paths, columns and URLs. Headers are the CSV first lines.
    for src in sorted((ROOT / "src").glob("live_*.py")):
        text = src.read_text()
        for q in re.findall(r"""["'][^"'\n]*["']""", text):
            low = q.lower()
            assert not any(b in low for b in BANNED), f"{src.name} mentions a banned word: {q}"
            assert not re.search(r"""^["'](line|line_\w*)["']$""", q), f"{src.name} has a line column: {q}"
            assert not re.search(r"https?://\S*(odds|moneyline|sportsbook)", low), f"{src.name} has a banned URL"
    for csv in sorted((ROOT / "live").glob("*.csv")):
        header = csv.read_text().splitlines()[0].lower().split(",")
        for col in header:
            col = col.strip()
            assert not any(b in col for b in BANNED), f"{csv.name} header has {col}"
            assert col != "line" and not col.startswith("line_"), f"{csv.name} header has {col}"


# ---- V6-A4: market guardrails (D68, D69, D70) ----
MARKET = ROOT / "live" / "market.csv"
MARKET_HEADER = ["game_id", "snapshot_utc", "start_utc", "minutes_before_start", "home_nv_prob",
                 "n_books", "home_med_price", "away_med_price", "kind"]
MODEL_FILES = ["src/live_predict.py", "src/live_update.py", "src/live_shot_model.py"]


def test_market_csv_has_exactly_the_right_columns():
    if not MARKET.exists():
        pytest.skip("live/market.csv not there yet")
    header = MARKET.read_text().splitlines()[0].split(",")
    assert header == MARKET_HEADER, f"unexpected market.csv header: {header}"
    assert not any(w in c for c in header for w in ("book", "bookmaker")), "per-book column in market.csv"


def test_market_csv_append_only_against_last_commit():
    if not MARKET.exists():
        pytest.skip("live/market.csv not there yet")
    try:
        old = _git("show", "HEAD:live/market.csv")
    except subprocess.CalledProcessError:
        pytest.skip("live/market.csv not in the last commit yet")
    assert MARKET.read_text().startswith(old), "live/market.csv changed a committed row"


def test_no_raw_odds_tracked():
    assert _git("ls-files", "odds_raw").strip() == "", "raw odds files are tracked in git"


def test_model_code_never_touches_odds():
    for path in MODEL_FILES:
        text = (ROOT / path).read_text().lower()
        for word in ("market", "odds", "moneyline", "sportsbook"):
            assert word not in text, f"{path} mentions '{word}'"


def test_odds_step_cannot_block_nightly():
    # Text check (no YAML library in the venv): the odds step must carry continue-on-error: true.
    text = (ROOT / ".github" / "workflows" / "nightly.yml").read_text()
    steps = re.split(r"\n\s*- name:", text)
    odds = [s for s in steps if "market_fetch.py" in s]
    assert odds, "nightly.yml has no odds step"
    assert all("continue-on-error: true" in s for s in odds), "odds step can block nightly"
