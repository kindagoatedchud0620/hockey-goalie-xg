"""D-B1 (D75): the live dashboard. Reads live/ only, writes one static page and PNG charts.

  python src/dashboard.py [--out site]

Plain HTML, no JavaScript, no external fonts, scripts or images. Every number comes with its range; a chart with fewer than
30 games (or no market or shadow rows) shows a "not enough games yet" panel instead. The page never shows a pass or fail:
it is PROGRESS ONLY until the end of 2027-28. No new maths: it calls live_grade, market_grade and shadow_grade (and game_eval).
A section that fails shows an error panel; it never blocks the others. The model code never reads this page or any market file.
"""
import argparse
import html
import shutil
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import game_eval as ev
import live_grade as lg
import market_grade as mg
import market_study as ms
import shadow_grade as sg
import eastern as et
import site_api as sa
import case_page as cp
import research_pages as rp
import site_pages as sp
from market_fetch import TEAM_IDS

ROOT = Path(__file__).resolve().parent.parent
LIVE = ROOT / "live"
MIN_GAMES = 30
CHECKPOINTS = 25
BOOT_PLOT = 500          # bootstrap resamples at the chart checkpoints; the headline numbers use the graders' own 2,000
REPO = "https://github.com/kindagoatedchud0620/hockey-goalie-xg"
REPORT = REPO + "/blob/main/reports/report.md"
BLUE, GREY, ORANGE, GREEN, PURPLE, RED = "#1f6fb4", "#777777", "#d9822b", "#2e8b57", "#7b4fa3", "#c0392b"
# From the V6-C simulation study (D67): chance a CALIBRATED model with a true edge passes both parts of D51, by games played.
SIM = {700: {0.005: 0.011, 0.01: 0.236}, 2000: {0.005: 0.442, 0.01: 0.766}, 2624: {0.005: 0.579, 0.01: 0.854}}
NAMES = {}
for _n, _i in TEAM_IDS.items():
    NAMES.setdefault(_i, _n.title())


def team(i) -> str:
    return NAMES.get(int(i), f"team {i}")


# ---------- loading ----------
def read(live: Path, name: str, **kw):
    p = Path(live) / name
    return pd.read_csv(p, dtype={"game_id": str}, **kw) if p.exists() else None


def sim_text(n_games: int) -> str:
    sizes = sorted(SIM)
    near = min(sizes, key=lambda s: abs(s - n_games))
    a, b = SIM[near][0.005], SIM[near][0.01]
    if n_games < sizes[0] / 2:
        lead = f"We have {n_games} graded games, far below the smallest simulated size ({sizes[0]}), so the chances are lower still. Still, the "
    else:
        lead = f"With {n_games} graded games (nearest simulated size: {near}), the "
    return (f"{lead}simulation study says a calibrated model with a true edge of 0.01 log loss would pass both parts of the D51 test "
            f"about {b:.0%} of the time, and one with a true edge of 0.005 about {a:.0%} (at {near} games). Not seeing a pass says little yet.")


# ---------- small helpers for charts ----------
def checkpoint_dates(g: pd.DataFrame, k=CHECKPOINTS):
    """Dates at which to evaluate a running number: about k evenly spaced ones once MIN_GAMES have been played; always the last."""
    days = sorted(g["game_date"].unique())
    cum = g.groupby("game_date").size().reindex(days).cumsum().to_numpy()
    ok = [d for d, c in zip(days, cum) if c >= MIN_GAMES]
    if not ok:
        return []
    idx = sorted(set(np.linspace(0, len(ok) - 1, min(k, len(ok))).round().astype(int)))
    return [ok[i] for i in idx]


def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def save(fig, out: Path, name: str):
    fig.tight_layout()
    fig.savefig(out / name, dpi=110)
    plt.close(fig)
    return name


def note(game_text: str, need: str) -> str:
    return f'<div class="note"><b>Not enough games yet.</b> {html.escape(game_text)} {html.escape(need)}</div>'


def fmt_range(x, lo, hi, d=5):
    return f"{x:+.{d}f} (95% range {lo:+.{d}f} to {hi:+.{d}f})"


