"""Tests for src/season_sim.py (W1-B1, D79 F)."""
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import live_predict as lp
import season_data as sd
import season_sim as ss

LIVE = ROOT / "live"


def league(points=None, reg=None):
    """32 teams: ids 1..32, divisions A M (East) and C P (West) of 8. Team t has points 100 - t (all different) unless given."""
    t = np.arange(32)
    return pd.DataFrame({"team_id": t + 1, "abbrev": [f"T{i:02d}" for i in t], "conference": np.where(t < 16, "E", "W"),
                         "division": np.array(list("AMCP"))[t // 8], "games_played": 80,
                         "points": 100 - t if points is None else points, "reg_wins": 50 - t if reg is None else reg})


def games(pairs):
    return pd.DataFrame({"home_id": [h + 1 for h, a in pairs], "away_id": [a + 1 for h, a in pairs]})


def sim(st, pairs, p, ot, n=2000):
    return ss.simulate(st, games(pairs), np.full(len(pairs), p), ot, n=n).set_index("team")


def test_deterministic_league_hand_worked():
    # No game changes the order, except the worst team (31) beats the best (0) at home with p = 1: team 31 ends on 71, team 0 on 100.
    t = sim(league(), [(31, 0)], 1.0, 0.0, n=200)
    top3 = {0, 1, 2, 8, 9, 10, 16, 17, 18, 24, 25, 26}
    wild = {3, 4, 19, 20}                                   # best two left in each conference
    for i in range(32):
        assert t.loc[f"T{i:02d}", "playoff"] == (1.0 if i in top3 | wild else 0.0), i
    assert t["presidents"].to_dict() == {f"T{i:02d}": float(i == 0) for i in range(32)}
    assert {k for k, v in t["division"].items() if v == 1.0} == {"T00", "T08", "T16", "T24"}
    # Fewest points among the 16 lottery teams: team 30 (70 points); team 31 has 71 after its win. Seed 1 wins the draw 25.5% of the time.
    big = sim(league(), [(31, 0)], 1.0, 0.0, n=20000)
    assert 0.24 < big.loc["T30", "lottery_win_pick1"] < 0.27
    assert big.loc[[f"T{i:02d}" for i in sorted(top3 | wild)], "lottery_win_pick1"].sum() == 0.0   # a playoff team never wins the lottery


def test_counts_hold_for_random_games():
    rng = np.random.default_rng(0)
    pairs = [tuple(rng.choice(32, 2, replace=False)) for _ in range(300)]
    t = ss.simulate(league(), games(pairs), rng.uniform(0.35, 0.65, 300), 0.22, n=3000)
    assert abs(t["playoff"].sum() - 16) < 1e-3 and abs(t["presidents"].sum() - 1) < 1e-3
    assert abs(t["division"].sum() - 4) < 1e-3 and abs(t["lottery_win_pick1"].sum() - 1) < 1e-3
    assert ((t[["playoff", "presidents", "division", "lottery_win_pick1"]] >= 0) & (t[["playoff", "presidents", "division", "lottery_win_pick1"]] <= 1)).all().all()


def test_ties_go_to_regulation_wins_then_to_chance():
    pts = 100 - np.arange(32)
    pts[1] = 100                                             # teams 0 and 1 tied on 100
    reg = 50 - np.arange(32)
    reg[1] = 60                                              # team 1 has more regulation wins
    t = sim(league(pts, reg), [(31, 30)], 1.0, 0.0, n=300)
    assert t.loc["T01", "division"] == 1.0 and t.loc["T01", "presidents"] == 1.0
    reg[1] = reg[0]                                          # now a coin flip
    t = sim(league(pts, reg), [(31, 30)], 1.0, 0.0, n=20000)
    assert 0.47 < t.loc["T00", "division"] < 0.53 and abs(t.loc["T00", "division"] + t.loc["T01", "division"] - 1) < 1e-9


def test_overtime_loser_point_and_overtime_win_is_not_a_regulation_win():
    # A (team 0, home, 100 points, 50 regulation wins) beats B (team 1, 101 points, 60 regulation wins).
    pts, reg = 100 - np.arange(32), 50 - np.arange(32)
    pts[0], pts[1], reg[0], reg[1] = 100, 101, 50, 60
    in_ot = sim(league(pts, reg), [(0, 1)], 1.0, 1.0, n=200)    # A 102, B 102: tie, B has more regulation wins
    assert in_ot.loc["T01", "division"] == 1.0
    in_reg = sim(league(pts, reg), [(0, 1)], 1.0, 0.0, n=200)   # A 102, B 101
    assert in_reg.loc["T00", "division"] == 1.0


def test_pick1_odds_are_the_official_table():
    assert sd.lottery_pick1_odds() == sd.PICK1_ODDS_OFFICIAL and abs(sum(sd.lottery_pick1_odds()) - 100) < 1e-9


def test_same_seed_same_numbers():
    a = sim(league(), [(31, 0), (5, 6)], 0.55, 0.22)
    b = sim(league(), [(31, 0), (5, 6)], 0.55, 0.22)
    pd.testing.assert_frame_equal(a, b)


# ---- real files: tonight's ratings are the nightly predictor's ratings ----
@pytest.fixture(scope="module")
def real():
    hist = pd.read_csv(LIVE / "game_xg.csv", dtype={"game_id": str, "game_date": str})
    model = json.loads((LIVE / "model_2026.json").read_text())
    h = hist[hist["season"] == 2026]
    if h.empty:
        pytest.skip("no 2026 games in live/game_xg.csv yet")
    return hist, model, sorted(set(h["team_id"]))


def test_probabilities_equal_the_nightly_predictor(real):
    hist, model, teams = real
    day = pd.Timestamp(hist[hist["season"] == 2026]["game_date"].max()) + pd.Timedelta(days=1)
    pairs = [(teams[i], teams[i + 1]) for i in range(0, len(teams) - 1, 2)]
    sched = pd.DataFrame({"game_id": [f"2026029{i:03d}" for i in range(len(pairs))], "game_date": day.date().isoformat(),
                          "start_utc": "x", "home_id": [h for h, a in pairs], "away_id": [a for h, a in pairs]})
    nightly = lp.predict_batch(hist, sched, model)
    mine = ss.remaining_probs(hist, sched, model)
    np.testing.assert_allclose(mine, nightly, atol=1e-9)


def test_many_games_of_one_team_do_not_change_its_rating(real):
    hist, model, teams = real
    one = pd.DataFrame({"home_id": [teams[0]], "away_id": [teams[1]]})
    many = pd.DataFrame({"home_id": [teams[0]] * 5 + [teams[2]], "away_id": [teams[1]] * 5 + [teams[0]]})
    assert ss.remaining_probs(hist, many, model)[0] == pytest.approx(ss.remaining_probs(hist, one, model)[0], abs=1e-12)


def test_run_end_to_end_on_a_copy_and_append_only(real, tmp_path):
    hist, model, teams = real
    for f in ("model_2026.json", "game_xg.csv", "season_constants.json"):
        shutil.copy(LIVE / f, tmp_path / f)
    abbr = [f"T{i:02d}" for i in range(32)]
    pairs = [(teams[i], teams[31 - i]) for i in range(16)]
    st = league().assign(team_id=teams, abbrev=abbr, games_played=83)
    rem = pd.DataFrame({"game_id": [f"2026029{i:03d}" for i in range(16)], "game_date": "2026-12-09", "start_utc": "x",
                        "home_id": [h for h, a in pairs], "away_id": [a for h, a in pairs]})
    # 16 games leave every team with exactly one game: 83 + 1 = 84
    t = ss.run(tmp_path, today=pd.Timestamp("2026-12-09").date(), n=1000, standings=st, remaining=rem)
    out = pd.read_csv(tmp_path / "season_sim.csv")
    assert list(out.columns) == ss.COLS and len(out) == 32 and set(out["date"]) == {"2026-12-09"}
    assert abs(out["playoff"].sum() - 16) < 1e-3
    first = (tmp_path / "season_sim.csv").read_text()
    ss.run(tmp_path, today=pd.Timestamp("2026-12-09").date(), n=1000, standings=st, remaining=rem)     # same day again: nothing appended
    assert (tmp_path / "season_sim.csv").read_text() == first
    ss.run(tmp_path, today=pd.Timestamp("2026-12-10").date(), n=1000, standings=st, remaining=rem)     # a new day appends 32 more rows
    again = pd.read_csv(tmp_path / "season_sim.csv")
    assert len(again) == 64 and again.iloc[:32].equals(out)
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(["model_2026.json", "game_xg.csv", "season_constants.json", "season_sim.csv"])


def test_a_standings_and_schedule_mismatch_stops_the_run(real, tmp_path):
    hist, model, teams = real
    for f in ("model_2026.json", "game_xg.csv", "season_constants.json"):
        shutil.copy(LIVE / f, tmp_path / f)
    st = league().assign(team_id=teams, games_played=80)
    rem = pd.DataFrame({"game_id": ["2026029001"], "game_date": "2026-12-09", "start_utc": "x", "home_id": [teams[0]], "away_id": [teams[1]]})
    with pytest.raises(AssertionError, match="disagree"):
        ss.run(tmp_path, today=pd.Timestamp("2026-12-09").date(), n=100, standings=st, remaining=rem)
    assert not (tmp_path / "season_sim.csv").exists()


def test_the_simulator_reads_no_prediction_result_or_market_file():
    import ast
    tree = ast.parse((ROOT / "src" / "season_sim.py").read_text())
    tree.body = tree.body[1:]                                # drop the module docstring (it says what the file does not read)
    code = ast.unparse(tree).lower()
    for word in ("predictions.csv", "results.csv", "market", "shadow"):
        assert word not in code, word
