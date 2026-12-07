import sys
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
sys.path.insert(0, "src"); sys.path.insert(0, str(Path(__file__).parent / "fixtures"))
from fake_shots import make_fake_shots
import evaluate, features, split, train_models
from calibrate import apply_isotonic, fit_isotonic

CONTRACT_2 = ["shot_id", "game_id", "season", "goalie_id", "defending_team_id", "is_goal",
              "p_logreg", "p_boost", "p_boost_cal"]


def fake_perfect(n=100_000, seed=1):
    rng = np.random.default_rng(seed)
    p = rng.beta(1, 9, n)
    return (rng.random(n) < p).astype(int), p


def test_ece_near_zero_on_perfect_data():
    y, p = fake_perfect()
    assert evaluate.ece(y, p) < 0.005
    t = evaluate.reliability_table(y, p)
    assert (t.obs - t.pred).abs().max() < 0.02  # dots hug the diagonal


def test_ece_catches_overconfident_model():
    y, p = fake_perfect()
    assert evaluate.ece(y, np.clip(p * 2, 0, 1)) > 0.05


def test_isotonic_fixes_a_biased_model():
    y, p = fake_perfect()
    biased = np.clip(p * 1.8, 0, 1)
    iso = fit_isotonic(biased[:50_000], y[:50_000])
    fixed = apply_isotonic(iso, biased[50_000:])
    assert evaluate.ece(y[50_000:], fixed) < evaluate.ece(y[50_000:], biased[50_000:]) / 3
    assert fixed.min() >= 0 and fixed.max() <= 1


def test_strength_labels():
    df = pd.DataFrame({"shooter_skaters": [5, 5, 4, 6], "defender_skaters": [5, 4, 5, 5]})
    assert list(evaluate.strength_state(df)) == ["even", "power play", "short handed", "extra attacker"]


def test_features_exclude_goalie_id():
    assert "goalie_id" not in features.FEATURES
    assert "goalie_id" not in features.make_X(make_fake_shots(50), onehot=True).columns


def test_recipe_on_fake_data_matches_contract(tmp_path):
    p = tmp_path / "s.parquet"; make_fake_shots(1500).to_parquet(p)
    train, calib, valid = split.validation_split(split.load_dev(str(p)))
    pred = train_models.run_recipe(train, calib)(valid)
    out = train_models.predictions_frame(valid, pred, "valid")
    assert list(out.columns)[:9] == CONTRACT_2
    assert out[["p_logreg", "p_boost", "p_boost_cal"]].apply(lambda c: c.between(0, 1).all()).all()


@pytest.mark.skipif(not Path("data/processed/predictions.parquet").exists(), reason="no predictions yet")
def test_real_predictions_exclude_heldout():
    d = pd.read_parquet("data/processed/predictions.parquet")
    assert d.season.max() < split.HELD_OUT
    assert list(d.columns)[:9] == CONTRACT_2


def test_grouped_isotonic_fixes_each_group_separately():
    from calibrate import apply_isotonic_by_group, fit_isotonic_by_group
    rng = np.random.default_rng(3)
    n = 60_000
    g = pd.Series(rng.random(n) < 0.1)
    p = pd.Series(rng.beta(1, 9, n))
    true = np.where(g, p * 0.6, p * 1.1)  # rebound group drifted down, others up
    y = pd.Series((rng.random(n) < true).astype(int))
    h = n // 2
    isos = fit_isotonic_by_group(p[:h], y[:h], g[:h])
    out = apply_isotonic_by_group(isos, p[h:], g[h:])
    for grp in (True, False):
        m = (g[h:] == grp).values
        assert abs(out[m].mean() - y[h:][m].mean()) < 0.01


def test_default_recipe_uses_grouped_calibration():
    assert train_models.GROUPED_CAL is True


def test_oos_recipes_only_use_earlier_seasons():
    import write_oos
    for tr, ca, te in write_oos.RECIPES.values():
        assert max(tr) < min(ca) and max(ca) < min(te) and split.HELD_OUT not in tr + ca + te


@pytest.mark.skipif(not Path("data/processed/predictions_oos.parquet").exists(), reason="not written yet")
def test_real_oos_file():
    d = pd.read_parquet("data/processed/predictions_oos.parquet")
    assert set(d.season) <= {2023, 2024, 2025} and {2023, 2024} <= set(d.season)  # 2025 added by B10
    assert list(d.columns) == CONTRACT_2 + ["recipe"]
    assert d.shot_id.is_unique
