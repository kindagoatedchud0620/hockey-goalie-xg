"""Hard-rule guardrails (CLAUDE.md). Uses only code constants and the fake fixture, never real data."""
import sys
from pathlib import Path
sys.path.insert(0, "src"); sys.path.insert(0, str(Path(__file__).parent / "fixtures"))
import pytest
import features, split
from fake_shots import make_fake_shots


def test_goalie_id_not_a_feature():
    assert "goalie_id" not in features.FEATURES
    assert "goalie_id" in features.FORBIDDEN


def test_no_id_columns_in_feature_matrix():
    X = features.make_X(make_fake_shots(200), onehot=True)
    assert not any("id" in c.split("_") for c in X.columns)


def test_no_outcome_or_post_shot_columns_in_features():
    for bad in ("is_goal", "goals", "shot_id"):
        assert bad not in features.FEATURES


def test_no_moneypuck_columns_in_features():
    assert not any("xg" in f.lower() or "moneypuck" in f.lower() for f in features.FEATURES)


def test_held_out_season_is_2025():
    assert split.HELD_OUT == 2025


def test_held_out_never_in_validation_slices():
    for name in ("train", "calib", "test"):
        assert split.HELD_OUT not in split.VALIDATION[name]


def test_no_season_in_both_train_and_test():
    for recipe in (split.VALIDATION, split.FINAL):
        assert not set(recipe["train"]) & set(recipe["test"])
        assert not set(recipe["train"]) & set(recipe["calib"])
        assert not set(recipe["calib"]) & set(recipe["test"])


def test_splits_run_forward_in_time():
    for recipe in (split.VALIDATION, split.FINAL):
        assert max(recipe["train"]) < min(recipe["calib"]) < min(recipe["test"])


SHOOTER_SKILL_FILES = ["src/shooter_skill.py", "src/try_shooter_skill.py"]


def test_shooter_skill_code_never_loads_2025():
    # Read the source text. Fails if a file is missing, so the check cannot pass silently.
    for path in SHOOTER_SKILL_FILES:
        full = Path(__file__).resolve().parent.parent / path
        assert full.exists(), f"{path} missing (V2-B1 not landed yet)"
        text = full.read_text()
        assert "load_FINAL_TEST_ONLY" not in text, f"{path} calls load_FINAL_TEST_ONLY"


def test_shooter_skill_not_in_mvp_features():
    assert "shooter_skill" not in features.FEATURES


MONEYPUCK_FILES = ["src/download_moneypuck.py", "src/moneypuck_match.py", "src/compare_moneypuck.py",
                   "src/moneypuck_goalies.py"]
BANNED_MONEYPUCK_NAMES = ("moneypuck", "xgoal", "p_moneypuck")


def test_no_moneypuck_feature_names():
    for f in features.FEATURES:
        assert not any(bad in f.lower() for bad in BANNED_MONEYPUCK_NAMES), f"feature {f} looks like MoneyPuck"


def test_moneypuck_code_never_loads_2025():
    # Read source text. A missing file is skipped (per Manager), with a message.
    for path in MONEYPUCK_FILES:
        full = Path(__file__).resolve().parent.parent / path
        if not full.exists():
            pytest.skip(f"{path} not there yet")
        text = full.read_text()
        assert "load_FINAL_TEST_ONLY" not in text, f"{path} calls load_FINAL_TEST_ONLY"
        assert "2025" not in text, f"{path} contains the text 2025"


TEAM_SPLIT = Path(__file__).resolve().parent.parent / "data" / "processed" / "team_split.parquet"


def test_team_split_pieces_add_up_on_real_output():
    # Real output (not fake data). Skips with a message if the file is not there yet.
    if not TEAM_SPLIT.exists():
        pytest.skip("data/processed/team_split.parquet not there yet")
    import pandas as pd
    df = pd.read_parquet(TEAM_SPLIT)
    for season, g in df.groupby("season"):
        n_bar = g["N"].mean()          # D43: mean shots over teams in the season
        g_bar = g["GA"].sum() / g["N"].sum()  # D43: league goals / league shots
        expected = g["GA"] - n_bar * g_bar
        total_pieces = g["volume"] + g["quality"] + g["goalie"]
        gap = (total_pieces - expected).abs().max()
        assert gap < 1e-6, f"season {season}: pieces differ from GA - Nbar*gbar by {gap}"


def test_team_split_has_32_teams_per_season():
    if not TEAM_SPLIT.exists():
        pytest.skip("data/processed/team_split.parquet not there yet")
    import pandas as pd
    df = pd.read_parquet(TEAM_SPLIT)
    counts = df.groupby("season")["team_id"].nunique()
    assert (counts == 32).all(), f"teams per season: {counts.to_dict()}"


# ---- V4 guardrails (D49-D52) ----
import ast, re

ROOT = Path(__file__).resolve().parent.parent
V4_SOURCES = ["src/build_games.py", "src/game_elo.py", "src/game_xg_logit.py",
              "src/game_poisson.py", "src/run_games.py", "src/game_eval.py"]


def test_v4_source_has_no_odds_in_paths_or_columns():
    # Betting odds are never read in V4. Quoted strings are where paths and column names live.
    for path in V4_SOURCES:
        full = ROOT / path
        if not full.exists():
            continue
        quoted = re.findall(r"""["'][^"'\n]*["']""", full.read_text())
        bad = [q for q in quoted if "odds" in q.lower()]
        assert not bad, f"{path} mentions odds in a string: {bad}"


def test_v4_predictions_have_no_2025_games_before_final_test():
    # Reads only game_id and season columns, never results.
    import pyarrow.parquet as pq
    games = ROOT / "data" / "processed" / "games.parquet"
    preds = [ROOT / "data" / "processed" / f for f in
             ("pred_elo.parquet", "pred_xg_logit.parquet", "pred_poisson.parquet")]
    existing = [p for p in preds if p.exists()]
    if not existing:
        pytest.skip("no V4 prediction files yet")
    if not games.exists():
        pytest.skip("games.parquet not there yet")
    season = dict(zip(*[pq.read_table(games, columns=["game_id", "season"]).column(c).to_pylist()
                        for c in ("game_id", "season")]))
    for p in existing:
        ids = pq.read_table(p, columns=["game_id"]).column("game_id").to_pylist()
        seasons = {season.get(i) for i in ids}
        assert 2025 not in seasons, f"{p.name} holds 2025 games before the final test"


def test_game_eval_has_no_file_reads():
    # game_eval is functions only. Any call that opens or reads a file fails.
    tree = ast.parse((ROOT / "src" / "game_eval.py").read_text())
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            f = node.func
            name = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""
            names.add(name)
    banned = {n for n in names if n == "open" or n.startswith("read") or n.startswith("load")}
    assert not banned, f"game_eval reads files via: {banned}"