# ---------- sections: each returns an HTML string ----------
def section_header(data, n_graded):
    pred = data["pred"]
    last = html.escape(et.to_et(pred["made_at_utc"].max())) if pred is not None and len(pred) else "no predictions yet"
    return (f"<h1>Hockey game model: live test</h1>"
            f'<p class="banner"><b>PROGRESS ONLY.</b> Nothing here is a pass or a fail. The model is graded once, at the end of the 2027-28 regular season. '
            f"Last model run: {last}. Graded games so far: <b>{n_graded}</b>.</p><p>{html.escape(sim_text(n_graded))}</p>")


def section_today(data):
    pred, res, mkt, sh = data["pred"], data["res"], data["mkt"], data["sh"]
    if pred is None or pred.empty:
        return "<h2>Latest games</h2><p>No predictions yet.</p>"
    day = pred["game_date"].max()
    t = pred[pred["game_date"] == day].sort_values(["start_utc", "game_id"])
    rows = []
    for r in t.itertuples():
        cells = [f"{team(r.away_id)} at {team(r.home_id)}", html.escape(et.to_et(r.start_utc)), f"{r.p_home:.3f}"]
        for m in sg.CHALLENGERS:
            v = sh[(sh["game_id"] == r.game_id) & (sh["model"] == m)]["p_home"] if sh is not None else []
            cells.append(f"{float(v.iloc[0]):.3f}" if len(v) else "-")
        mm = mkt[mkt["game_id"] == r.game_id].sort_values("snapshot_utc") if mkt is not None else []
        cells.append(f"{mm.iloc[-1]['home_nv_prob']:.3f}" if len(mm) else "-")
        rr = res[res["game_id"] == r.game_id] if res is not None else []
        cells.append(("home won" if bool(rr.iloc[0]["home_win"]) else "away won") if len(rr) else "-")
        rows.append("<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
    head = "".join(f"<th>{h}</th>" for h in ["Game", "Start (ET)", "Main", "recal", "more", "elo", "Market (latest)", "Result"])
    return (f"<h2>Latest games ({html.escape(str(day))})</h2><p>Home-win probabilities. Market = the no-vig home probability, median across bookmakers.</p>"
            f"<table><tr>{head}</tr>{''.join(rows)}</table>")


def section_main(data, out):
    g = data["g"]
    n = len(g)
    h = "<h2>1. Is the model beating the baseline?</h2>"
    if n < MIN_GAMES:
        return h + note(f"{n} graded games.", f"This chart needs {MIN_GAMES}.")
    y, p, b = g["y"].to_numpy(), g["p_home"].to_numpy(), g["base"].to_numpy()
    s = lg.grade(g)
    mk = data["gm"]
    days = checkpoint_dates(g)
    fig, ax = plt.subplots(2, 1, figsize=(8, 6.2), sharex=True, gridspec_kw={"height_ratios": [3, 2]})
    xs, ll_m, ll_b, gp, lo, hi = [], [], [], [], [], []
    for d in days:
        sub = g[g["game_date"] <= d]
        yy, pp, bb = sub["y"].to_numpy(), sub["p_home"].to_numpy(), sub["base"].to_numpy()
        xs.append(len(sub)); ll_m.append(ev.log_loss(yy, pp)); ll_b.append(ev.log_loss(yy, bb))
        gap, l, hh = ev.bootstrap_gap(yy, pp, bb, n=BOOT_PLOT)
        gp.append(gap); lo.append(l); hi.append(hh)
    ax[0].plot(xs, ll_m, color=BLUE, marker="o", ms=3, label="main model")
    ax[0].plot(xs, ll_b, color=GREY, marker="o", ms=3, label="always the season's home-win rate (baseline)")
    if mk is not None and len(mk) >= MIN_GAMES:
        mx, ml = [], []
        for d in checkpoint_dates(mk):
            sub = mk[mk["game_date"] <= d]
            mx.append(len(sub)); ml.append(ev.log_loss(sub["y"].to_numpy(), sub["p_close"].to_numpy()))
        ax[0].plot(mx, ml, color=ORANGE, marker="o", ms=3, label="market close (games with odds only)")
    ax[0].set_ylabel("running log loss (lower is better)"); ax[0].legend(fontsize=8); ax[0].grid(alpha=.3)
    ax[1].plot(xs, gp, color=BLUE, marker="o", ms=3)
    ax[1].fill_between(xs, lo, hi, color=BLUE, alpha=.2, label="95% range")
    ax[1].axhline(0, color="k", lw=.8)
    ax[1].set_ylabel("baseline minus model\n(above 0 = model better)"); ax[1].set_xlabel("graded games"); ax[1].legend(fontsize=8); ax[1].grid(alpha=.3)
    img = save(fig, out, "running_log_loss.png")
    txt = (f"<p>Main model log loss <b>{s['log_loss']:.5f}</b> vs baseline <b>{s['baseline_log_loss']:.5f}</b> on {n} games; gap (baseline minus model) "
           f"<b>{fmt_range(s['gap'], s['gap_low'], s['gap_high'])}</b>. Brier {s['brier']:.5f}.</p>")
    if mk is not None and len(mk) >= 2:
        a = mg.model_vs_market(mk)
        txt += (f"<p>Against the market, on the {a['games']} games that have odds: model {a['model_log_loss']:.5f}, market close {a['close']['market_log_loss']:.5f}, "
                f"gap (market minus model) <b>{fmt_range(a['close']['gap'], a['close']['low'], a['close']['high'])}</b>. The market is expected to be hard to beat.</p>")
    return h + txt + f'<img src="{img}" alt="Running log loss and gap with 95% range">'


def section_calibration(data, out):
    g = data["g"]
    n = len(g)
    h = "<h2>2. Are the probabilities honest? (calibration)</h2>"
    if n < MIN_GAMES:
        return h + note(f"{n} graded games.", f"This chart needs {MIN_GAMES}.")
    y, p = g["y"].to_numpy(), g["p_home"].to_numpy()
    k = 5 if n < 300 else 8
    order = np.argsort(p)
    bins = np.array_split(order, k)
    px = [p[i].mean() for i in bins]
    obs = [y[i].mean() for i in bins]
    ci = [wilson(y[i].sum(), len(i)) for i in bins]
    slope = ev.calibration_slope(y, p)
    lo, hi = lg.slope_range(y, p)
    fig, ax = plt.subplots(figsize=(5.8, 5.4))
    ax.plot([0, 1], [0, 1], color=GREY, lw=1, label="perfect")
    ax.errorbar(px, obs, yerr=[np.array(obs) - np.array([c[0] for c in ci]), np.array([c[1] for c in ci]) - np.array(obs)],
                fmt="o", color=BLUE, capsize=3, label=f"{k} equal-size groups (95% range)")
    ax.set_xlim(.3, .75); ax.set_ylim(.1, .95)
    ax.set_xlabel("predicted home-win probability"); ax.set_ylabel("share of games the home team won"); ax.legend(fontsize=8); ax.grid(alpha=.3)
    img = save(fig, out, "calibration.png")
    return (h + f"<p>Calibration slope <b>{slope:.3f}</b> (95% range {lo:.3f} to {hi:.3f}; 1 = honest, under 1 = overconfident). "
            f"The test's slope band is 0.8 to 1.2. Groups hold about {n // k} games each, so the error bars are wide.</p>"
            f'<img src="{img}" alt="Calibration groups with 95% range">')


def section_paper(data, out):
    mk = data["gm"]
    h = "<h2>3. Paper trading (fake money)</h2>"
    n = 0 if mk is None else len(mk)
    if n < MIN_GAMES:
        return h + note(f"{n} games have a result and a morning and closing price.", f"This chart needs {MIN_GAMES}.")
    t = mg.paper_trade(mk)
    path, dates = t["bankroll_path"], t["path_dates"]
    peak = np.maximum.accumulate(path)
    fig, ax = plt.subplots(figsize=(8, 4))
    x = range(len(path))
    ax.plot(x, path, color=BLUE, label="bankroll")
    ax.fill_between(x, path, peak, color=RED, alpha=.25, label="drawdown from the peak")
    ax.axhline(mg.BANKROLL0, color="k", lw=.8)
    ax.set_xlabel("game days with prices"); ax.set_ylabel("units (start 100)"); ax.legend(fontsize=8); ax.grid(alpha=.3)
    img = save(fig, out, "bankroll.png")
    return (h + "<p>One bet per game at most, at the morning median price, when the model's expected return is above 3%; quarter Kelly, capped at 2% of the bankroll. "
            f"<b>Fake money only. No real bets.</b></p><p>{t['bets']} bets in {t['games']} games: staked {t['staked']:.2f}, profit <b>{t['profit']:+.2f}</b>, "
            f"return on stakes <b>{t['return_on_stakes']:+.1%}</b>, max drawdown {t['max_drawdown_pct']:.1f}% ({t['max_drawdown_units']:.1f} units), "
            f"per-bet Sharpe {t['per_bet_sharpe']:.2f}. With few bets, profit is mostly luck: the chart shows the path, not skill.</p>"
            f'<img src="{img}" alt="Paper-trading bankroll and drawdown">')


def section_clv(data, out):
    mk = data["gm"]
    h = "<h2>4. Closing line value</h2>"
    n = 0 if mk is None else len(mk)
    if n < MIN_GAMES:
        return h + note(f"{n} games have a morning and closing price.", f"This chart needs {MIN_GAMES}.")
    xs, sh_, lo, hi = [], [], [], []
    for d in checkpoint_dates(mk):
        sub = mk[mk["game_date"] <= d]
        c = mg.clv(sub)
        moved = round((c["toward"] + c["away"]) * len(sub))
        if moved:
            toward = round(c["toward"] * len(sub))
            l, u = wilson(toward, moved)
            xs.append(len(sub)); sh_.append(toward / moved); lo.append(l); hi.append(u)
    c = mg.clv(mk)
    fig, ax = plt.subplots(figsize=(8, 4))
    if xs:
        ax.plot(xs, sh_, color=BLUE, marker="o", ms=3)
        ax.fill_between(xs, lo, hi, color=BLUE, alpha=.2, label="95% range")
    ax.axhline(0.5, color="k", lw=.8, label="50% = no information")
    ax.set_ylim(0, 1); ax.set_xlabel("games with prices"); ax.set_ylabel("share of price moves toward the model")
    ax.legend(fontsize=8); ax.grid(alpha=.3)
    img = save(fig, out, "clv.png")
    return (h + f"<p>From the morning price to the close, the market moved toward the model in {c['toward']:.1%} of games, away in {c['away']:.1%}, "
            f"not at all in {c['unchanged']:.1%}. Mean move toward the model: <b>{c['mean_move_points']:+.2f}</b> probability points. "
            "The chart shows the share among games where the price moved; above 50% would mean the market tends to agree with the model later.</p>"
            f'<img src="{img}" alt="Share of closing-line moves toward the model with 95% range">')


def section_shadows(data, out):
    main_p, sh, res = data["pred"], data["sh"], data["res"]
    h = "<h2>5. Shadow models vs the main model</h2>"
    if sh is None or sh.empty or main_p is None or res is None:
        return h + note("No shadow predictions with results yet.", f"This chart needs {MIN_GAMES} games.")
    frames = {m: sg.joined(main_p[["game_id", "p_home"]].rename(columns={"p_home": "p_main"}), sh, res, m) for m in sg.CHALLENGERS}
    frames = {m: f.assign(y=f["home_win"].astype(int)) for m, f in frames.items()}
    nmax = max(len(f) for f in frames.values())
    if nmax < MIN_GAMES:
        return h + note(f"{nmax} games have a main prediction, a shadow prediction and a result.", f"This chart needs {MIN_GAMES}.")
    dates = main_p.set_index("game_id")["game_date"]
    fig, ax = plt.subplots(1, 3, figsize=(12, 3.8), sharey=True)
    rows = []
    for a, m, col in zip(ax, sg.CHALLENGERS, (GREEN, PURPLE, ORANGE)):
        f = frames[m].assign(game_date=lambda x: x["game_id"].map(dates))
        a.axhline(0, color="k", lw=.8); a.set_title(m); a.grid(alpha=.3); a.set_xlabel("games")
        if len(f) >= MIN_GAMES:
            xs, gp, lo, hi = [], [], [], []
            for d in checkpoint_dates(f):
                sub = f[f["game_date"] <= d]
                gap, l, u = sg.paired_range(sub["y"].to_numpy(), sub["p_main"].to_numpy(), sub["p_home"].to_numpy(), n=BOOT_PLOT)
                xs.append(len(sub)); gp.append(gap); lo.append(l); hi.append(u)
            a.plot(xs, gp, color=col, marker="o", ms=3); a.fill_between(xs, lo, hi, color=col, alpha=.2)
            r = sg.decide(f["y"].to_numpy(), f["p_main"].to_numpy(), f["p_home"].to_numpy())
            rows.append(f"<tr><td>{m}</td><td>{r['games']}</td><td>{r['main_ll']:.5f}</td><td>{r['chal_ll']:.5f}</td>"
                        f"<td>{r['gap']:+.5f}</td><td>{r['low']:+.5f} to {r['high']:+.5f}</td><td>{r['slope']:.3f}</td></tr>")
        else:
            a.text(.5, .5, f"{len(f)} games:\nnot enough yet", ha="center", transform=a.transAxes)
            rows.append(f"<tr><td>{m}</td><td>{len(f)}</td><td colspan=5>not enough games yet</td></tr>")
    ax[0].set_ylabel("main minus challenger log loss\n(above 0 = challenger better)")
    img = save(fig, out, "shadows.png")
    table = ("<table><tr><th>Shadow</th><th>Games</th><th>Main log loss</th><th>Challenger log loss</th><th>Main minus challenger</th>"
             f"<th>{sg.CONF:.2%} range</th><th>Challenger slope</th></tr>{''.join(rows)}</table>")
    return (h + "<p>Each shadow model is a frozen alternative. A challenger could be promoted only at the end of 2027-28, and only if it is better with "
            f"the wide {sg.CONF:.2%} range entirely above 0 and has a slope in 0.8 to 1.2. Shown for information; no decision is made on this page.</p>"
            + table + f'<img src="{img}" alt="Shadow model gaps with ranges">')


def section_monthly(data):
    return sp.monthly_block(data["g"], LIVE)


def section_health(data, live):
    pred, res, mkt = data["pred"], data["res"], data["mkt"]
    rows = []
    rows.append(("Last prediction written", html.escape(et.to_et(pred["made_at_utc"].max())) if pred is not None and len(pred) else "none yet"))
    rows.append(("Games predicted so far", str(0 if pred is None else len(pred))))
    rows.append(("Latest result date", html.escape(str(res["game_date"].max())) if res is not None and len(res) else "none yet"))
    try:
        gp = lg.gaps(Path(live))
        rows.append(("Gaps (finished games with no prediction)", f"{gp['finished_without_prediction']} since {html.escape(str(gp['first_prediction_date']))}"))
        rows.append(("Scheduled games due but not predicted", str(gp["due_today_not_predicted"])))
    except Exception:
        rows.append(("Gaps", "not available yet"))
    rows.append(("Last odds snapshot", html.escape(et.to_et(mkt["snapshot_utc"].max())) if mkt is not None and len(mkt) else "none yet"))
    q = Path(live) / "odds_quota.txt"
    rows.append(("Odds credits", html.escape(" ".join(q.read_text().split())[:120]) if q.exists() else "no low-credit warning on file"))
    return "<h2>Health</h2><table>" + "".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in rows) + "</table>"


