"""W3-B2 (D90, D91): the frozen feature test. Spec = docs/w3-feature-spec.md (frozen, SHA-256 starts 14f8e2c750160a50). RUNS ONCE.

  python src/feature_test.py --check    stage 1 (base must reproduce the V5 walk-forward) and stage 2 (build every feature, print only
                                        counts and ranges, NO scores). Safe to repeat.
  python src/feature_test.py --run      stage 1, 2 and 3 (scores). Refuses a second time (guard file reports/feature_test_done.txt).

Each feature is added alone to the V5 recipe (xG logistic, W 40, K 20, ratings reset each season, coefficients fitted on the single prior
season, intercept fixed at the logit of the two prior seasons' home-win rate). Walk-forward on 2024-25 (fit 2023-24) and 2025-26 (fit 2024-25).
KEPT only if the paired bootstrap (2,000, seed 42) of per-game log loss (V5 minus V5+feature), pooled, has a 99.375% range above 0 AND the
slope of V5+feature is in 0.8 to 1.2. Every feature function takes its tables as arguments, so the poison tests can feed garbage.

Data mapping (not a spec change, said openly): `live/arenas.csv` lists the 32 current teams. Team 53 (Arizona, 2021-24) is mapped to Mullett Arena
(Tempe) and team 59 (Utah Hockey Club, 2024-25) to the Delta Center, the arena of team 68. Arenas are keyed by arena name.
"""
import sys
from math import asin, cos, radians, sin, sqrt
from pathlib import Path
from zoneinfo import ZoneInfo
from datetime import datetime

import numpy as np
import pandas as pd
from scipy.special import expit, logit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import game_eval as ev
import game_xg_logit as gx
import v5_fixes as fx
import v5_walkforward as wf

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
GUARD = REPORTS / "feature_test_done.txt"
ARENAS = ROOT / "live" / "arenas.csv"
SEASONS = (2024, 2025)
W, K = 40, 20
REST_CAP, KM_CAP, M_ARENA, K_GOALIE, LAST_STARTS = 3, 4000.0, 400.0, 3000.0, 10
BOOT, SEED, ALPHA_PCT = 2000, 42, (0.3125, 99.6875)  # 99.375% central range
FEATURES = ["1 rest", "2 load", "3 travel", "4 special teams", "5 score-adjusted", "6 arena home", "7 opponent-adjusted", "8 goalie form"]
EXTRA = {"1 rest": ["rest_diff"], "2 load": ["load_diff"], "3 travel": ["km_diff", "tz_diff"], "4 special teams": ["st_diff"], "8 goalie form": ["goalie_diff"]}


# ---------------- tables ----------------
def load_arenas(path=ARENAS) -> pd.DataFrame:
    a = pd.read_csv(path)[["team_id", "arena", "lat", "lon", "tz"]]
    extra = pd.DataFrame([{"team_id": 53, "arena": "Mullett Arena", "lat": 33.4244, "lon": -111.9296, "tz": "America/Phoenix"}])
    utah = a[a["team_id"] == 68].assign(team_id=59)
    return pd.concat([a, extra, utah], ignore_index=True).set_index("team_id")


def load_games() -> pd.DataFrame:
    g = pd.read_parquet(PROC / "games.parquet")
    return g.sort_values(["game_date", "game_id"]).reset_index(drop=True)


def load_shots() -> pd.DataFrame:
    """All shots (2021-22 on). `xg` = honest step-forward xG, NaN before 2023-24 (only starters use those seasons)."""
    s = pd.read_parquet(PROC / "shots.parquet", columns=["shot_id", "game_id", "season", "game_date", "period", "game_seconds", "is_goal", "shooter_skaters",
                                                          "defender_skaters", "score_diff", "shooting_team_id", "defending_team_id", "goalie_id"])
    o = pd.read_parquet(PROC / "predictions_oos.parquet", columns=["shot_id", "p_boost_cal"]).rename(columns={"p_boost_cal": "xg"})
    return s.merge(o, on="shot_id", how="left")


