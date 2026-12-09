"""W2-I2 (D82 L76-79, K67-68): team pages, game pages, the Leafs page, the monthly calibration chart and banner, and the drift panel.

  python src/site_pages.py [--out site]      (also called by dashboard.build)

Writes into site/ only (teams/, games/, leafs.html, plotly.min.js). Reads live/ only. Plotly charts use a local copy of
plotly.min.js (no CDN, no outside scripts). Every chart shows its range or a "not enough games yet" state. PROGRESS ONLY:
no pass or fail is shown here before the end of 2027-28. No prices: the market is shown only as the no-vig probability (D69, D82).
"""
import argparse
import html
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from plotly.offline import get_plotlyjs

sys.path.insert(0, str(Path(__file__).resolve().parent))
import live_grade as lg  # noqa: E402
import market_study as ms  # noqa: E402
import shadow_grade as sg  # noqa: E402
import eastern as et  # noqa: E402
import goalie_live as gl  # noqa: E402
import why_pick as wp  # noqa: E402
from market_fetch import TEAM_IDS  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LIVE = ROOT / "live"
MIN_GAMES = 30
LEAFS = 10
BLUE, GREY, RED, GREEN, ORANGE = "#1f6fb4", "#777777", "#c0392b", "#2e8b57", "#d9822b"
PROGRESS = "PROGRESS ONLY. Nothing here is a pass or a fail before the end of 2027-28."


# ---------- helpers ----------
def _read(live: Path, name: str):
    p = Path(live) / name
    return pd.read_csv(p, dtype={"game_id": str}) if p.exists() else None


def teams() -> list[tuple[int, str, str]]:
    """One entry per team id (32). Utah appears under two names in TEAM_IDS; the first one listed is used."""
    seen = {}
    for name, tid in TEAM_IDS.items():
        seen.setdefault(int(tid), name.title())
    return [(tid, name, name.lower().replace(" ", "-")) for tid, name in sorted(seen.items(), key=lambda x: x[1])]


# NHL team abbreviations, to join season_sim.csv (which uses abbreviations) to team ids. Tested against the simulator's own set.
ABBR = {1: "NJD", 2: "NYI", 3: "NYR", 4: "PHI", 5: "PIT", 6: "BOS", 7: "BUF", 8: "MTL", 9: "OTT", 10: "TOR", 12: "CAR", 13: "FLA",
        14: "TBL", 15: "WSH", 16: "CHI", 17: "DET", 18: "NSH", 19: "STL", 20: "CGY", 21: "COL", 22: "EDM", 23: "VAN", 24: "ANA",
        25: "DAL", 26: "LAK", 28: "SJS", 29: "CBJ", 30: "MIN", 52: "WPG", 54: "VGK", 55: "SEA", 68: "UTA"}
NAMES = {tid: name for tid, name, _ in teams()}
SLUG = {tid: slug for tid, _, slug in teams()}


def team_name(tid) -> str:
    return NAMES.get(int(tid), f"team {int(tid)}")


def plot_div(fig) -> str:
    return fig.to_html(full_html=False, include_plotlyjs=False, config={"displayModeBar": False, "responsive": True})


def note(text: str) -> str:
    return f'<div class="note"><b>Not enough games yet.</b> {html.escape(text)}</div>'


def shell(title: str, body: str, depth: int, css: str, footer: str) -> str:
    up = "../" * depth
    return (f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{html.escape(title)} (PROGRESS ONLY)</title><style>{css}</style></head><body>"
            f"<p class='small'><a href='{up}index.html'>Home</a> | <a href='{up}leafs.html'>Leafs</a> | "
            f"<a href='{up}research.html'>Research</a> | <a href='{up}case_study.html'>Case study</a> | <a href='{up}feed.xml'>Feed</a> | <a href='{up}api/predictions.json'>API</a></p>"
            f"<h1>{html.escape(title)}</h1><p class='banner'><b>{PROGRESS}</b></p>{body}"
            f"<script src='{up}plotly.min.js'></script>{footer}</body></html>")