def _challenger_frames(data):
    """Each shadow joined to the main model and the result (games with all three). None when there are no shadow rows yet."""
    main_p, sh, res = data["pred"], data["sh"], data["res"]
    if sh is None or sh.empty or main_p is None or res is None:
        return None
    frames = {m: sg.joined(main_p[["game_id", "p_home"]].rename(columns={"p_home": "p_main"}), sh, res, m) for m in sg.CHALLENGERS}
    return {m: f.assign(y=f["home_win"].astype(int)) for m, f in frames.items()}


def section_beat_elo(data, out):
    h = "<h2>5b. Does the main model beat Elo?</h2>"
    frames = _challenger_frames(data)
    n = 0 if frames is None else len(frames["elo"])
    if n < MIN_GAMES:
        return h + note(f"{n} games have a main prediction, an Elo prediction and a result.", f"This bar needs {MIN_GAMES}.")
    f = frames["elo"]
    gap, lo, hi = sg.paired_range(f["y"].to_numpy(), f["p_main"].to_numpy(), f["p_home"].to_numpy())
    beat, b_lo, b_hi = -gap, -hi, -lo          # Elo minus main: above 0 = main model better
    fig, ax = plt.subplots(figsize=(7, 2.4))
    ax.barh(["main vs Elo"], [beat], xerr=[[beat - b_lo], [b_hi - beat]], color=BLUE, capsize=5)
    ax.axvline(0, color="k", lw=.8)
    ax.set_xlabel("Elo log loss minus main log loss (above 0 = main model better)"); ax.grid(alpha=.3)
    img = save(fig, out, "beat_elo.png")
    return (h + f"<p>Main model minus Elo, log loss: <b>{beat:+.5f}</b> (98.33% range {b_lo:+.5f} to {b_hi:+.5f}) on {n} games. "
            "A challenger is only promoted at the end of 2027-28 if its range is entirely on one side of 0 and its slope is in 0.8 to 1.2.</p>"
            f'<img src="{img}" alt="Main model minus Elo log loss with 98.33% range">')