def team_long(games: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for side, opp in (("home", "away"), ("away", "home")):
        t = games[["game_id", "season", "game_date", f"{side}_id", f"{opp}_id"]].rename(columns={f"{side}_id": "team", f"{opp}_id": "opp"})
        t["home_id"] = games["home_id"].to_numpy()
        t["is_home"] = side == "home"
        rows.append(t)
    return pd.concat(rows, ignore_index=True).sort_values(["team", "game_date", "game_id"]).reset_index(drop=True)


def _days(s) -> np.ndarray:
    return pd.to_datetime(s).to_numpy("datetime64[D]").astype("int64")


def _pair(games, tl, col, name):
    """Per game: home value minus away value of tl[col], indexed by game_id."""
    h = tl[tl["is_home"]].set_index("game_id")[col]
    a = tl[~tl["is_home"]].set_index("game_id")[col]
    return (h - a.reindex(h.index)).rename(name).reindex(games["game_id"].to_numpy())


# ---------------- features 1, 2: rest and load ----------------
def rest_and_load(games: pd.DataFrame) -> pd.DataFrame:
    tl = team_long(games)
    d = _days(tl["game_date"])
    tl["day"] = d
    prev = tl.groupby("team")["day"].shift(1)
    tl["rest"] = (tl["day"] - prev - 1).fillna(3.0)  # a team's very first game in the data: 3 (fixed constant)
    n7 = np.zeros(len(tl))
    for _, idx in tl.groupby("team").indices.items():
        days = d[idx]
        n7[idx] = np.searchsorted(days, days, side="left") - np.searchsorted(days, days - 7, side="left")
    tl["n7"] = n7
    tl["rest_c"] = tl["rest"].clip(upper=REST_CAP)
    out = pd.DataFrame({"rest_diff": _pair(games, tl, "rest_c", "rest_diff"), "load_diff": _pair(games, tl, "n7", "load_diff")})
    out.attrs["team_rest"] = tl.set_index(["game_id", "team"])["rest"]
    return out


# ---------------- feature 3: travel ----------------
def haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(radians, (lat1, lon1, lat2, lon2))
    a = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371.0 * asin(sqrt(a))


def _offset_hours(tz, day) -> float:
    return datetime(int(day[:4]), int(day[5:7]), int(day[8:10]), 12, tzinfo=ZoneInfo(tz)).utcoffset().total_seconds() / 3600


def travel(games: pd.DataFrame, arenas: pd.DataFrame) -> pd.DataFrame:
    tl = team_long(games)
    site = tl["home_id"].map(arenas["arena"]), tl["home_id"].map(arenas["lat"]), tl["home_id"].map(arenas["lon"]), tl["home_id"].map(arenas["tz"])
    tl["lat"], tl["lon"], tl["tz"] = site[1].to_numpy(), site[2].to_numpy(), site[3].to_numpy()
    own = tl["team"].map(arenas["lat"]).to_numpy(), tl["team"].map(arenas["lon"]).to_numpy(), tl["team"].map(arenas["tz"]).to_numpy()
    new_season = tl["season"].ne(tl.groupby("team")["season"].shift(1)).to_numpy()  # also true for the very first game
    p_lat = np.where(new_season, own[0], tl.groupby("team")["lat"].shift(1).to_numpy())
    p_lon = np.where(new_season, own[1], tl.groupby("team")["lon"].shift(1).to_numpy())
    p_tz = np.where(new_season, own[2], tl.groupby("team")["tz"].shift(1).to_numpy())
    km, zones = np.zeros(len(tl)), np.zeros(len(tl))
    cache = {}
    for i, (la, lo, tz, pla, plo, ptz, day) in enumerate(zip(tl["lat"], tl["lon"], tl["tz"], p_lat, p_lon, p_tz, tl["game_date"])):
        km[i] = haversine_km(pla, plo, la, lo)
        k = (tz, ptz, day)
        if k not in cache:
            cache[k] = abs(_offset_hours(tz, day) - _offset_hours(ptz, day))
        zones[i] = cache[k]
    tl["km"], tl["zones"] = np.minimum(km, KM_CAP) / 1000, zones
    h = tl[tl["is_home"]].set_index("game_id")
    a = tl[~tl["is_home"]].set_index("game_id")
    idx = games["game_id"].to_numpy()
    return pd.DataFrame({"km_diff": (a["km"].reindex(idx) - h["km"].reindex(idx)).to_numpy(),
                         "tz_diff": (a["zones"].reindex(idx) - h["zones"].reindex(idx)).to_numpy()}, index=idx)


# ---------------- rating builders (features 4, 5, 7) ----------------
def ratings_from(games: pd.DataFrame, xg_against_team: pd.Series) -> pd.DataFrame:
    """V5 pipeline on any per-team-game quantity: `xg_against_team` indexed (game_id, defending team) = what the opponent produced against that team.
    Returns home_exp / away_exp (matchup features) indexed by game_id, built with the unchanged V5 smoother."""
    tg = gx.team_games(games, xg_against_team)
    return gx.features(games, gx.add_ratings(tg, W, K))


def _full_index(games):
    rows = [(g, t) for g, h, a in zip(games["game_id"], games["home_id"], games["away_id"]) for t in (h, a)]
    return pd.MultiIndex.from_tuples(rows, names=["game_id", "defending_team_id"])


def pp_against(games: pd.DataFrame, shots: pd.DataFrame) -> pd.Series:
    """Power-play xG scored AGAINST each team in each game (= the opponent's power-play xG = this team's short-handed xG against)."""
    s = shots[shots["xg"].notna() & (shots["shooter_skaters"] > shots["defender_skaters"])]
    return s.groupby(["game_id", "defending_team_id"])["xg"].sum().reindex(_full_index(games)).fillna(0.0)


def special_teams(games: pd.DataFrame, shots: pd.DataFrame) -> pd.Series:
    """Feature 4: st_diff = pp_exp_home - pp_exp_away (power-play xG for / short-handed xG against, V5 smoother)."""
    f = ratings_from(games, pp_against(games, shots))
    return (f["home_exp"] - f["away_exp"]).rename("st_diff")


def score_weights(prior_shots: pd.DataFrame) -> dict:
    """Feature 5: weight per score state from the PRIOR season only: w_s = 0.5 / q_s, q_s = A_s / (A_s + A_-s), A_s = xG of shots in state s."""
    st = prior_shots["score_diff"].clip(-2, 2)
    A = prior_shots.groupby(st)["xg"].sum()
    w = {}
    for s in range(-2, 3):
        q = 0.5 if s == 0 else A[s] / (A[s] + A[-s])
        w[s] = 0.5 / q
    return w


def score_adjusted(games: pd.DataFrame, shots: pd.DataFrame, weights: dict) -> pd.DataFrame:
    s = shots[shots["xg"].notna()].copy()
    s["wxg"] = s["xg"] * s["score_diff"].clip(-2, 2).map(weights)
    return ratings_from(games, s.groupby(["game_id", "defending_team_id"])["wxg"].sum().reindex(_full_index(games)).fillna(0.0))


def opp_adjusted_tg(tg_v5: pd.DataFrame) -> pd.DataFrame:
    """Per team-game xg_for / xg_against minus the opponent's quality: xg_for - (opp rate_against - league mean), xg_against - (opp rate_for - league mean)."""
    t = tg_v5[["game_id", "season", "game_date", "team", "opp", "is_home", "xg_for", "xg_against", "rate_for", "rate_against", "league_mean"]].copy()
    o = t.set_index(["game_id", "team"])[["rate_for", "rate_against"]]
    key = pd.MultiIndex.from_frame(t[["game_id", "opp"]])
    t["xg_for"] = t["xg_for"] - (o["rate_against"].reindex(key).to_numpy() - t["league_mean"])
    t["xg_against"] = t["xg_against"] - (o["rate_for"].reindex(key).to_numpy() - t["league_mean"])
    return t[["game_id", "season", "game_date", "team", "opp", "is_home", "xg_for", "xg_against"]]


def opponent_adjusted(games: pd.DataFrame, tg_v5: pd.DataFrame) -> pd.DataFrame:
    """Feature 7: past games enter the rating minus the opponent's quality at that time (the opponent's plain V5 pre-game rating)."""
    return gx.features(games, gx.add_ratings(opp_adjusted_tg(tg_v5), W, K))


# ---------------- feature 6: arena home advantage ----------------
def arena_offsets(games_all: pd.DataFrame, arenas: pd.DataFrame, season: int, M=M_ARENA) -> pd.Series:
    """Logit of the shrunk home-win rate of each game's arena, from seasons BEFORE `season` only. Indexed by game_id for every game in games_all."""
    prev = games_all[games_all["season"] < season]
    r = float(games_all[games_all["season"].isin([season - 2, season - 1])]["home_win"].mean())
    arena = games_all["home_id"].map(arenas["arena"])
    pa = prev["home_id"].map(arenas["arena"])
    grp = prev.groupby(pa.to_numpy())["home_win"].agg(["sum", "size"])
    u = ((grp["sum"] + M * r) / (grp["size"] + M))
    return pd.Series(logit(arena.map(u).fillna(r).to_numpy()), index=games_all["game_id"].to_numpy())


# ---------------- feature 8: goalie form ----------------
def starters_table(shots: pd.DataFrame) -> pd.DataFrame:
    """Starter of a game = the goalie who faced the most shots for the team (ties: the first shot). Columns game_id, team, goalie."""
    g = shots.assign(t=shots["period"] * 100000 + shots["game_seconds"]).groupby(["game_id", "defending_team_id", "goalie_id"]).agg(n=("is_goal", "size"), first=("t", "min")).reset_index()
    g = g.sort_values(["game_id", "defending_team_id", "n", "first"], ascending=[True, True, False, True]).drop_duplicates(["game_id", "defending_team_id"])
    return g.rename(columns={"defending_team_id": "team", "goalie_id": "goalie"})[["game_id", "team", "goalie"]]


def goalie_lookup(shots: pd.DataFrame, k_s=K_GOALIE):
    """form(goalie, date) = sum of (xG - goals) over the goalie's honest-xG shots in games on STRICTLY earlier dates / (shots + K) x 100."""
    s = shots[shots["xg"].notna()]
    d = s.groupby(["goalie_id", "game_id", "game_date"]).agg(n=("xg", "size"), gsax=("xg", "sum"), goals=("is_goal", "sum")).reset_index()
    d["gsax"] = d["gsax"] - d["goals"]
    tab = {}
    for gid, grp in d.sort_values("game_date").groupby("goalie_id"):
        tab[gid] = (grp["game_date"].to_numpy(), np.cumsum(grp["n"].to_numpy()), np.cumsum(grp["gsax"].to_numpy()))

    def form(goalie, date):
        if goalie not in tab:
            return 0.0
        dates, cn, cg = tab[goalie]
        i = np.searchsorted(dates, date, side="left")  # games dated before `date`
        return 0.0 if i == 0 else float(cg[i - 1] / (cn[i - 1] + k_s) * 100)
    return form


def likely_starters(games: pd.DataFrame, starters: pd.DataFrame, team_rest: pd.Series, last=LAST_STARTS) -> pd.DataFrame:
    """Per game: likely starter of each side from the team's last `last` EARLIER games (crossing seasons); back-to-back swap."""
    st = starters.set_index(["game_id", "team"])["goalie"]
    tl = team_long(games)
    out = {}
    for team, grp in tl.groupby("team"):
        seq = grp.sort_values(["game_date", "game_id"])
        ids = seq["game_id"].tolist()
        hist = [st.get((g, team)) for g in ids]
        for i, g in enumerate(ids):
            w = [x for x in hist[max(0, i - last):i] if x is not None and not pd.isna(x)]
            if not w:
                out[(g, team)] = None
                continue
            counts = {}
            for pos, x in enumerate(w):
                c = counts.setdefault(x, [0, 0])
                c[0] += 1
                c[1] = pos  # position of the most recent start
            order = sorted(counts, key=lambda x: (-counts[x][0], -counts[x][1]))
            pick = order[0]
            prev = hist[i - 1] if i > 0 else None
            if team_rest.get((g, team), 3) == 0 and prev is not None and pick == prev and len(order) > 1:
                pick = order[1]
            out[(g, team)] = pick
    idx = games["game_id"].to_numpy()
    h = [out.get((g, t)) for g, t in zip(idx, games["home_id"])]
    a = [out.get((g, t)) for g, t in zip(idx, games["away_id"])]
    return pd.DataFrame({"home_goalie": h, "away_goalie": a}, index=idx)


def goalie_diff(games: pd.DataFrame, shots: pd.DataFrame, team_rest: pd.Series) -> pd.Series:
    ls = likely_starters(games, starters_table(shots), team_rest)
    form = goalie_lookup(shots)
    dates = games.set_index("game_id")["game_date"]
    hf = [0.0 if x is None else form(x, dates[g]) for g, x in zip(ls.index, ls["home_goalie"])]
    af = [0.0 if x is None else form(x, dates[g]) for g, x in zip(ls.index, ls["away_goalie"])]
    return pd.Series(np.array(hf) - np.array(af), index=ls.index, name="goalie_diff")


# ---------------- model ----------------
def predict(ctx, season, Fbase, extra=None, offset=None):
    """V5 recipe, optionally with extra columns / per-game offsets. Fit on season-1, predict season. Returns Series indexed by game_id."""
    fit = ctx.games[ctx.games["season"] == season - 1]
    test = ctx.games[ctx.games["season"] == season]
    assert fit["season"].max() < test["season"].min()
    X = Fbase[["home_exp", "away_exp"]]
    if extra is not None:
        X = X.join(extra)
    off = fx.home_offset(ctx, season) if offset is None else offset
    off_fit = off if np.isscalar(off) else off.reindex(fit["game_id"]).to_numpy()
    off_test = off if np.isscalar(off) else off.reindex(test["game_id"]).to_numpy()
    b = fx.fit_with_offset(X.loc[fit["game_id"]], fit["home_win"], off_fit)
    p = expit(X.loc[test["game_id"]].to_numpy() @ b + off_test)
    return pd.Series(p, index=test["game_id"].to_numpy())


def pooled(ctx, fn):
    parts = []
    for s in SEASONS:
        p = fn(s)
        g = ctx.games.set_index("game_id").loc[p.index]
        parts.append(pd.DataFrame({"season": s, "p": p.to_numpy(), "y": g["home_win"].to_numpy(int)}, index=p.index))
    return pd.concat(parts)


def check_base(ctx):
    """Stage 1 (D91): the base must reproduce the V5 walk-forward numbers EXACTLY. Raises (stops) if not."""
    mine = pooled(ctx, lambda s: predict(ctx, s, ctx.F))
    ref = pooled(ctx, lambda s: fx.walk_predict(ctx, s, ("home",)))
    assert np.array_equal(mine["p"].to_numpy(), ref["p"].to_numpy()), "base predictions differ from v5_fixes.walk_predict(home)"
    ll, sl = ev.log_loss(mine["y"], mine["p"]), ev.calibration_slope(mine["y"], mine["p"])
    table = pd.read_csv(PROC / "v5_fixes_table.csv")
    home = table[table.iloc[:, 0].astype(str).str.contains("home")].iloc[0]
    assert round(ll, 5) == round(float(home["log_loss"]), 5) and round(sl, 3) == round(float(home["slope"]), 3), (ll, sl, home.to_dict())
    plain = wf.score(wf.walk_forward(ctx))  # the free-intercept reference of v5_walkforward.py
    free = pooled(ctx, lambda s: pd.Series(gx.fit_logit(ctx.F.loc[ctx.games[ctx.games.season == s - 1].game_id], ctx.games[ctx.games.season == s - 1].home_win)
                                           .predict_proba(ctx.F.loc[ctx.games[ctx.games.season == s].game_id])[:, 1], index=ctx.games[ctx.games.season == s].game_id.to_numpy()))
    assert abs(ev.log_loss(free["y"], free["p"]) - plain["log_loss"]) < 1e-12 and abs(ev.calibration_slope(free["y"], free["p"]) - plain["slope"]) < 1e-9
    return {"log_loss": ll, "slope": sl, "plain_log_loss": plain["log_loss"], "plain_slope": plain["slope"]}


def build_features(ctx, games_all, shots, arenas) -> dict:
    """Stage 2: per feature and per season, the inputs of the model. Returns {feature: {season: (Fbase, extra, offset)}}."""
    gm = ctx.games
    rl = rest_and_load(games_all)
    tr = travel(games_all, arenas)
    st = special_teams(gm, shots)
    gd = goalie_diff(games_all, shots, rl.attrs["team_rest"])
    f7 = opponent_adjusted(gm, ctx.tg)
    out = {f: {} for f in FEATURES}
    for s in SEASONS:
        out["1 rest"][s] = (ctx.F, rl[["rest_diff"]], None)
        out["2 load"][s] = (ctx.F, rl[["load_diff"]], None)
        out["3 travel"][s] = (ctx.F, tr, None)
        out["4 special teams"][s] = (ctx.F, st.to_frame(), None)
        w = score_weights(shots[(shots["season"] == s - 1) & shots["xg"].notna()])
        sa = score_adjusted(gm[gm["season"].isin([s - 1, s])], shots, w)
        out["5 score-adjusted"][s] = (sa, None, None)
        out["6 arena home"][s] = (ctx.F, None, arena_offsets(games_all, arenas, s))
        out["7 opponent-adjusted"][s] = (f7, None, None)
        out["8 goalie form"][s] = (ctx.F, gd.to_frame(), None)
    return out


def run_feature(ctx, spec):
    return pooled(ctx, lambda s: predict(ctx, s, *spec[s]))


def paired_range(base: pd.DataFrame, new: pd.DataFrame):
    y = base["y"].to_numpy(float)
    d = -(y * np.log(base["p"]) + (1 - y) * np.log(1 - base["p"])) + (y * np.log(new.loc[base.index, "p"]) + (1 - y) * np.log(1 - new.loc[base.index, "p"]))
    rng = np.random.default_rng(SEED)
    means = d.to_numpy()[rng.integers(0, len(d), size=(BOOT, len(d)))].mean(axis=1)
    lo, hi = np.percentile(means, ALPHA_PCT)
    return float(d.mean()), float(lo), float(hi)


def score_all(ctx, feats) -> pd.DataFrame:
    base = pooled(ctx, lambda s: predict(ctx, s, ctx.F))
    rows = []
    bll, bsl = ev.log_loss(base["y"], base["p"]), ev.calibration_slope(base["y"], base["p"])
    for f in FEATURES:
        new = run_feature(ctx, feats[f])
        gain, lo, hi = paired_range(base, new)
        sl = ev.calibration_slope(new["y"], new["p"])
        rows.append({"feature": f, "log_loss": ev.log_loss(new["y"], new["p"]), "v5_log_loss": bll, "gain": gain, "low_99_375": lo, "high_99_375": hi,
                     "slope": sl, "v5_slope": bsl, "range_above_0": lo > 0, "slope_in_band": 0.8 <= sl <= 1.2, "kept": bool(lo > 0 and 0.8 <= sl <= 1.2)})
    return pd.DataFrame(rows)


def stage2_summary(feats) -> pd.DataFrame:
    rows = []
    for f, per in feats.items():
        for s, (Fb, extra, off) in per.items():
            cols = {"home_exp": Fb["home_exp"], "away_exp": Fb["away_exp"]} if extra is None and off is None else {}
            if extra is not None:
                cols = {c: extra[c] for c in extra.columns}
            if off is not None:
                cols = {"offset": off}
            for c, v in cols.items():
                v = pd.Series(v).dropna()
                rows.append({"feature": f, "season": s, "column": c, "n": len(v), "min": v.min(), "mean": v.mean(), "max": v.max()})
    return pd.DataFrame(rows)


def md(df):
    head = "| " + " | ".join(map(str, df.columns)) + " |\n|" + "---|" * len(df.columns) + "\n"
    return head + "\n".join("| " + " | ".join(str(v) for v in r) + " |" for r in df.itertuples(index=False))


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    final = "--run" in argv
    if not final and "--check" not in argv:
        sys.exit("use --check or --run")
    if final and GUARD.exists():
        sys.exit(f"STOP: the feature test already ran (see {GUARD}). It runs once (D90).")
    ctx = wf.load_context()
    base = check_base(ctx)
    print(f"STAGE 1 OK: base reproduces the V5 walk-forward exactly (home-offset recipe log loss {base['log_loss']:.5f}, slope {base['slope']:.3f}; free-intercept reference {base['plain_log_loss']:.5f}, {base['plain_slope']:.3f})")
    games_all, shots, arenas = load_games(), load_shots(), load_arenas()
    feats = build_features(ctx, games_all, shots, arenas)
    pd.set_option("display.width", 200)
    print("STAGE 2: feature inputs built (counts and ranges only, no scores)")
    print(stage2_summary(feats).round(4).to_string(index=False))
    if not final:
        return
    res = score_all(ctx, feats)
    REPORTS.mkdir(exist_ok=True)
    res.to_csv(REPORTS / "feature_test_table.csv", index=False)
    text = ("# W3-B2 feature test (D90, D91). One run. Walk-forward 2024-25 and 2025-26, 2,624 games.\n\n"
            "Pass: 99.375% paired-bootstrap range of (V5 minus V5+feature) log loss entirely above 0, and slope of V5+feature in 0.8 to 1.2.\n\n" + md(res.round(5)) + "\n")
    (REPORTS / "feature_test.md").write_text(text)
    GUARD.write_text(f"feature test ran once; results in reports/feature_test_table.csv\n")
    print(res.round(5).to_string(index=False))
    from runs_log import log_run
    log_run("feature_test.py", {"seasons": list(SEASONS), "boot": BOOT}, {r["feature"]: r["gain"] for r in res.to_dict("records")})


if __name__ == "__main__":
    main()
