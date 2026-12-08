import sys
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
sys.path.insert(0, "src")
import final_test_games as f

SETTINGS = dict(K=8, HOME=30, REVERT=0.3)


def fake(tmp_path, seed=0):
    """Fake games for 2021..2025 (8 teams, 40 days a season) and a matching fake xG file. Returns paths."""
    rng = np.random.default_rng(seed)
    leak = rng.normal(0, 0.7, 8)  # each fake team leaks a different amount: real signal for the ratings
    rows = []
    for season in range(2021, 2026):
        for d in range(40):
            date = (pd.Timestamp(f"{season}-10-05") + pd.Timedelta(days=d)).strftime("%Y-%m-%d")
            t = rng.permutation(8)
            for i in range(0, 8, 2):
                h, a = int(rng.poisson(max(0.3, 2.9 + leak[t[i + 1]]))), int(rng.poisson(max(0.3, 2.7 + leak[t[i]])))
                if h == a:
                    h += 1
                rows.append(dict(game_id=f"{season}{d:03d}{i}", season=season, game_date=date, home_id=int(t[i]), away_id=int(t[i + 1]),
                                 home_goals=h, away_goals=a, end_type="REG", home_win=h > a))
    games = pd.DataFrame(rows)
    games.to_parquet(tmp_path / "games.parquet")
    xg = pd.DataFrame([dict(game_id=r.game_id, season=r.season, defending_team_id=t, p_boost_cal=float(max(0.3, 2.8 + leak[t] + rng.normal(0, 0.3))))
                       for r in games.itertuples() for t in (r.home_id, r.away_id)])
    xg.to_parquet(tmp_path / "oos.parquet")
    dec = tmp_path / "DECISIONS.md"
    dec.write_text("**D55 — ...** Only after that: writes \"D55 condition met\" here.\n")
    (tmp_path / "reports").mkdir()
    return dict(report_dir=str(tmp_path / "reports"), games_path=tmp_path / "games.parquet", oos_path=tmp_path / "oos.parquet",
                decisions=dec, pred_out=tmp_path / "pred.parquet", with_poisson=False, elo_settings=SETTINGS)


def test_condition_line_detection():
    quoted = 'writes "D55 condition met" here.'
    assert not f.d55_condition_met(quoted)
    assert f.d55_condition_met("**D56 — D55 condition met.** The rehearsal matches.")
    assert f.d55_condition_met(quoted + "\nD55 condition met.\n")
    assert not f.d55_condition_met("")


def test_real_run_refused_without_condition_and_guard_not_created(tmp_path):
    k = fake(tmp_path)
    with pytest.raises(SystemExit):
        f.real_run(**k)
    assert not (tmp_path / "reports" / f.GUARD_FILE).exists()


def test_real_run_works_once_then_guard_blocks(tmp_path):
    k = fake(tmp_path)
    Path(k["decisions"]).write_text("D55 condition met.\n")
    f.real_run(**k)
    txt = (tmp_path / "reports" / f.GUARD_FILE).read_text()
    assert "D51 PASS LINE" in txt and "baseline" in txt
    out = pd.read_parquet(k["pred_out"])
    games = pd.read_parquet(k["games_path"])
    assert set(out["game_id"]) == set(games[games.season == 2025]["game_id"]) and out["game_id"].is_unique  # every game once
    with pytest.raises(SystemExit):
        f.real_run(**k)
    assert (tmp_path / "reports" / f.GUARD_FILE).read_text() == txt  # second run changed nothing


def test_guard_blocks_before_held_out_data_is_loaded(tmp_path, monkeypatch):
    k = fake(tmp_path)
    Path(k["decisions"]).write_text("D55 condition met.\n")
    (tmp_path / "reports" / f.GUARD_FILE).write_text("done")
    monkeypatch.setattr(f, "load_final_games", lambda *a, **b: (_ for _ in ()).throw(AssertionError("loaded 2025")))
    with pytest.raises(SystemExit):
        f.real_run(**k)


def test_rehearsal_never_loads_held_out_games_or_xg(tmp_path, monkeypatch):
    k = fake(tmp_path)
    monkeypatch.setattr(f, "load_final_games", lambda *a, **b: (_ for _ in ()).throw(AssertionError("loaded 2025")))
    seen = {}
    real_dev, real_xg = f.load_games_dev, f.gx.load_xg
    monkeypatch.setattr(f, "load_games_dev", lambda p: seen.setdefault("games", real_dev(p)))
    monkeypatch.setattr(f.gx, "load_xg", lambda p, **kw: seen.setdefault("xg", real_xg(p, **kw)))
    monkeypatch.setattr(f.game_elo, "fit_settings", lambda g: (SETTINGS, None))
    f.rehearsal(k["games_path"], k["oos_path"], with_poisson=False, expected={})
    assert 2025 not in set(seen["games"]["season"])
    assert 2025 not in set(seen["xg"].index.get_level_values(0).str[:4].astype(int))
    assert not (tmp_path / "reports" / f.GUARD_FILE).exists()


def test_rehearsal_stops_on_a_mismatch(tmp_path, monkeypatch):
    k = fake(tmp_path)
    monkeypatch.setattr(f.game_elo, "fit_settings", lambda g: (SETTINGS, None))
    wrong = {"Elo (rung 1)": dict(log_loss=0.5, brier=0.2, slope=1.0)}
    with pytest.raises(SystemExit) as e:
        f.rehearsal(k["games_path"], k["oos_path"], with_poisson=False, expected=wrong)
    assert "MISMATCH" in str(e.value)


def test_pass_line_logic():
    base = dict(model="baseline", log_loss=0.69, brier=0.25, slope=np.nan, gap=0.0, gap_low=np.nan, gap_high=np.nan)
    good = dict(model=f.CHOSEN, log_loss=0.67, brier=0.24, slope=0.9, gap=0.02, gap_low=0.005, gap_high=0.03)
    t = lambda **kw: pd.DataFrame([base, {**good, **kw}])
    assert f.pass_line(t())[1] is True
    assert f.pass_line(t(gap_low=-0.001))[1] is False       # range reaches below zero
    assert f.pass_line(t(slope=0.79))[1] is False and f.pass_line(t(slope=1.21))[1] is False
    assert f.pass_line(t(slope=0.8))[1] is True and f.pass_line(t(slope=1.2))[1] is True  # inclusive
    assert f.pass_line(t(log_loss=0.70))[1] is False