def section_season(data, live, out):
    h = "<h2>6. Season simulator (progress, not a forecast)</h2>"
    s = read(live, "season_sim.csv")
    if s is None or s.empty:
        return h + "<p>The season simulator has not written any rows yet. It runs in the nightly job once it is wired in.</p>"
    day = s["date"].max()
    t = s[s["date"] == day].sort_values("playoff", ascending=False)
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(t["team"].astype(str), t["playoff"] * 100, color=BLUE, label="chance of making the playoffs")
    ax.set_ylabel("% of simulated seasons"); ax.tick_params(axis="x", labelsize=7, rotation=90); ax.legend(fontsize=8); ax.grid(alpha=.3)
    img = save(fig, out, "season_playoffs.png")
    rows = "".join(f"<tr><td>{html.escape(str(r.team))}</td><td>{r.playoff:.1%}</td><td>{r.presidents:.1%}</td><td>{r.lottery_win_pick1:.1%}</td></tr>"
                   for r in t.itertuples())
    return (h + f"<p>As of {html.escape(str(day))}: 100,000 simulated seasons (seed 42) from the frozen model and today's ratings. "
            "Ratings are not updated inside a simulated season, so the ranges are a little too narrow. Information only.</p>"
            "<table><tr><th>Team</th><th>Playoffs</th><th>Presidents' Trophy</th><th>First pick</th></tr>" + rows + "</table>"
            f'<img src="{img}" alt="Chance of making the playoffs by team">')


