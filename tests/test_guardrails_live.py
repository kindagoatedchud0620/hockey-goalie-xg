"""V5 guardrails for the live pipeline (D58, D62). Append-only, made before start, no data tracked, no odds."""
import csv
import re
import subprocess
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
PRED = ROOT / "live" / "predictions.csv"
BANNED = ("odds", "moneyline", "sportsbook")


def _git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def test_predictions_are_append_only_against_last_commit():
    # Rows already committed must be an exact prefix of the current file.
    if not PRED.exists():
        pytest.skip("live/predictions.csv not there yet")
    try:
        old = _git("show", "HEAD:live/predictions.csv")
    except subprocess.CalledProcessError:
        pytest.skip("live/predictions.csv not in the last commit yet")
    assert PRED.read_text().startswith(old), "live/predictions.csv changed a committed row"


def test_every_prediction_made_before_its_start():
    if not PRED.exists():
        pytest.skip("live/predictions.csv not there yet")
    df = pd.read_csv(PRED)
    made = pd.to_datetime(df["made_at_utc"], utc=True)
    start = pd.to_datetime(df["start_utc"], utc=True)
    late = df.loc[made >= start, "game_id"].tolist()
    assert not late, f"predictions made at or after start: {late[:5]}"


def test_nothing_under_data_is_tracked():
    assert _git("ls-files", "data").strip() == "", "files under data/ are tracked in git"


def test_no_odds_in_live_code_or_csv_headers():
    # Quoted strings in live code hold paths, columns and URLs. Headers are the CSV first lines.
    for src in sorted((ROOT / "src").glob("live_*.py")):
        text = src.read_text()
        for q in re.findall(r"""["'][^"'\n]*["']""", text):
            low = q.lower()
            assert not any(b in low for b in BANNED), f"{src.name} mentions a banned word: {q}"
            assert not re.search(r"""^["'](line|line_\w*)["']$""", q), f"{src.name} has a line column: {q}"
            assert not re.search(r"https?://\S*(odds|moneyline|sportsbook)", low), f"{src.name} has a banned URL"
    for csv in sorted((ROOT / "live").glob("*.csv")):
        if csv.name == "market_totals.csv":  # a market file whose total-goals "line" is allowed; exact header checked below (D93)
            continue
        header = csv.read_text().splitlines()[0].lower().split(",")
        for col in header:
            col = col.strip()
            assert not any(b in col for b in BANNED), f"{csv.name} header has {col}"
            assert col != "line" and not col.startswith("line_"), f"{csv.name} header has {col}"


TOTALS = ROOT / "live" / "market_totals.csv"
TOTALS_HEADER = ["game_id", "snapshot_utc", "start_utc", "line", "over_nv_prob", "n_books", "over_med_price", "under_med_price"]


def test_market_totals_header_is_exact():
    # D90 columns, derived only: an exact header means no book name or per-book column can slip in (D69, D93).
    if not TOTALS.exists():
        pytest.skip("live/market_totals.csv not there yet")
    assert TOTALS.read_text().splitlines()[0].split(",") == TOTALS_HEADER


# ---- V6-A4: market guardrails (D68, D69, D70) ----
MARKET = ROOT / "live" / "market.csv"
MARKET_HEADER = ["game_id", "snapshot_utc", "start_utc", "minutes_before_start", "home_nv_prob", "n_books",
                 "home_med_price", "away_med_price", "med_margin", "home_best_price", "away_best_price", "kind"]
LEGACY_HEADER = MARKET_HEADER[:6] + MARKET_HEADER[6:8] + ["kind"]
MODEL_FILES = ["src/live_predict.py", "src/live_update.py", "src/live_shot_model.py"]


def test_market_csv_has_exactly_the_right_columns():
    if not MARKET.exists():
        pytest.skip("live/market.csv not there yet")
    header = MARKET.read_text().splitlines()[0].split(",")
    # Exact header, so no per-book column can slip in. The previous 9-column layout is also allowed until the first run after
    # W1-A2 upgrades the file in place (market_fetch.migrate_market); drop LEGACY_HEADER once live/market.csv has the new one.
    assert header in (MARKET_HEADER, LEGACY_HEADER), f"unexpected market.csv header: {header}"


