import sys
from pathlib import Path
import pytest
sys.path.insert(0, "src"); sys.path.insert(0, str(Path(__file__).parent / "fixtures"))
from fake_shots import make_fake_shots
import split, features


@pytest.fixture
def path(tmp_path):
    p = tmp_path / "shots.parquet"
    make_fake_shots(300).to_parquet(p)
    return str(p)


def test_load_dev_drops_2025(path):
    assert 2025 not in set(split.load_dev(path).season)


def test_final_loader_has_2025(path):
    assert 2025 in set(split.load_FINAL_TEST_ONLY(path).season)


def test_validation_split_is_by_time(path):
    tr, ca, va = split.validation_split(split.load_dev(path))
    assert set(tr.season) == {2021, 2022} and set(ca.season) == {2023} and set(va.season) == {2024}


def test_overlap_and_order_rejected(path):
    df = split.load_dev(path)
    with pytest.raises(AssertionError):
        split.split_by_season(df, (2021, 2022), (2022,), (2024,))
    with pytest.raises(AssertionError):
        split.split_by_season(df, (2023,), (2022,), (2024,))


def test_features_have_no_ids(path):
    X = features.make_X(split.load_dev(path), onehot=True)
    assert not any(f in c for c in X.columns for f in features.FORBIDDEN)


def test_missing_shot_type_is_not_a_signal(path):
    df = split.load_dev(path).head(5).copy()
    df["shot_type"] = [None, "wrist", None, "wrist", None]
    X = features.make_X(df)
    assert (X["shot_type"] == "wrist").all()