def section_market(live, out):
    h = "<h2>7. Market study (benchmark only)</h2>"
    if not (Path(live) / "market.csv").exists() or not (Path(live) / "predictions.csv").exists():
        return h + "<p>No market or prediction rows yet. The study starts once the odds recording has written its first rows.</p>"
    s = ms.study(live)
    parts = []
    c = s["clv"]
    if c:
        parts.append(f"<p><b>Closing line value (headline):</b> from the morning price to the close, the market moved toward the model in "
                     f"{c['toward']:.1%} of games, away in {c['away']:.1%}, unchanged in {c['unchanged']:.1%}. "
                     f"Mean move toward the model: {c['mean_move_points']:+.2f} points.</p>")
    else:
        parts.append(note("Closing line value needs two graded games with prices.", ""))
    mv = s["moves"]
    if mv.get("games"):
        parts.append(f"<p><b>Line moves:</b> {mv['games']} games have two or more snapshots. Mean absolute move {mv['mean_abs']:.3f}, "
                     f"90th percentile {mv['p90_abs']:.3f}; {mv['share_ge_steam']:.1%} of games moved at least 0.03.</p>")
    else:
        parts.append("<p><b>Line moves:</b> no game has two snapshots yet.</p>")
    st = s["steam"]
    txt = (f"{st['steam_moves']} moves of at least 0.03 between two snapshots in a row, in {st['games_with_steam']} games "
           f"(out of {st['pairs']} snapshot pairs).")
    if "toward_model_share" in st:
        txt += f" Toward the model in {st['toward_model_share']:.1%} of {st['with_model']} moves."
    parts.append(f"<p><b>Steam:</b> {txt}</p>")
    mg_ = s["margin"]
    if mg_.get("rows"):
        parts.append(f"<p><b>Bookmaker margin:</b> median {mg_['median']:.2%} (middle half {mg_['p25']:.2%} to {mg_['p75']:.2%}).</p>")
    else:
        parts.append("<p><b>Bookmaker margin:</b> not recorded yet.</p>")
    r = s["ratings"]
    if r.get("enough"):
        corr = f" Rank correlation with the model: {r['rank_corr_with_model']:.2f}." if "rank_corr_with_model" in r else ""
        parts.append(f"<p><b>Market-implied ratings:</b> fitted on {r['games']} games; home advantage {r['home_advantage_prob']:.1%}.{corr}</p>")
    else:
        parts.append(f"<p><b>Market-implied ratings:</b> need {ms.MIN_BT_GAMES} games; {r['games']} so far.</p>")
    bp = s["best_price"]
    if bp.get("median"):
        parts.append(f"<p><b>Best-price line</b> (same {bp['games']} games, fake money): median price profit "
                     f"{bp['median']['profit']:+.2f} on {bp['median']['bets']} bets; best price profit {bp['best']['profit']:+.2f} on {bp['best']['bets']} bets.</p>")
    else:
        parts.append(f"<p><b>Best-price line:</b> needs two games with best prices; {bp.get('games', 0)} so far.</p>")
    names = {"longshot": ("50 Longshot bias: slope (1 = no bias)", "{:.3f}"),
             "home_underdog": ("51 Home underdog: mean (win minus price)", "{:+.4f}"),
             "leafs_tax": ("52 Leafs tax: mean (win minus price), Toronto's side", "{:+.4f}")}
    rows = []
    for k, (label, f) in names.items():
        b = s["bias"][k]
        if not b["enough"]:
            rows.append(f"<tr><td>{label}</td><td>{b['n']} games: not enough yet</td></tr>")
        else:
            rows.append(f"<tr><td>{label}</td><td>{f.format(b['estimate'])} (98.33% range {f.format(b['low'])} to {f.format(b['high'])}), {b['n']} games</td></tr>")
    parts.append("<p><b>Bias tests (graded once, after 2027-28):</b> progress numbers only, no verdict here. Toronto's test has low power (about 150 games).</p>"
                 "<table><tr><th>Test</th><th>Progress</th></tr>" + "".join(rows) + "</table>")
    return h + "".join(parts)