def test_market_csv_append_only_against_last_commit():
    if not MARKET.exists():
        pytest.skip("live/market.csv not there yet")
    try:
        old = _git("show", "HEAD:live/market.csv")
    except subprocess.CalledProcessError:
        pytest.skip("live/market.csv not in the last commit yet")
    new = MARKET.read_text()
    if new.startswith(old):
        return
    # W1-A2 layout upgrade: new columns may appear. Every committed row must keep its values in the columns it had.
    old_rows, new_rows = list(csv.reader(old.splitlines())), list(csv.reader(new.splitlines()))
    cols = {c: i for i, c in enumerate(new_rows[0])}
    assert all(c in cols for c in old_rows[0]), "live/market.csv lost a column"
    assert len(new_rows) >= len(old_rows), "live/market.csv lost rows"
    for o, n in zip(old_rows[1:], new_rows[1:]):
        assert all(n[cols[c]] == v for c, v in zip(old_rows[0], o)), "live/market.csv changed a committed row"


def test_no_raw_odds_tracked():
    assert _git("ls-files", "odds_raw").strip() == "", "raw odds files are tracked in git"


def test_model_code_never_touches_odds():
    for path in MODEL_FILES:
        text = (ROOT / path).read_text().lower()
        for word in ("market", "odds", "moneyline", "sportsbook"):
            assert word not in text, f"{path} mentions '{word}'"


def test_odds_step_cannot_block_nightly():
    # Text check (no YAML library in the venv): the odds step must carry continue-on-error: true.
    text = (ROOT / ".github" / "workflows" / "nightly.yml").read_text()
    steps = re.split(r"\n\s*- name:", text)
    odds = [s for s in steps if "market_fetch.py" in s]
    assert odds, "nightly.yml has no odds step"
    assert all("continue-on-error: true" in s for s in odds), "odds step can block nightly"


# ---- V6-B2: shadow guardrails (D73) ----
SHADOW = ROOT / "live" / "shadow_predictions.csv"
SHADOW_SRC = sorted((ROOT / "src").glob("shadow_*.py"))
MAIN_PRED = ROOT / "live" / "predictions.csv"
SCHEDULE = ROOT / "live" / "schedule.csv"
# the V5 files, read only. Matches predictions.csv but not shadow_predictions.csv.
V5_NAME = re.compile(r"(?<!shadow_)predictions\.csv|model_2026\.json")
WRITE_WORDS = ("to_csv", "to_parquet", "write_", "os.replace", "os.rename", "unlink", "remove(",
               "mode=", "'w'", '"w"', "'a'", '"a"', "'r+'", '"r+"', "'x'", '"x"')


def test_shadow_predictions_append_only_against_last_commit():
    if not SHADOW.exists():
        pytest.skip("live/shadow_predictions.csv not there yet")
    try:
        old = _git("show", "HEAD:live/shadow_predictions.csv")
    except subprocess.CalledProcessError:
        pytest.skip("live/shadow_predictions.csv not in the last commit yet")
    assert SHADOW.read_text().startswith(old), "live/shadow_predictions.csv changed a committed row"


def test_every_shadow_prediction_made_before_its_start():
    if not SHADOW.exists():
        pytest.skip("live/shadow_predictions.csv not there yet")
    starts = []
    for f in (MAIN_PRED, SCHEDULE):
        if f.exists():
            d = pd.read_csv(f)[["game_id", "start_utc"]]
            starts.append(d)
    assert starts, "no start times to check against"
    start = pd.concat(starts).drop_duplicates("game_id").set_index("game_id")["start_utc"]
    sh = pd.read_csv(SHADOW)
    missing = sh.loc[~sh["game_id"].isin(start.index), "game_id"].tolist()
    assert not missing, f"shadow rows with no known start time: {missing[:5]}"
    made = pd.to_datetime(sh["made_at_utc"], utc=True)
    st = pd.to_datetime(sh["game_id"].map(start), utc=True)
    late = sh.loc[made >= st, "game_id"].tolist()
    assert not late, f"shadow predictions made at or after start: {late[:5]}"