# ---------- charts ----------
def monthly_block(g: pd.DataFrame, live: Path) -> str:
    """The monthly calibration chart and the banner (D82 K67, K68). Information only: nothing here retrains."""
    h = "<h2>Calibration by month</h2>"
    if g is None or g.empty:
        return h + note("No graded games yet.")
    m = lg.monthly_calibration(g)
    ok = m[m["enough"]]
    if ok.empty:
        return h + note(f"No month has {MIN_GAMES} graded games yet.")
    out = [s for s in ok.itertuples() if s.outside_band]
    banner = ""
    if out:
        months = ", ".join(s.month for s in out)
        banner = (f"<p class='banner'><b>Calibration watch:</b> the slope is outside 0.8 to 1.2 in {len(out)} month(s): {html.escape(months)}. "
                  "Information only: nothing is retrained or changed.</p>")
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=ok["month"], y=ok["slope"], mode="markers", marker=dict(size=9, color=BLUE), name="slope",
                             error_y=dict(type="data", symmetric=False, array=ok["slope_high"] - ok["slope"],
                                          arrayminus=ok["slope"] - ok["slope_low"])))
    fig.add_hline(y=1, line=dict(color=GREY, width=1))
    fig.add_hrect(y0=0.8, y1=1.2, fillcolor=GREEN, opacity=0.08, line_width=0)
    fig.update_layout(height=340, margin=dict(l=40, r=10, t=10, b=40), yaxis_title="calibration slope (1 = honest)",
                      showlegend=False)
    return h + banner + "<p>Each dot is one month's slope, with its 95% range. The green band is 0.8 to 1.2.</p>" + plot_div(fig)


def drift_block(live=LIVE) -> str:
    """The drift panel (W2-I3, D82 K69): drift_flags() in words. Information only; no retrain, no pass or fail."""
    import drift_flags as dfl  # noqa: E402  (imported here so the page builds even if the watchdog breaks)
    r = dfl.drift_flags(live)
    h = "<h2>Drift watch</h2>"
    if r["status"] == "no data yet":
        return h + f"<p>No data yet. {html.escape(r['note'])}</p>"
    banner = ""
    if r["status"] == "watch":
        names = [v["label"] for v in r["metrics"].values() if v["watch"]]
        banner = (f"<p class='banner'><b>Drift watch:</b> {html.escape(', '.join(names))}. Look at the data feed or the league's play. "
                  "Information only: nothing is retrained or changed.</p>")
    rows = []
    for v in r["metrics"].values():
        if not v["counted_days"]:
            rows.append(f"<tr><td>{html.escape(v['label'])}</td><td>{v['range'][0]:.4f} to {v['range'][1]:.4f}</td>"
                        "<td colspan=4>no counted day yet</td></tr>")
            continue
        rows.append(f"<tr><td>{html.escape(v['label'])}</td><td>{v['range'][0]:.4f} to {v['range'][1]:.4f}</td>"
                    f"<td>{v['latest_value']:.4f} ({html.escape(str(v['latest_date']))})</td>"
                    f"<td>{v['days_outside']} of {v['counted_days']}</td>"
                    f"<td>{v['last_days_outside_same_side']} of last {v['last_days_counted']}</td>"
                    f"<td>{'WATCH' if v['watch'] else 'no'}</td></tr>")
    table = ("<table><tr><th>Number</th><th>Normal range (1st to 99th)</th><th>Latest</th><th>Days outside</th>"
             "<th>Recent days on one side</th><th>Watch</th></tr>" + "".join(rows) + "</table>")
    return (h + banner + f"<p>{html.escape(r['note'])}</p>" + table
            + "<p class='small'>A single day outside its range happens about 2 times in 100. Warm-up and light days are not judged.</p>")