RISK_CHARTS = ("risk_ruin.png", "risk_fan.png")


def section_risk(out):
    h = "<h2>8. Risk lab (simulated games, not the model)</h2>"
    src = ROOT / "reports"
    have = [n for n in RISK_CHARTS if (src / n).exists()]
    if not have:
        return h + note("The risk lab charts are not in reports/ yet.", "They are made by python src/risk_lab.py.")
    for n in have:
        shutil.copy(src / n, out / n)
    imgs = "".join(f'<img src="{n}" alt="Risk lab chart">' for n in have)
    return (h + "<p>SIMULATED games only. These charts show how fast each sizing rule loses when the market is better than the model, "
            "using a flat 1% stake, quarter Kelly, capped Kelly and full Kelly. They are not a plan to win. "
            f"They come from the committed run in reports/ and do not change with live results. "
            f'<a href="{REPO}/blob/main/reports/risk_lab.md">Full table</a>.</p>' + imgs)


RULES = [
    ("D51: pass line (game model)", "On the graded games, the model must (1) have lower log loss than always predicting the home-win rate, with the 95% bootstrap range "
     "(2,000 resamples, seed 42) of the gap entirely above 0, and (2) have a calibration slope between 0.8 and 1.2 inclusive."),
    ("D58: the live test", "Every regular-season game from 2026-12-08 to the end of 2027-28, graded once, pooled. A game counts only if its prediction is in git before its start. "
     "One automatic refit in September 2027 with the same frozen recipe. The April 2027 report is progress, not a grade."),
    ("D68: market benchmark and paper trading", "Betting odds are never model input. They are a benchmark only. Paper trading is fake money: one bet per game at most, "
     "at the morning median price, only when the model's expected return is above 3%, quarter Kelly capped at 2% of the bankroll, starting at 100 units. No raw odds are stored."),
    ("D73: shadow models", "Three frozen challengers: recal, more and elo. A challenger is promoted only at the end of 2027-28, and only if its log loss is lower "
     "with the 98.33% range entirely above 0 and its slope is in 0.8 to 1.2. Nothing is swapped before Version 7."),
    ("D79: the Wave 1 studies", "The season simulator (100,000 seasons, seed 42), the market bias tests and the risk lab are shown as progress. The bias tests are graded once, "
     "at the end of 2027-28, with 98.33% ranges (three tests). The risk lab uses simulated games only."),
]


