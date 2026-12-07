"""Time-based splits. The ONLY way to read shots. Held-out season 2025 is kept out (D13)."""
import pandas as pd

PATH = "data/processed/shots.parquet"
HELD_OUT = 2025
# D11. Validation recipe, and the same recipe moved one season forward for the final test.
VALIDATION = dict(train=(2021, 2022), calib=(2023,), test=(2024,))
FINAL = dict(train=(2022, 2023), calib=(2024,), test=(2025,))


def load_dev(path=PATH):
    """All seasons before the held-out one. Filter runs inside the parquet read,
    so held-out rows are never loaded into memory."""
    return pd.read_parquet(path, filters=[("season", "<", HELD_OUT)])


def load_FINAL_TEST_ONLY(path=PATH):
    """Dev seasons PLUS 2025. Call only for B10, after the Manager's M5 approval."""
    return pd.read_parquet(path)


def split_by_season(df, train, calib, test):
    """Cut whole seasons. Checks: no overlap, and train < calib < test in time."""
    groups = [tuple(train), tuple(calib), tuple(test)]
    flat = [s for g in groups for s in g]
    assert len(flat) == len(set(flat)), "season in two slices"
    assert max(groups[0]) < min(groups[1]) and max(groups[1]) < min(groups[2]), "not in time order"
    return tuple(df[df["season"].isin(g)].copy() for g in groups)


def validation_split(df):
    """TRAIN 2021+2022, CALIBRATE 2023, VALIDATE 2024."""
    return split_by_season(df, **VALIDATION)
