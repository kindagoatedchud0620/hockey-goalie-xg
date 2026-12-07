"""Hard-rule guardrails (CLAUDE.md). Uses only code constants and the fake fixture, never real data."""
import sys
from pathlib import Path
sys.path.insert(0, "src"); sys.path.insert(0, str(Path(__file__).parent / "fixtures"))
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