def section_rules():
    items = "".join(f"<li><b>{html.escape(t)}.</b> {html.escape(d)}</li>" for t, d in RULES)
    return (f"<h2>10. Rules</h2><p>The rules this page follows, copied from the decision log (docs/DECISIONS.md). They were written before any of these numbers were seen.</p>"
            f"<ul>{items}</ul>")


FOOTER = (f'<hr><p class="small">Odds data: The Odds API. Fake money only. No real bets. Betting odds are never model input: they are only a benchmark. '
          f'<a href="{REPO}">Code and data</a> | <a href="{REPORT}">Report</a></p>')
CSS = ("body{font-family:system-ui,sans-serif;max-width:900px;margin:2em auto;padding:0 1em;line-height:1.5;color:#222}"
       "table{border-collapse:collapse;margin:1em 0;font-size:.9em}td,th{border:1px solid #ccc;padding:.3em .6em;text-align:left}"
       "img{max-width:100%;height:auto}.banner{background:#fff4d6;border:1px solid #e0b84c;padding:.7em 1em}"
       ".note{background:#eef2f6;border:1px dashed #889;padding:.8em 1em;margin:1em 0}.small{font-size:.85em;color:#555}"
       ".err{background:#fde8e8;border:1px solid #c0392b;padding:.7em 1em}"
       "@media (max-width:600px){body{margin:1em auto;font-size:16px}h1{font-size:1.4em}table{display:block;overflow-x:auto;white-space:nowrap}}"
       "@media (prefers-color-scheme:dark){body{background:#15181c;color:#e6e6e6}a{color:#8ab8f0}table,td,th{border-color:#3a414b}"
       ".banner{background:#3b3320;border-color:#8a6d1f}.note{background:#1d232b;border-color:#4d5866}.small{color:#aab}"
       ".err{background:#3d1f1f;border-color:#c0392b}img{background:#fff;border-radius:4px}}")


