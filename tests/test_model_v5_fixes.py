import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, "src")
import v5_fixes as fx
import v5_walkforward as wf
from test_model_v5_walkforward import fake


def ctx_for(tmp_path, flip_after=None):
    g, x = fake(tmp_path, flip_after=flip_after)
    ctx = wf.load_context(g, x)
    early = pd.DataFrame({"season": [2021] * 50 + [2022] * 50, "home_win": [True, False] * 50})  # real data has these seasons
    ctx.all_games = pd.concat([early, ctx.all_games], ignore_index=True)
    return ctx


def test_every_fix_predicts_every_game_once_in_range(tmp_path):
    ctx = ctx_for(tmp_path)
    for flags in [(), ("recal",), ("carry",), ("more",), ("home",), ("recal", "carry", "more", "home")]:
        d = wf.walk_forward(ctx, fx.make_predict(flags))
        assert len(d) == 2 * 160 and d.index.is_unique and d["p"].between(0, 1).all() and d["p"].notna().all(), flags


def test_more_equals_plain_for_the_first_season_and_differs_later(tmp_path):
    ctx = ctx_for(tmp_path)
    plain, more = fx.make_predict(())(ctx, 2024), fx.make_predict(("more",))(ctx, 2024)
    pd.testing.assert_series_equal(plain, more)
    assert not np.allclose(fx.make_predict(())(ctx, 2025), fx.make_predict(("more",))(ctx, 2025))


def test_carry_changes_only_later_seasons_and_uses_only_the_past(tmp_path):
    ctx = ctx_for(tmp_path)
    c, f = ctx.F_carry, ctx.F
    first = ctx.games[ctx.games.season == 2023]["game_id"]
    pd.testing.assert_frame_equal(c.loc[first], f.loc[first])  # nothing earlier to carry in 2023-24
    later = ctx.games[ctx.games.season == 2024]["game_id"]
    assert not np.allclose(c.loc[later], f.loc[later])
    ctx2 = ctx_for(tmp_path, flip_after=2025)  # rewriting 2025 must not move 2024 features
    pd.testing.assert_frame_equal(ctx2.F_carry.loc[later], c.loc[later])


def test_fixed_offset_fit_recovers_known_model():
    rng = np.random.default_rng(1)
    X = rng.normal(size=(20000, 2)); off = 0.3
    y = rng.random(20000) < 1 / (1 + np.exp(-(X @ [1.0, -0.5] + off)))
    np.testing.assert_allclose(fx.fit_with_offset(X, y, off), [1.0, -0.5], atol=0.06)


def test_recalibration_fixes_overconfident_fake_predictions():
    rng = np.random.default_rng(2)
    z = rng.normal(0, 1, 30000); y = rng.random(30000) < 1 / (1 + np.exp(-0.5 * z))
    p = 1 / (1 + np.exp(-z))  # twice too confident
    a, b = fx.calibration_map(y, p)
    assert abs(b - 0.5) < 0.05 and abs(a) < 0.05


def test_recal_uses_no_season_being_predicted(tmp_path):
    ctx = ctx_for(tmp_path)
    ctx2 = ctx_for(tmp_path, flip_after=2025)
    pd.testing.assert_series_equal(fx.make_predict(("recal",))(ctx, 2024), fx.make_predict(("recal",))(ctx2, 2024))


def test_keep_rule_and_combination_rule():
    ref = dict(log_loss=0.677, slope=0.79)
    good = dict(log_loss=0.676, slope=0.85)
    assert fx.better(good, ref)
    assert not fx.better(dict(log_loss=0.676, slope=0.70), ref)   # log loss better, slope worse
    assert not fx.better(dict(log_loss=0.678, slope=0.95), ref)   # slope better, log loss worse
    singles = {"recal": good, "carry": dict(log_loss=0.6755, slope=0.84), "more": dict(log_loss=0.70, slope=0.5), "home": good}
    # combination good on both -> all kept
    f, kept, combo, _ = fx.decide(ref, singles, lambda k: dict(log_loss=0.675, slope=0.9))
    assert kept == ["recal", "carry", "home"] and f == tuple(kept)
    # combination bad -> best single kept (lowest log loss = carry)
    f, kept, combo, _ = fx.decide(ref, singles, lambda k: dict(log_loss=0.690, slope=0.9))
    assert f == ("carry",)
    # none kept -> plain; one kept -> it, combination not run
    assert fx.decide(ref, {k: dict(log_loss=0.7, slope=0.5) for k in fx.FIXES}, None)[0] == ()
    one = {k: dict(log_loss=0.7, slope=0.5) for k in fx.FIXES}; one["home"] = good
    assert fx.decide(ref, one, None)[0] == ("home",)


def test_source_guards():
    src = Path("src/v5_fixes.py").read_text().lower()
    assert "odds" not in src and "load_final" not in src
