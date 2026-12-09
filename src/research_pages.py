"""W3-I2 (D94): Wave 3 pages. Information only: nothing here changes a prediction, a model or a live file.

  research.html        feature-test results (none kept), engine and props scorecards, morning totals line, win curve,
                       one line on the goalie pull optimizer (tried, failed its reality check; no advice).
  games/<id>.html      post-game win-chance chart from live/game_goals.csv through ingame.chart_data (honest empty state).

Reads reports/*.csv, reports/ingame_win_curve_params.json, live/game_goals.csv, live/market_totals.csv (never a price column).
"""
import html
import json
import shutil
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

import eastern as et
import engine_predict as ep
import ingame as ig
import site_pages as sp

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "reports"
REPO = "https://github.com/kindagoatedchud0620/hockey-goalie-xg"
SPEC = REPO + "/blob/main/docs/w3-feature-spec.md"
PNGS = ("poisson_engine_calibration.png", "props_calibration.png", "ingame_win_curve.png")
TOTALS_OK = {"game_id", "snapshot_utc", "start_utc", "line", "over_nv_prob"}   # what the page may read from market_totals.csv


def _empty(text: str) -> str:
    return f"<p class='note'><b>No data yet.</b> {html.escape(text)}</p>"


def _rep(name):
    return REPO + f"/blob/main/reports/{name}"


def _read(path):
    return pd.read_csv(path) if Path(path).exists() else None


def load_goals(live):
    p = Path(live) / "game_goals.csv"
    return pd.read_csv(p, dtype={"game_id": str}) if p.exists() else None


# ---------- research page blocks ----------
def feature_block() -> str:
    t = _read(REPORTS / "feature_test_table.csv")
    h = "<h2>Feature test (8 features, once)</h2>"
    if t is None:
        return h + _empty("reports/feature_test_table.csv is not there yet. It is made by python src/feature_test.py.")
    kept = int(t["kept"].astype(bool).sum())
    rows = "".join(
        f"<tr><td>{r.feature}</td><td>{r.gain:+.5f}</td><td>{r.low_99_375:+.5f} to {r.high_99_375:+.5f}</td>"
        f"<td>{'yes' if r.range_above_0 else 'no'}</td><td>{r.slope:.3f}</td><td>{'kept' if r.kept else 'not kept'}</td></tr>"
        for r in t.itertuples())
    return (h + f"<p class='banner'><b>{'Kept: ' + str(kept) if kept else 'None kept.'}</b> No feature beat the V5 model with a range above zero. "
            "The frozen spec was run once. No v7 candidate.</p>"
            "<table><tr><th>Feature</th><th>Gain in log loss (positive is better)</th><th>Range (99.375%)</th>"
            "<th>Range above 0?</th><th>Slope</th><th>Result</th></tr>" + rows + "</table>"
            f"<p class='small'><a href='{SPEC}'>Frozen spec</a> · <a href='{_rep('feature_test.md')}'>Full report</a></p>")


def _scorecard(df, first_col, cols_fmt) -> str:
    head = "".join(f"<th>{c}</th>" for c in cols_fmt.values())
    rows = []
    for r in df.itertuples(index=False):
        d = r._asdict()
        rows.append("<tr>" + f"<td>{d[first_col]}</td>" + "".join(
            f"<td>{d[k]:.4f}</td>" if isinstance(d[k], float) else f"<td>{d[k]}</td>" for k in cols_fmt if k != first_col) + "</tr>")
    return f"<table><tr><th>{first_col}</th>{head}</tr>" + "".join(rows) + "</table>"


ENGINE_COLS = {"market": "Market", "games": "Games", "mean_predicted": "Mean predicted", "actual_rate": "Actual rate",
               "log_loss": "Log loss", "baseline_log_loss": "Constant log loss", "slope": "Slope (1 is ideal)",
               "gap_vs_constant": "Gain vs constant", "gap_low": "Range low", "gap_high": "Range high"}
PROPS_COLS = {"prop": "Prop", "rows": "Rows", "mean_predicted": "Mean predicted", "actual_rate": "Actual rate",
              "log_loss": "Log loss", "baseline_log_loss": "Constant log loss", "slope": "Slope (1 is ideal)",
              "gap_vs_constant": "Gain vs constant", "gap_low": "Range low", "gap_high": "Range high"}


