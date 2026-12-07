import sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, "src"); sys.path.insert(0, str(Path(__file__).parent / "fixtures"))
from fake_shots import make_fake_shots
import features, try_shooter_skill as t


def sl(rows):
    return pd.DataFrame(rows, columns=["slice", "value", "gap"])


def res(e, ll, rows):
    return dict(ece=e, log_loss=ll, slices=sl(rows))


def test_verdict_helps_only_if_all_three_hold():
    ok = [("a", "x", 0.01)]
    assert t.verdict(res(.005, .2900, ok), res(.004, .2890, ok))[1] is True
    assert t.verdict(res(.005, .2900, ok), res(.006, .2890, ok))[1] is False      # ECE up
    assert t.verdict(res(.005, .2900, ok), res(.004, .2897, ok))[1] is False      # gain < 0.0005
    assert t.verdict(res(.005, .2900, ok), res(.004, .2890, [("a", "x", 0.03)]))[1] is False  # newly fails
    # a slice that already failed before is NOT a new failure
    assert t.verdict(res(.005, .29, [("a", "x", 0.03)]), res(.004, .2890, [("a", "x", 0.04)]))[1] is True


def test_feature_added_only_inside_experiment(tmp_path):
    assert "shooter_skill" not in features.FEATURES
    df = make_fake_shots(100); df["shooter_skill"] = 0.1
    assert "shooter_skill" in t.make_X_skill(df).columns
    assert "shooter_skill" not in features.make_X(df).columns
    assert "shooter_id" not in t.make_X_skill(df).columns


def test_experiment_runs_on_fake_data_and_never_loads_2025(tmp_path, monkeypatch):
    import split
    p = tmp_path / "s.parquet"; make_fake_shots(1500).to_parquet(p)
    monkeypatch.setattr(split, "load_FINAL_TEST_ONLY", lambda *a, **k: (_ for _ in ()).throw(AssertionError("2025!")))
    t.main(str(p), str(tmp_path / "plot.png"), expect_base_ece=None)
    assert (tmp_path / "plot.png").exists()
    import train_models
    assert train_models.make_X is features.make_X  # the swap is always undone