def nav_block() -> str:
    links = " | ".join(f"<a href='teams/{SLUG[t]}.html'>{html.escape(n)}</a>" for t, n, _ in teams())
    return f"<h2>Teams</h2><p class='small'>{links}</p><p><a href='leafs.html'>Leafs page</a> · <a href='research.html'>Research (Wave 3)</a></p>"


# ---------- per-game and per-team data ----------
def _frames(live: Path):
    pred = _read(live, "predictions.csv")
    res = _read(live, "results.csv")
    mkt = _read(live, "market.csv")
    sh = _read(live, "shadow_predictions.csv")
    sea = _read(live, "season_sim.csv")
    hist = _read(live, "game_xg.csv")
    if pred is not None and res is not None:
        res = res[["game_id", "home_win"]]
    return pred, res, mkt, sh, sea, hist


def _result(res, gid):
    if res is None:
        return "not played yet"
    r = res[res["game_id"] == gid]
    if r.empty:
        return "not played yet"
    return "home won" if bool(r.iloc[0]["home_win"]) else "away won"


def game_page(row, res, mkt, sh, hist, pred, css, footer, out: Path, extra_html: str = ""):
    gid = row["game_id"]
    rows_html = []
    try:
        if hist is None:
            raise FileNotFoundError("live/game_xg.csv is not there yet")
        s = wp.why_pick(gid, pred=pred, hist=hist)
        split = (f"<table><tr><th>Part</th><th>Logit</th></tr>"
                 f"<tr><td>Home-ice intercept</td><td>{s['intercept']:+.3f}</td></tr>"
                 f"<tr><td>Home team's rating</td><td>{s['home_rating']:+.3f}</td></tr>"
                 f"<tr><td>Away team's rating</td><td>{s['away_rating']:+.3f}</td></tr>"
                 f"<tr><td><b>Sum (logit of the home chance)</b></td><td><b>{s['logit']:+.3f}</b></td></tr></table>")
        why = f"<h2>Why this pick</h2><p>{html.escape(s['text'])}</p>{split}"
    except Exception as e:  # a game that cannot be split says why, and the rest of its page still builds
        why = f"<h2>Why this pick</h2><p>Not available for this game: {html.escape(type(e).__name__)}: {html.escape(str(e))[:160]}</p>"
    shadows = ""
    if sh is not None:
        for m in sg.CHALLENGERS:
            v = sh[(sh["game_id"] == gid) & (sh["model"] == m)]["p_home"]
            rows_html.append(f"<tr><td>{m}</td><td>{float(v.iloc[0]):.1%}</td></tr>" if len(v) else f"<tr><td>{m}</td><td>-</td></tr>")
        shadows = "<h2>Shadow models (home chance)</h2><table>" + "".join(rows_html) + "</table>"
    mk = mkt[mkt["game_id"] == gid].sort_values("snapshot_utc") if mkt is not None else None
    market = (f"<p>Market, no-vig home probability (latest snapshot): {mk.iloc[-1]['home_nv_prob']:.1%}.</p>"
              if mk is not None and len(mk) else "<p>Market: no snapshot for this game yet.</p>")
    home, away = int(row["home_id"]), int(row["away_id"])
    body = (f"<p>{html.escape(team_name(away))} at <a href='../teams/{SLUG.get(home, '')}.html'>{html.escape(team_name(home))}</a>. "
            f"Start {html.escape(et.to_et(row['start_utc']))}. Date {html.escape(str(row['game_date']))}.</p>"
            f"<p>Model home-win chance <b>{float(row['p_home']):.1%}</b>, made {html.escape(et.to_et(row['made_at_utc']))}, "
            f"model {html.escape(str(row['model_version']))}. Result: {_result(res, gid)}.</p>"
            f"{why}{shadows}<h2>Market</h2>{market}{extra_html}")
    title = f"{team_name(away)} at {team_name(home)} ({row['game_date']})"
    (out / "games" / f"{gid}.html").write_text(shell(title, body, 1, css, footer))