def scorecards_block() -> str:
    h = "<h2>Research scorecards (information only)</h2>"
    out = [h, "<p class='banner'><b>Research only.</b> The Poisson engine does not replace V5. Props are not betting advice.</p>"]
    e = _read(REPORTS / "poisson_engine_table.csv")
    if e is not None:
        out.append("<h3>Poisson engine (moneyline, overtime, puck line, totals)</h3>" + _scorecard(e, "market", ENGINE_COLS)
                   + f"<p class='small'>Full report: <a href='{_rep('poisson_engine.md')}'>poisson_engine.md</a>.</p>")
    else:
        out.append(_empty("reports/poisson_engine_table.csv is not there yet. It is made by python src/poisson_engine.py."))
    p = _read(REPORTS / "props_table.csv")
    if p is not None:
        out.append("<h3>Player props</h3>" + _scorecard(p, "prop", PROPS_COLS)
                   + f"<p class='small'>Full report: <a href='{_rep('props.md')}'>props.md</a>.</p>")
    else:
        out.append(_empty("reports/props_table.csv is not there yet. It is made by python src/props_lab.py."))
    return "".join(out)


def _engine_over(live, m: pd.DataFrame) -> dict:
    """game_id -> the engine's P(total goals > line) at the morning line. Only rows the engine made before puck drop count."""
    f = Path(live) / "engine_predictions.csv"
    if not f.exists() or not ep.model_path(2026, live).exists():
        return {}
    e = pd.read_csv(f, dtype={"game_id": str})
    if e.empty:
        return {}
    e = e.drop_duplicates("game_id", keep="last").set_index("game_id")
    params = json.loads(ep.model_path(2026, live).read_text())["params"]
    out = {}
    for r in m.itertuples():
        if r.game_id not in e.index:
            continue
        er = e.loc[r.game_id]
        if pd.Timestamp(er["made_at_utc"]) >= pd.Timestamp(r.start_utc):
            continue                                         # not made before puck drop: not shown
        out[r.game_id] = float(ep.p_over(er["lambda_home"], er["lambda_away"], float(r.line), params=params, live=live)[0])
    return out


def totals_block(live, teams_by_game=None) -> str:
    """Morning totals line: the market's no-vig over chance next to the engine's (W3-I3, D95). Never a price: only TOTALS_OK is read."""
    h = "<h2>Morning totals line</h2>"
    f = Path(live) / "market_totals.csv"
    if not f.exists():
        return h + _empty("The morning run writes live/market_totals.csv (W3-A2). Nothing is compared until it has rows.")
    m = pd.read_csv(f, dtype={"game_id": str})
    if not TOTALS_OK <= set(m.columns):
        return h + _empty("live/market_totals.csv does not have the agreed columns yet. The page shows nothing from it until it does.")
    if m.empty:
        return h + _empty("live/market_totals.csv has no rows yet. Nothing is compared until it has rows.")
    m = m.sort_values("snapshot_utc").groupby("game_id", as_index=False).tail(1)
    teams_by_game = teams_by_game or {}
    eng = _engine_over(live, m)
    rows = []
    for r in m.itertuples():
        mk = float(r.over_nv_prob)
        if r.game_id in eng:
            e = eng[r.game_id]
            ecell, gap = f"{e:.1%}", f"{(e - mk) * 100:+.1f}"
        else:
            ecell, gap = "-", "-"
        rows.append(f"<tr><td>{html.escape(teams_by_game.get(r.game_id, r.game_id))}</td><td>{html.escape(et.to_et(r.start_utc))}</td>"
                    f"<td>{r.line:g}</td><td>{ecell}</td><td>{mk:.1%}</td><td>{gap}</td>"
                    f"<td>{html.escape(et.to_et(r.snapshot_utc))}</td></tr>")
    if eng:
        note = ("The engine's chance is written before each game (live/engine_predictions.csv). "
                "Only games the engine called before puck drop are compared. Information only.")
    elif (Path(live) / "engine_predictions.csv").exists():
        note = "No engine chance for these games was written before puck drop, so there is no comparison. Information only."
    else:
        note = "The engine's chance for live games is not written yet, so there is no comparison. Information only."
    return (h + "<p>The line most books share. The over chance is with the bookmakers' margin taken out (no-vig). "
            "Gap is the engine minus the market, in points.</p>"
            "<table><tr><th>Game</th><th>Start</th><th>Line</th><th>Engine over</th><th>Market over (no-vig)</th><th>Gap (points)</th>"
            "<th>Snapshot</th></tr>" + "".join(rows) + "</table>"
            f"<p class='small'>{html.escape(note)}</p>")