def test_shadow_code_never_writes_v5_files():
    # Filename check: a line that names predictions.csv or model_2026.json may not contain a write call.
    for src in SHADOW_SRC:
        for n, line in enumerate(src.read_text().splitlines(), 1):
            if V5_NAME.search(line):
                bad = [w for w in WRITE_WORDS if w in line]
                assert not bad, f"{src.name}:{n} names a V5 file next to a write call: {bad}"


def test_nightly_shadow_step_is_after_main_and_cannot_block():
    text = (ROOT / ".github" / "workflows" / "nightly.yml").read_text()
    steps = re.split(r"\n\s*- name:", text)
    idx = {k: next(i for i, s in enumerate(steps) if k in s)
           for k in ("src/live_predict.py", "src/shadow_predict.py", "src/market_fetch.py")}
    assert idx["src/live_predict.py"] < idx["src/shadow_predict.py"] < idx["src/market_fetch.py"], \
        "shadow step must run after the main prediction and before the odds step"
    shadow = steps[idx["src/shadow_predict.py"]]
    assert "continue-on-error: true" in shadow, "shadow step can block the nightly job"


# ---- W1-I2: season simulator and OpenTimestamps guardrails (D79 F, J) ----
SEASON = ROOT / "live" / "season_sim.csv"
SEASON_SRC = ROOT / "src" / "season_sim.py"
STAMPS = ROOT / "live" / "stamps"
OTS_HEADER = b"\x00OpenTimestamps\x00\x00Proof\x00\xbf\x89\xe2\xe8\x84\xe8\x92\x94"
SEASON_COLS = ["date", "team", "playoff", "presidents", "division", "lottery_win_pick1"]


def test_season_sim_append_only_against_last_commit():
    if not SEASON.exists():
        pytest.skip("live/season_sim.csv not there yet")
    try:
        old = _git("show", "HEAD:live/season_sim.csv")
    except subprocess.CalledProcessError:
        pytest.skip("live/season_sim.csv not in the last commit yet")
    assert SEASON.read_text().startswith(old), "live/season_sim.csv changed a committed row"


def test_season_sim_one_day_written_once_and_totals_hold():
    if not SEASON.exists():
        pytest.skip("live/season_sim.csv not there yet")
    df = pd.read_csv(SEASON, dtype={"date": str})
    assert list(df.columns) == SEASON_COLS, f"unexpected season_sim.csv columns: {list(df.columns)}"
    assert not df.duplicated(["date", "team"]).any(), "a team appears twice on one day"
    for col in ("playoff", "presidents", "division", "lottery_win_pick1"):
        assert df[col].between(0, 1).all(), f"{col} has a value outside 0 to 1"
    for day, g in df.groupby("date"):
        # Fixed counts in every simulated season, so the chances add up to these (D79 F).
        assert abs(g["playoff"].sum() - 16) < 1e-6, f"{day}: playoff chances do not add to 16"
        assert abs(g["presidents"].sum() - 1) < 1e-6, f"{day}: Presidents' chances do not add to 1"
        assert abs(g["division"].sum() - 4) < 1e-6, f"{day}: division chances do not add to 4"
        assert abs(g["lottery_win_pick1"].sum() - 1) < 1e-6, f"{day}: first-pick chances do not add to 1"


def test_season_sim_code_never_writes_prediction_files():
    for n, line in enumerate(SEASON_SRC.read_text().splitlines(), 1):
        if V5_NAME.search(line):
            bad = [w for w in WRITE_WORDS if w in line]
            assert not bad, f"season_sim.py:{n} names a V5 file next to a write call: {bad}"


def test_stamps_are_real_ots_proofs_named_by_day():
    if not STAMPS.exists():
        pytest.skip("live/stamps is not there yet")
    files = sorted(STAMPS.iterdir())
    assert files, "live/stamps exists but is empty"
    for f in files:
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}\.ots", f.name), f"bad stamp name: {f.name}"
        assert f.read_bytes().startswith(OTS_HEADER), f"{f.name} is not an OpenTimestamps proof"


