"""Hierarchical goalie model on fake goalies with known career levels. Small and fast."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from goalie_hier import fit_checks, fit_hier  # noqa: E402

SE = 0.5  # shot noise per goalie-season, goals per 100 shots


@pytest.fixture(scope="module")
def fitted():
    rng = np.random.default_rng(0)
    truth = rng.normal(0, 0.6, 20)  # goalies 0-9 get 1 season, goalies 10-19 get 5 seasons
    rows = [(g, 2020 + s, truth[g] + rng.normal(0, 0.3) + rng.normal(0, SE), SE)
            for g in range(20) for s in range(1 if g < 10 else 5)]
    df = pd.DataFrame(rows, columns=["goalie_id", "season", "y", "se"])
    idata = fit_hier(df, seed=1, chains=2, tune=500, draws=500)
    car = idata.posterior["career"].stack(s=("chain", "draw")).to_numpy()
    return truth, np.quantile(car, [0.025, 0.975], axis=1)


def test_known_career_levels_are_recovered_within_their_range(fitted):
    truth, (low, high) = fitted
    inside = ((truth >= low) & (truth <= high)).mean()
    assert inside >= 0.8  # a 95% range should hold about 19 of 20


def test_more_seasons_gives_a_narrower_career_range(fitted):
    _, (low, high) = fitted
    width = high - low
    assert width[10:].mean() < width[:10].mean()


def test_fit_checks_report_all_three_numbers():
    rows = pd.DataFrame({"goalie_id": [1, 1, 2, 2], "y": [0.1, -0.2, 0.3, 0.0], "se": [0.5] * 4})
    checks = fit_checks(fit_hier(rows, chains=2, tune=200, draws=200))
    assert set(checks) == {"divergences", "max_rhat", "min_bulk_ess"}