def team_page(tid, pred, res, sea, title=None):
    """Returns (title, body). The caller writes the page."""
    tid = int(tid)
    h = pred[(pred["home_id"] == tid) | (pred["away_id"] == tid)].sort_values(["game_date", "start_utc"]) if pred is not None else pd.DataFrame()
    odds = ""
    if sea is not None and not sea.empty:
        day = sea["date"].max()
        r = sea[(sea["date"] == day) & (sea["team"] == ABBR.get(tid, ""))]
        if len(r):
            r = r.iloc[0]
            odds = (f"<h2>Season odds</h2><p>As of {html.escape(str(day))}: playoffs <b>{r['playoff']:.1%}</b>, Presidents' Trophy "
                    f"<b>{r['presidents']:.1%}</b>, first pick <b>{r['lottery_win_pick1']:.1%}</b>. Simulated, information only.</p>")
    if not odds:
        odds = "<h2>Season odds</h2><p>Not in the season simulator yet.</p>"
    rows = []
    for r in h.itertuples():
        mine_home = r.home_id == tid
        chance = float(r.p_home) if mine_home else 1 - float(r.p_home)
        opp = r.away_id if mine_home else r.home_id
        rows.append(f"<tr><td>{html.escape(str(r.game_date))}</td><td>{'home' if mine_home else 'away'}</td>"
                    f"<td>{html.escape(team_name(opp))}</td><td>{chance:.1%}</td><td>{_result(res, r.game_id)}</td>"
                    f"<td><a href='../games/{r.game_id}.html'>game</a></td></tr>")
    table = ("<h2>Games</h2><table><tr><th>Date</th><th>Venue</th><th>Opponent</th><th>Model chance to win</th><th>Result</th><th></th></tr>"
             + "".join(rows) + "</table>") if rows else "<h2>Games</h2><p>No predicted games yet.</p>"
    chart = "<h2>Chart</h2>" + note("No predicted games yet.")
    if res is not None and len(h):
        g = h.merge(res, on="game_id", how="inner")
        if len(g) >= MIN_GAMES:
            mine = g["home_id"] == tid
            won = (g["home_win"].astype(bool) == mine).astype(int)
            chance = g["p_home"].where(mine, 1 - g["p_home"])
            fig = go.Figure(go.Scatter(x=list(range(1, len(g) + 1)), y=chance, mode="markers",
                                       marker=dict(color=[GREEN if w else RED for w in won], size=7),
                                       text=g["game_date"]))
            fig.add_hline(y=0.5, line=dict(color=GREY, width=1))
            fig.update_layout(height=320, margin=dict(l=40, r=10, t=10, b=40), xaxis_title="graded game",
                              yaxis_title="model chance to win (green = won)", showlegend=False)
            chart = "<h2>Chart</h2><p>Each dot is one graded game: the model's chance to win, green if the team won.</p>" + plot_div(fig)
        else:
            chart = "<h2>Chart</h2>" + note(f"{len(g)} graded games so far for this team; this chart needs {MIN_GAMES}.")
    return (title or team_name(tid)), odds + table + chart


def leafs_block(live: Path) -> str:
    """Leafs-only extras (D82 L79): the Leafs-tax progress from the market study, and the goalie-form status."""
    try:
        s = ms.study(live)
        b = s["bias"]["leafs_tax"]
        if b["enough"]:
            tax = f"Leafs tax (progress, graded once after 2027-28): mean (win minus the market's no-vig probability) {b['estimate']:+.4f}, 98.33% range {b['low']:+.4f} to {b['high']:+.4f}, {b['n']} games."
        else:
            tax = f"Leafs tax: not enough games yet ({b['n']} Toronto games with a closing no-vig probability; the test needs {ms.MIN_GAMES})."
    except Exception as e:
        tax = f"Leafs tax: not available ({type(e).__name__})."
    return f"<h2>Leafs tax</h2><p>{html.escape(tax)}</p>" + goalie_block(live)