def test_nightly_season_and_stamp_steps_are_after_shadow_and_cannot_block():
    text = (ROOT / ".github" / "workflows" / "nightly.yml").read_text()
    steps = re.split(r"\n\s*- name:", text)
    idx = {k: next(i for i, s in enumerate(steps) if k in s)
           for k in ("src/shadow_predict.py", "src/season_sim.py", "ots stamp", "src/market_fetch.py", "tests/test_guardrails_live.py")}
    order = [idx[k] for k in ("src/shadow_predict.py", "src/season_sim.py", "ots stamp", "src/market_fetch.py", "tests/test_guardrails_live.py")]
    assert order == sorted(order), "season sim and stamp must run after shadows, before the odds step and the guardrails"
    for k in ("src/season_sim.py", "ots stamp"):
        assert "continue-on-error: true" in steps[idx[k]], f"{k} step can block the nightly job"


# ---- W2-A4: live goalie file guardrails (D84). Goalie id is never a model feature. ----
GOALIES = ROOT / "live" / "goalie_games.csv"
GOALIE_HEADER = ["game_id", "game_date", "season", "team_id", "goalie_id", "shots_against", "goals_against", "xg_against"]
GOALIE_FILE_READERS_FORBIDDEN = ["src/live_predict.py", "src/live_shot_model.py", "src/game_xg_logit.py", "src/v5_fixes.py",
                                 "src/features.py", "src/train_models.py", "src/build_game_xg.py"] + \
                                [f"src/{p.name}" for p in sorted((ROOT / "src").glob("shadow_*.py"))]


def test_goalie_games_has_exactly_the_right_columns():
    if not GOALIES.exists():
        pytest.skip("live/goalie_games.csv not there yet")
    assert GOALIES.read_text().splitlines()[0].split(",") == GOALIE_HEADER


def test_goalie_games_append_only_against_last_commit():
    if not GOALIES.exists():
        pytest.skip("live/goalie_games.csv not there yet")
    try:
        old = _git("show", "HEAD:live/goalie_games.csv")
    except subprocess.CalledProcessError:
        pytest.skip("live/goalie_games.csv not in the last commit yet")
    assert GOALIES.read_text().startswith(old), "live/goalie_games.csv changed a committed row"


def test_goalie_games_numbers_are_sane_when_the_file_exists():
    if not GOALIES.exists():
        pytest.skip("live/goalie_games.csv not there yet")
    df = pd.read_csv(GOALIES)
    assert not df.duplicated(["game_id", "team_id", "goalie_id"]).any(), "a goalie twice in one team-game"
    assert (df["shots_against"] > 0).all() and (df["goals_against"] <= df["shots_against"]).all() and (df["xg_against"] >= 0).all()
    assert df["goalie_id"].between(8_000_000, 9_000_000).all(), "goalie_id does not look like an NHL player id"


def test_no_model_or_prediction_code_reads_the_goalie_file():
    for path in GOALIE_FILE_READERS_FORBIDDEN:
        assert "goalie_games" not in (ROOT / path).read_text(), f"{path} mentions goalie_games"


# ---- W3-I1: guardrails for live/game_goals.csv (W3-A3, D91). Skip until the nightly writes the file. ----
GOALS = ROOT / "live" / "game_goals.csv"
GOAL_HEADER = ["game_id", "period", "seconds_elapsed", "team_id", "home_score", "away_score", "empty_net", "strength"]
# Game seconds where each regulation/overtime period starts and ends (OT is 5 minutes, regular season).
PERIOD_WINDOW = {1: (0, 1200), 2: (1200, 2400), 3: (2400, 3600), 4: (3600, 3900)}
# Models and prediction code must never read the goal file. The writer (live_update) and the table builder (ingame_tables) may.
GOAL_FILE_READERS_FORBIDDEN = ["src/live_predict.py", "src/live_shot_model.py", "src/game_xg_logit.py", "src/v5_fixes.py",
                               "src/features.py", "src/train_models.py", "src/build_game_xg.py", "src/game_elo.py",
                               "src/game_poisson.py", "src/poisson_engine.py", "src/season_sim.py", "src/why_pick.py"] + \
                              [f"src/{p.name}" for p in sorted((ROOT / "src").glob("shadow_*.py"))]