def win_curve_block() -> str:
    h = "<h2>In-game win curve</h2>"
    t = _read(REPORTS / "ingame_win_curve_table.csv")
    if t is None:
        return h + _empty("reports/ingame_win_curve_table.csv is not there yet. It is made by python src/ingame.py.")
    fig = go.Figure()
    for lead in (-2, -1, 0, 1, 2):
        d = t[(t["lead"] == lead) & (t["games"] >= 50)].sort_values("minute")
        if len(d):
            fig.add_trace(go.Scatter(x=d["minute"], y=d["p_home"] * 100, mode="lines", name=f"home lead {lead:+d}"))
    fig.update_layout(height=380, margin=dict(l=10, r=10, t=10, b=40), xaxis_title="minute of regulation",
                      yaxis_title="home win chance (%)", yaxis_range=[0, 100])
    return (h + "<p>Chance the home team wins, from the score and the minute (fitted on all five seasons, checked on 2025-26). "
            "Information only.</p>" + sp.plot_div(fig)
            + f"<p class='small'><a href='{_rep('ingame.md')}'>Full in-game report</a>.</p>")


def pull_note() -> str:
    return ("<h2>Goalie pull</h2><p>Tried. The pull optimizer failed its reality check against real games, so no pull advice is shown. "
            f"<a href='{_rep('ingame.md')}'>Report</a>.</p>")


def research_page(live) -> tuple:
    body = (feature_block() + scorecards_block() + totals_block(live) + win_curve_block() + pull_note())
    return "Research (Wave 3, information only)", body


def write_research(live, out, css="", footer="") -> Path:
    out = Path(out)
    (out / "research").mkdir(parents=True, exist_ok=True)
    for n in PNGS:
        if (REPORTS / n).exists():
            shutil.copy(REPORTS / n, out / "research" / n)
    title, body = research_page(live)
    path = out / "research.html"
    path.write_text(sp.shell(title, body, 0, css, footer))
    return path


# ---------- post-game chart on each game page ----------
def post_game_html(gid, goals, res, home_id) -> str:
    h = "<h2>Win chance through the game</h2>"
    if goals is None:
        return h + _empty("The goal file is not there yet (live/game_goals.csv). The chart appears after the nightly run writes it.")
    g = goals[goals["game_id"] == gid]
    if g.empty:
        return h + _empty("No goals for this game in the goal file yet.")
    r = res[res["game_id"] == gid] if res is not None else pd.DataFrame()
    if r.empty or pd.isna(r.iloc[0]["home_win"]):
        return h + _empty("The game has no result yet. The chart is drawn once it is final.")
    if str(r.iloc[0]["end_type"]) == "SO":
        return h + _empty("Decided in a shootout; no chart.")
    params_p = REPORTS / "ingame_win_curve_params.json"
    if not params_p.exists():
        return h + _empty("The win curve parameters are not there yet.")
    params = json.loads(params_p.read_text())
    data = ig.chart_data(g[["period", "seconds_elapsed", "team_id", "home_score", "away_score"]], int(home_id),
                         bool(r.iloc[0]["home_win"]), params)
    pts = data["points"]
    fig = go.Figure(go.Scatter(x=[p["sec"] / 60 for p in pts], y=[p["p_home"] * 100 for p in pts], mode="lines",
                               line_shape="hv", name="home win chance",
                               text=[f"{p['home']}-{p['away']}" for p in pts], hovertemplate="%{x:.1f} min, score %{text}, %{y:.0f}%<extra></extra>"))
    fig.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=40), xaxis_title="game minute", yaxis_title="home win chance (%)",
                      yaxis_range=[0, 100], showlegend=False)
    sw = data["biggest_swing"]
    note = (f"Biggest swing: {sw['side']} goal at minute {sw['sec'] // 60}, from {sw['p_before']:.0%} to {sw['p_after']:.0%}."
            if sw else "No goals.")
    return h + sp.plot_div(fig) + f"<p class='small'>{html.escape(note)} Information only.</p>"


def game_extra_fn(live):
    """For site_pages.write_all: returns f(row) -> html for one game row (uses the goal file and results)."""
    live = Path(live)
    goals = load_goals(live)
    res = _read(live / "results.csv")
    if res is not None:
        res["game_id"] = res["game_id"].astype(str)
    return lambda row: post_game_html(str(row["game_id"]), goals, res, row["home_id"])
