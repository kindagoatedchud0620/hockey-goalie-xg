"""W2-I4 (D84): the live Toronto goalie form. Made-up goalie rows in a temporary folder; no network (names are stubbed)."""
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import goalie_eval as ge  # noqa: E402
import goalie_live as gl  # noqa: E402
import site_pages as sp  # noqa: E402

REAL_LIVE = ROOT / "live"


def _rows(extra_toronto=None):
    # two Toronto goalies and one league goalie, all in season 2026. Toronto (10) is the defending team.
    rows = [
        dict(game_id="g1", game_date="2026-12-01", season=2026, team_id=10, goalie_id=101, shots_against=600, goals_against=60, xg_against=66.0),
        dict(game_id="g2", game_date="2026-12-02", season=2026, team_id=10, goalie_id=102, shots_against=120, goals_against=15, xg_against=12.0),
        dict(game_id="g3", game_date="2026-12-02", season=2026, team_id=22, goalie_id=201, shots_against=700, goals_against=70, xg_against=72.0),
    ]
    if extra_toronto:
        rows += extra_toronto
    return pd.DataFrame(rows)


def test_raw_value_is_xg_minus_goals_by_hand():
    t = gl.goalie_table(_rows())
    g101 = t[t["goalie_id"] == 101].iloc[0]
    assert g101["gsax_raw"] == pytest.approx(6.0)          # 66 expected, 60 allowed: six saved above expected
    assert set(t["goalie_id"]) == {101, 102}               # only Toronto's goalies are on the page


def test_shrunk_value_uses_the_goalie_evaluator_method_and_sits_inside_its_range():
    rows = _rows()
    t = gl.goalie_table(rows).set_index("goalie_id")
    s = rows[rows["season"] == 2026].groupby("goalie_id").agg(n=("shots_against", "sum"), g=("goals_against", "sum"), x=("xg_against", "sum"))
    n, d = s["n"].to_numpy(float), (s["x"] - s["g"]).to_numpy(float) / s["n"].to_numpy(float)
    pbar = s["x"].to_numpy(float) / n
    mu, _, theta, post = ge.shrink(d, n * pbar * (1 - pbar) / n ** 2)
    i = list(s.index).index(101)
    assert t.loc[101, "gsax_shrunk"] == pytest.approx(theta[i] * n[i])
    assert t.loc[101, "league_mean_gsax"] == pytest.approx(mu * n[i])
    assert t.loc[101, "interval_low"] <= t.loc[101, "gsax_shrunk"] <= t.loc[101, "interval_high"]


def test_small_sample_is_shown_but_not_ranked():
    t = gl.goalie_table(_rows()).set_index("goalie_id")
    assert bool(t.loc[101, "ranked"]) is True       # 600 shots
    assert bool(t.loc[102, "ranked"]) is False      # 120 shots, under the 500-shot cutoff (D26)


def test_no_file_and_no_toronto_rows_give_empty_states(tmp_path):
    assert gl.load(tmp_path) is None
    assert gl.goalie_table(None).empty
    other = _rows().query("team_id != 10")
    assert gl.goalie_table(other).empty


def test_name_falls_back_to_the_id_when_the_api_fails(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("no network")
    monkeypatch.setattr(gl.nhl_api, "get_json", boom)
    gl._names.clear()
    assert gl.goalie_name(8475683) == "goalie 8475683"


def test_name_comes_from_the_landing_page_when_it_works(monkeypatch):
    monkeypatch.setattr(gl.nhl_api, "get_json", lambda url, **k: {"firstName": {"default": "Sergei"}, "lastName": {"default": "Bobrovsky"}})
    gl._names.clear()
    assert gl.goalie_name(8475683) == "Sergei Bobrovsky"


def test_leafs_page_shows_the_goalies_and_the_empty_state(tmp_path, monkeypatch):
    monkeypatch.setattr(gl, "goalie_name", lambda gid: f"Goalie {gid}")
    live = tmp_path / "live"
    live.mkdir()
    assert "No goalie file yet" in sp.goalie_block(live)
    _rows().to_csv(live / "goalie_games.csv", index=False)
    block = sp.goalie_block(live)
    assert "Goalie 101" in block and "Goalie 102" in block and "not ranked yet" in block
    assert "plotly-graph-div" in block


def test_site_code_never_writes_the_goalie_file():
    # Read-only: no line that names the goalie file may also contain a write call.
    for name in ("goalie_live.py", "site_pages.py"):
        for line in (ROOT / "src" / name).read_text().splitlines():
            if "goalie_games" in line:
                bad = [w for w in ("to_csv(", "write_text(", "open(", "unlink(", "mode=") if w in line]
                assert not bad, f"{name} writes the goalie file: {line.strip()}"


def test_real_folder_builds_without_a_goalie_file_yet(tmp_path):
    if (REAL_LIVE / "goalie_games.csv").exists():
        pytest.skip("the real goalie file exists; the empty-state check is for before the first nightly")
    live = tmp_path / "live"
    shutil.copytree(REAL_LIVE, live)
    assert "No goalie file yet" in sp.goalie_block(live)