def _team_ids():
    import sys
    sys.path.insert(0, str(ROOT / "src"))
    from market_fetch import TEAM_IDS
    return set(TEAM_IDS.values())


def test_game_goals_has_exactly_the_right_columns():
    if not GOALS.exists():
        pytest.skip("live/game_goals.csv not there yet")
    assert GOALS.read_text().splitlines()[0].split(",") == GOAL_HEADER


def test_game_goals_append_only_against_last_commit():
    if not GOALS.exists():
        pytest.skip("live/game_goals.csv not there yet")
    try:
        old = _git("show", "HEAD:live/game_goals.csv")
    except subprocess.CalledProcessError:
        pytest.skip("live/game_goals.csv not in the last commit yet")
    assert GOALS.read_text().startswith(old), "live/game_goals.csv changed a committed row"


def test_game_goals_numbers_are_sane_when_the_file_exists():
    if not GOALS.exists():
        pytest.skip("live/game_goals.csv not there yet")
    df = pd.read_csv(GOALS, dtype={"game_id": str})
    assert not df.duplicated().any(), "the same goal written twice"
    assert df["game_id"].str.fullmatch(r"\d{10}").all(), "game_id is not a 10-digit NHL id"
    assert df["period"].isin(PERIOD_WINDOW).all(), "period is not 1 to 4 (shootouts are not goals)"
    lo = df["period"].map(lambda p: PERIOD_WINDOW[p][0])
    hi = df["period"].map(lambda p: PERIOD_WINDOW[p][1])
    assert df["seconds_elapsed"].between(0, 3900).all() and ((df["seconds_elapsed"] >= lo) & (df["seconds_elapsed"] <= hi)).all(), \
        "seconds_elapsed is outside its period"
    assert df["team_id"].isin(_team_ids()).all(), "team_id is not one of the 32 NHL teams"
    assert (df["home_score"] >= 0).all() and (df["away_score"] >= 0).all()
    assert df["empty_net"].isin([0, 1]).all()
    assert df["strength"].str.fullmatch(r"\d+v\d+").all(), "strength is not like 5v5"
    for gid, d in df.groupby("game_id"):   # each goal adds exactly one to the total, scores after the goal
        assert sorted(d["home_score"] + d["away_score"]) == list(range(1, len(d) + 1)), f"score steps do not add up in {gid}"


def test_goal_file_agrees_with_the_results_and_the_shot_file_when_both_exist():
    # A dropped goal would pass the score-step check (it leaves a valid sequence), so check it against two other live files.
    shots, res = ROOT / "live" / "game_shots.csv", ROOT / "live" / "results.csv"
    if not (GOALS.exists() and shots.exists() and res.exists()):
        pytest.skip("needs live/game_goals.csv, game_shots.csv and results.csv")
    g = pd.read_csv(GOALS, dtype={"game_id": str})
    s = pd.read_csv(shots, dtype={"game_id": str})
    r = pd.read_csv(res, dtype={"game_id": str})
    cur = r[(r["end_type"] != "SO") & r["game_id"].isin(set(s["game_id"]))]     # current-season regular-time games
    assert cur["game_id"].isin(set(g["game_id"])).all(), "a regular-time game has no goal rows"
    last = g.sort_values(["game_id", "period", "seconds_elapsed"], kind="stable").groupby("game_id").tail(1).set_index("game_id")
    m = cur.set_index("game_id").join(last[["home_score", "away_score"]], how="inner")
    assert ((m["home_score"] > m["away_score"]) == m["home_win"].astype(bool)).all(), "last goal's winner differs from home_win"
    have = g.groupby(["game_id", "team_id"]).size()
    need = s.groupby(["game_id", "team_id"])["goals"].sum()
    j = pd.concat([have.rename("goal_rows"), need.rename("shot_goals")], axis=1).fillna(0)
    assert (j["goal_rows"] >= j["shot_goals"]).all(), "a team has fewer goal rows than goals in the shot file"