def goalie_block(live: Path) -> str:
    """Toronto goalies this season: goals saved above expected, shrunk as in the goalie evaluator (W2-I4, D84). Information only."""
    h = "<h2>Goalie form (live season)</h2>"
    rows = gl.load(live)
    if rows is None:
        return h + "<p>No goalie file yet. The nightly run writes live/goalie_games.csv; until then no goalie is shown.</p>"
    t = gl.goalie_table(rows)
    if t.empty:
        return h + "<p>No Toronto goalie has faced a shot in the live file yet.</p>"
    t = t.assign(name=t["goalie_id"].map(gl.goalie_name))
    trs = []
    for r in t.itertuples():
        rank = "ranked" if r.ranked else f"not ranked yet (under {gl.MIN_SHOTS} shots)"
        trs.append(f"<tr><td>{html.escape(r.name)}</td><td>{int(r.shots_against)}</td>"
                   f"<td>{r.gsax_shrunk:+.1f}</td><td>{r.interval_low:+.1f} to {r.interval_high:+.1f}</td>"
                   f"<td>{r.above_avg:+.1f}</td><td>{rank}</td></tr>")
    table = ("<table><tr><th>Goalie</th><th>Shots</th><th>Goals saved above expected (shrunk)</th><th>95% range</th>"
             "<th>Above the average goalie</th><th>Rank</th></tr>" + "".join(trs) + "</table>")
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=t["above_avg"], y=t["name"], mode="markers", marker=dict(size=10, color=BLUE),
                             error_x=dict(type="data", symmetric=False, array=t["interval_high"] - t["gsax_shrunk"],
                                          arrayminus=t["gsax_shrunk"] - t["interval_low"])))
    fig.add_vline(x=0, line=dict(color=GREY, width=1))
    fig.update_layout(height=120 + 60 * len(t), margin=dict(l=10, r=10, t=10, b=40), xaxis_title="goals above the average goalie on the same workload",
                      showlegend=False)
    return (h + "<p>Goals saved above expected in the live season. Shrunk toward the league's average goalie, as in the goalie table, "
            "so early-season numbers stay near average. Information only.</p>" + table + plot_div(fig))


def write_all(live=LIVE, out=ROOT / "site", css="", footer="", game_extra=None) -> dict:
    """Writes every team page, every game page, the Leafs page and plotly.min.js. Returns counts."""
    live, out = Path(live), Path(out)
    (out / "teams").mkdir(parents=True, exist_ok=True)
    (out / "games").mkdir(parents=True, exist_ok=True)
    (out / "plotly.min.js").write_text(get_plotlyjs())
    pred, res, mkt, sh, sea, hist = _frames(live)
    if pred is None:
        pred = pd.DataFrame(columns=["game_id", "game_date", "start_utc", "home_id", "away_id", "p_home", "made_at_utc", "model_version"])
    for tid, name, slug in teams():
        title, body = team_page(tid, pred, res, sea, title=name)
        (out / "teams" / f"{slug}.html").write_text(shell(title, body, 1, css, footer))
    games = 0
    for row in pred.itertuples(index=False):
        extra = game_extra(row._asdict()) if game_extra else ""   # W3-I2: post-game chart (research_pages)
        game_page(row._asdict(), res, mkt, sh, hist, pred, css, footer, out, extra)
        games += 1
    title, body = team_page(LEAFS, pred, res, sea, title="Toronto Maple Leafs")
    (out / "leafs.html").write_text(shell(title, body + f"<h2>Leafs</h2>{leafs_block(live)}", 0, css, footer))
    return {"teams": len(teams()), "games": games}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "site")
    a = ap.parse_args()
    print(write_all(LIVE, a.out))
