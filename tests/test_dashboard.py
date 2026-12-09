"""D-I1: the live page builds from an empty live/, a one-day live/ and a fake 200-game live/ (D75).
Uses temporary folders only. The real live/ is only copied, never written."""
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import dashboard  # noqa: E402

REAL_LIVE = Path(__file__).resolve().parent.parent / "live"


def _check_page(out_dir):
    page = Path(out_dir) / "index.html"
    assert page.exists(), "index.html was not written"
    text = page.read_text()
    assert "PROGRESS ONLY" in text, "PROGRESS ONLY header missing"
    # build() turns a failing section into this message instead of crashing, so check it here.
    assert "could not be built" not in text, "a page section failed to build"
    return text


def test_page_builds_from_empty_live(tmp_path):
    live = tmp_path / "live"
    live.mkdir()
    out = tmp_path / "site"
    dashboard.build(live=live, out=out)
    _check_page(out)


def test_page_builds_from_one_day_of_live(tmp_path):
    # Copy the real folder, keep only the first game day in the prediction and result files.
    live = tmp_path / "live"
    shutil.copytree(REAL_LIVE, live)
    pred = pd.read_csv(live / "predictions.csv")
    day = pred["game_date"].min()
    pred = pred[pred["game_date"] == day]
    pred.to_csv(live / "predictions.csv", index=False)
    res = pd.read_csv(live / "results.csv")
    res[res["game_id"].isin(pred["game_id"])].to_csv(live / "results.csv", index=False)
    if (live / "market.csv").exists():
        mk = pd.read_csv(live / "market.csv")
        mk[mk["game_id"].isin(pred["game_id"])].to_csv(live / "market.csv", index=False)
    out = tmp_path / "site"
    dashboard.build(live=live, out=out)
    _check_page(out)


def _fake_200(live: Path, seed=42):
    """Replace the four row files with 200 synthetic games (20 days of 10). Structure matches the real files."""
    rng = np.random.default_rng(seed)
    n = 200
    days = pd.Timestamp("2027-01-01") + pd.to_timedelta(np.arange(n) // 10, unit="D")
    gid = np.arange(9_000_000_001, 9_000_000_001 + n)
    home = rng.integers(1, 31, n)
    away = (home + rng.integers(1, 30, n) - 1) % 30 + 1
    p = rng.uniform(0.35, 0.65, n)
    game_date = days.strftime("%Y-%m-%d")
    start = pd.to_datetime(game_date) + pd.Timedelta(hours=23)
    start_s = start.strftime("%Y-%m-%dT%H:%M:%SZ")
    made = (pd.to_datetime(game_date) + pd.Timedelta(hours=10)).strftime("%Y-%m-%dT%H:%M:%SZ")
    pd.DataFrame({"game_id": gid, "game_date": game_date, "start_utc": start_s, "home_id": home, "away_id": away,
                  "p_home": p.round(6), "made_at_utc": made, "model_version": "v5-2026"}
                 ).to_csv(live / "predictions.csv", index=False)
    win = rng.uniform(size=n) < p
    pd.DataFrame({"game_id": gid, "game_date": game_date, "season": 2027, "home_id": home, "away_id": away,
                  "home_win": win, "end_type": "REG"}).to_csv(live / "results.csv", index=False)
    rows = []
    for snap, mins, kind in (("14:00:00", 540, "morning"), ("22:50:00", 10, "pre")):
        snap_s = [f"{d}T{snap}Z" for d in game_date]
        nv = np.clip(p + rng.normal(0, 0.01, n), 0.05, 0.95).round(5)
        rows.append(pd.DataFrame({"game_id": gid, "snapshot_utc": snap_s, "start_utc": start_s,
                                  "minutes_before_start": mins, "home_nv_prob": nv, "n_books": 5,
                                  "home_med_price": 1.9, "away_med_price": 2.0, "kind": kind}))
    pd.concat(rows).to_csv(live / "market.csv", index=False)
    sh = []
    for model in ("recal", "more", "elo"):
        sh.append(pd.DataFrame({"game_id": gid, "model": model,
                                "p_home": np.clip(p + rng.normal(0, 0.02, n), 0.05, 0.95).round(6),
                                "made_at_utc": made}))
    pd.concat(sh).to_csv(live / "shadow_predictions.csv", index=False)


def test_page_builds_from_fake_200_games(tmp_path):
    live = tmp_path / "live"
    shutil.copytree(REAL_LIVE, live)
    _fake_200(live)
    out = tmp_path / "site"
    dashboard.build(live=live, out=out)
    text = _check_page(out)
    assert "200 graded games" in text, "fake 200-game page does not show 200 graded games"


def test_new_sections_present_and_season_shows_latest_day(tmp_path):
    live = tmp_path / "live"
    shutil.copytree(REAL_LIVE, live)
    # Two days of simulated seasons: the page must show the latest day only.
    rows = []
    for day, chance in (("2026-12-07", 0.10), ("2026-12-08", 0.90)):
        for team in ("CAR", "TOR"):
            rows.append({"date": day, "team": team, "playoff": chance, "presidents": 0.1, "division": 0.25, "lottery_win_pick1": 0.03})
    pd.DataFrame(rows).to_csv(live / "season_sim.csv", index=False)
    out = tmp_path / "site"
    dashboard.build(live=live, out=out)
    text = _check_page(out)
    for heading in ("Season simulator", "Market study", "Risk lab", "Rules"):
        assert heading in text, f"section missing: {heading}"
    assert "2026-12-08" in text and "2026-12-07" not in text.split("Season simulator")[1].split("Market study")[0]


def test_season_section_empty_state_is_plain(tmp_path):
    live = tmp_path / "live"
    shutil.copytree(REAL_LIVE, live)
    (live / "season_sim.csv").unlink(missing_ok=True)
    out = tmp_path / "site"
    dashboard.build(live=live, out=out)
    text = _check_page(out)
    assert "has not written any rows yet" in text