def test_no_model_or_prediction_code_reads_the_goal_file():
    for path in GOAL_FILE_READERS_FORBIDDEN:
        assert "game_goals" not in (ROOT / path).read_text(), f"{path} mentions game_goals"


# ---- W3-I3: guardrails for live/engine_predictions.csv (W3-B6, D95). Skip until the nightly writes the file. ----
ENGINE_PRED = ROOT / "live" / "engine_predictions.csv"
ENGINE_HEADER = ["game_id", "made_at_utc", "lambda_home", "lambda_away", "p_home", "p_ot"]
ENGINE_RECORDER = ROOT / "src" / "engine_predict.py"


def test_engine_predictions_has_exactly_the_right_columns():
    if not ENGINE_PRED.exists():
        pytest.skip("live/engine_predictions.csv not there yet")
    assert ENGINE_PRED.read_text().splitlines()[0].split(",") == ENGINE_HEADER


def test_engine_predictions_append_only_against_last_commit():
    if not ENGINE_PRED.exists():
        pytest.skip("live/engine_predictions.csv not there yet")
    try:
        old = _git("show", "HEAD:live/engine_predictions.csv")
    except subprocess.CalledProcessError:
        pytest.skip("live/engine_predictions.csv not in the last commit yet")
    assert ENGINE_PRED.read_text().startswith(old), "live/engine_predictions.csv changed a committed row"


def test_engine_predictions_made_before_each_puck_drop_and_one_row_per_game():
    if not ENGINE_PRED.exists():
        pytest.skip("live/engine_predictions.csv not there yet")
    df = pd.read_csv(ENGINE_PRED, dtype={"game_id": str})
    assert not df["game_id"].duplicated().any(), "a game has two engine rows"
    # schedule.csv only holds upcoming games, so past rows take their start from predictions.csv (D96).
    frames = [pd.read_csv(ROOT / "live" / f, dtype={"game_id": str})[["game_id", "start_utc"]] for f in ("predictions.csv", "schedule.csv")]
    start = pd.concat(frames).drop_duplicates("game_id").set_index("game_id")["start_utc"]
    assert df["game_id"].isin(start.index).all(), "an engine row has no known start time"
    made = pd.to_datetime(df["made_at_utc"], utc=True)
    st = pd.to_datetime(df["game_id"].map(start), utc=True)
    assert (made < st).all(), "an engine prediction was made at or after puck drop"


def test_engine_predictions_numbers_are_sane():
    if not ENGINE_PRED.exists():
        pytest.skip("live/engine_predictions.csv not there yet")
    df = pd.read_csv(ENGINE_PRED, dtype={"game_id": str})
    assert df["game_id"].str.fullmatch(r"\d{10}").all(), "game_id is not a 10-digit NHL id"
    assert df["lambda_home"].between(0.2, 10).all() and df["lambda_away"].between(0.2, 10).all(), "a goal rate is out of range"
    assert df["p_home"].between(0, 1).all() and df["p_ot"].between(0, 1).all(), "a probability is out of range"


def test_engine_recorder_never_names_a_market_file_or_a_price():
    text = ENGINE_RECORDER.read_text().lower()
    for word in ("market", "odds", "med_price", "n_books", "over_nv", "moneyline"):
        assert word not in text, f"engine_predict.py names {word!r}"


def test_no_model_or_prediction_code_reads_the_engine_file():
    for path in GOAL_FILE_READERS_FORBIDDEN:
        assert "engine_predictions" not in (ROOT / path).read_text(), f"{path} mentions engine_predictions"


def test_nightly_engine_step_is_after_shadow_before_odds_and_cannot_block():
    text = (ROOT / ".github" / "workflows" / "nightly.yml").read_text()
    steps = re.split(r"\n\s*- name:", text)
    idx = {k: next(i for i, s in enumerate(steps) if k in s)
           for k in ("src/shadow_predict.py", "src/engine_predict.py", "src/market_fetch.py")}
    assert idx["src/shadow_predict.py"] < idx["src/engine_predict.py"] < idx["src/market_fetch.py"], \
        "engine step must run after the shadows and before the odds step"
    assert "continue-on-error: true" in steps[idx["src/engine_predict.py"]], "engine step can block the nightly job"