# ---------- build ----------
def load_all(live: Path) -> dict:
    live = Path(live)
    data = {"pred": read(live, "predictions.csv"), "res": read(live, "results.csv"), "mkt": read(live, "market.csv"),
            "sh": read(live, "shadow_predictions.csv"), "g": pd.DataFrame(), "gm": None}
    if data["pred"] is not None and data["res"] is not None and len(data["pred"]) and (live / "model_2026.json").exists():
        data["g"] = lg.graded(live)
    if data["mkt"] is not None and len(data["mkt"]) and data["pred"] is not None and data["res"] is not None:
        data["gm"] = mg.graded_games(*mg.load(live))
    return data


def guarded(fn, *args):
    try:
        return fn(*args)
    except Exception as e:  # a broken section must not blank the page
        return f'<div class="err"><b>This section could not be built:</b> {html.escape(type(e).__name__)}: {html.escape(str(e))[:200]}</div>'


def build(live: Path = LIVE, out: Path = ROOT / "site") -> Path:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    data = guarded(load_all, live)
    if isinstance(data, str):  # loading itself failed
        body = f"<h1>Hockey game model: live test</h1><p class='banner'><b>PROGRESS ONLY.</b></p>{data}"
    else:
        n = len(data["g"])
        body = "".join([guarded(section_header, data, n), guarded(section_today, data), guarded(section_main, data, out),
                        guarded(section_calibration, data, out), guarded(section_paper, data, out), guarded(section_clv, data, out),
                        guarded(section_shadows, data, out), guarded(section_beat_elo, data, out),
                        guarded(section_season, data, live, out), guarded(section_market, live, out),
                        guarded(section_risk, out), guarded(section_rules), guarded(section_monthly, data),
                        guarded(sp.drift_block, live), guarded(sp.nav_block), guarded(section_health, data, live)])
    built = et.now_et()
    page = (f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>Hockey game model: live test (PROGRESS ONLY)</title><style>{CSS}</style></head><body>{body}"
            f"<p class='small'>Page built {built}.</p><script src='plotly.min.js'></script>{FOOTER}</body></html>")
    (out / "index.html").write_text(page)
    sa.write_all(live, out)          # feed.xml and api/*.json (W2-I1); raises if broken, so the nightly step shows red
    sp.write_all(live, out, css=CSS, footer=FOOTER, game_extra=rp.game_extra_fn(live))   # team, game and Leafs pages with Plotly (W2-I2)
    rp.write_research(live, out, css=CSS, footer=FOOTER)   # Wave 3 research page (W3-I2, D94)
    cp.write(out, css=CSS, footer=FOOTER)                  # case study page (W4-I1, D97)
    return out / "index.html"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "site")
    a = ap.parse_args()
    print("wrote", build(LIVE, a.out))
