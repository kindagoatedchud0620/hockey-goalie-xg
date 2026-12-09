# INTERN status (Haiku)

## DONE
- I1: .gitignore checked. Has `.venv/`, `data/`, `__pycache__/` (plus `*.pyc`, `.pytest_cache/`). Status file made. (Manager has ticked it.)
- I2: README.md skeleton written: title, goal, folder layout, setup, results placeholders, limits placeholder. Added `.DS_Store` to .gitignore (user asked). Commit 54d8792. Manager has NOT ticked I2 yet; waiting for review.
- I3: tests/test_guardrails.py written. 8 tests. Run with `.venv/bin/python -m pytest tests/test_guardrails.py -q`: **8 passed**. Uses only code constants (src/features.py, src/split.py) and the fake fixture. No real data opened. Checks:
  - goalie_id not in FEATURES, and in FORBIDDEN
  - no id-style columns in the feature matrix
  - is_goal, goals, shot_id not in FEATURES
  - no xG or MoneyPuck columns in FEATURES
  - HELD_OUT == 2025, and 2025 not in validation train/calib/test
  - no season in two slices (validation and final recipes)
  - slices run forward in time

## DONE (V6-C2): sim study known-answer tests
- `tests/test_sim_study.py` (3 tests, fake spread only, no real data read). Uses B's real functions: `simulate_power`, `q_fixed`, `q_noise`, `zero_edge_sigma`, and `SEED`.
  1. Perfect model: mean slope over 500 sims within 0.05 of 1. Actual: **0.9953**. PASS.
  2. Zero-edge model (noise sized to zero expected edge): D51.1 pass rate in 1% to 5% over 1,000 sims. Actual: **0.024**, theory about 2.5%. PASS.
  3. Same seed gives identical numbers (slope, D51.1, D51.2 arrays). PASS.
- Added test 4 (user chose the simulated perfect model): honest model slope at the full real game count (n=2,624), 1,000 sims, median within 0.02 of 1. Actual: median **1.0028**, mean 1.0039. PASS.
- Result: 4 passed in about 2.7 s (under the 30 s limit). Command: `.venv/bin/python -m pytest tests/test_sim_study.py -v`.
- Fake pool is mean 0.5648 and logit spread 0.37 (same shape as B's real spread). Test 2 uses noise sigma 0.37 from `zero_edge_sigma` on that pool.

## DONE (V6-A4): market guardrails (in tests/test_guardrails_live.py)
- A's part 2 is committed (not pushed), so these checks were written after A's part.
- Added 5 tests:
  1. `live/market.csv` header is exactly the 9 columns (game_id, snapshot_utc, start_utc, minutes_before_start, home_nv_prob, n_books, home_med_price, away_med_price, kind). No per-book columns. SKIPS until the file exists.
  2. `live/market.csv` is append-only vs the last commit (prefix check). SKIPS until the file is committed.
  3. `git ls-files odds_raw` is empty. PASS.
  4. `src/live_predict.py`, `src/live_update.py`, `src/live_shot_model.py` never contain "market", "odds", "moneyline" or "sportsbook". PASS (no mentions today).
  5. The odds step in `nightly.yml` has `continue-on-error: true` (text check; no YAML library in the venv). PASS. Item 5 is from the Manager's V6-A4 list.
- Result: 7 passed, 2 skipped (`.venv/bin/python -m pytest tests/test_guardrails_live.py -v`). Skips are tests 1 and 2.

## DONE (V6-B2): nightly shadow step and shadow guardrails (NOT PUSHED)
- Nightly (`.github/workflows/nightly.yml`): new step `python src/shadow_predict.py` with `continue-on-error: true`. Order is now: live_update, live_predict, shadow_predict, market morning (continue-on-error), guardrails, commit and push. Checked: the YAML parses, and a test checks the order and the flag.
- Shadow guardrails added to `tests/test_guardrails_live.py` (4 tests):
  1. `live/shadow_predictions.csv`: committed rows are an exact prefix of the current file (skips until committed).
  2. Every shadow `made_at_utc` is before its game's `start_utc` (start times from predictions.csv and schedule.csv). Skips until the file exists.
  3. No file in `src/shadow_*.py` has a write call on a line that names predictions.csv (not shadow_predictions.csv) or model_2026.json. This is a line-level check; it cannot see a write made through a variable.
  4. Nightly order and non-blocking flag for the shadow step.
- **Run against real files (D72 lesson):** the real repo has no `live/shadow_predictions.csv` yet, so tests 1 and 2 skip there. To test for real, I ran `src/shadow_predict.py --today 2026-12-08` in a scratch copy (not in the repo): 30 rows written (10 games x 3 models), and a rerun is the same script. Then I committed that scratch file and ran all of `tests/test_guardrails_live.py` in the copy: **13 passed, 0 skipped**.
- Negative check: I changed one committed row in the scratch copy. Test 1 failed, as it should. Then I restored the copy.
- Real repo: `.venv/bin/python -m pytest tests/test_guardrails_live.py -v` gives 11 passed, 2 skipped (tests 1 and 2, the shadow file).

**Flag for Manager:** the nightly guardrail step has no `continue-on-error`, and it runs before the commit. So if a shadow guardrail fails on real data, the job stops before it pushes the main `live/predictions.csv`. A shadow problem could then block the main predictions. Decide whether the guardrail step should cover only the main files, or whether shadow checks should run in their own step with `continue-on-error: true`.
- Not pushed. Waiting for Manager review.

## DONE (D-I1): Pages build and deploy in nightly, dashboard build tests (NOT PUSHED)
- Checked the Pages actions in the official GitHub docs (Context7, `/websites/github_en_pages`): `actions/upload-pages-artifact@v4` and `actions/deploy-pages@v4`. Deploy needs `pages: write` and `id-token: write` and the `github-pages` environment. Used exactly those.
- `nightly.yml`: top-level permissions now include `pages: write` and `id-token: write`. The job has `environment: github-pages`. After "Commit and push live/ only", three steps, all `continue-on-error: true`: build (`python src/dashboard.py --out site`), upload-pages-artifact (path `site`), deploy-pages. Parsed with PyYAML: all three flagged.
- Note: I did NOT add `actions/configure-pages`. The Manager's spec did not list it. It is optional in the docs. Say if you want it.
- Note: `site/` is in .gitignore (checked).
- `tests/test_dashboard.py` (3 tests), temp folders only, the real `live/` is only copied:
  1. Empty `live/`: builds, `index.html` has PROGRESS ONLY.
  2. One day of the real `live/` (first game day only): builds, PROGRESS ONLY.
  3. Fake 200 games (synthetic predictions, results, market and shadow rows, real model files): builds, PROGRESS ONLY, and shows "200 graded games".
  Each also checks that no section failed. `build()` turns a failed section into the text "could not be built" instead of crashing, so this check is what makes the tests real.
- Result: `tests/test_guardrails_live.py` + `tests/test_dashboard.py`: all pass (run them together). Builds take under 1 second each.
- Not pushed. Waiting for Manager review.

## DONE (W1-I1): docs/TRIES.md
- Built from DECISIONS.md, the status files and reports/. Commit 42f004d.
- Counted: **25 tries** with a result (fails included), with D numbers. Grids expanded to trials: Elo 384 cells, xG logistic 16, LightGBM 6. **Total trials: 428.** The deflated Sharpe (W1-B3) reads this number.
- Pending (listed, not counted): V5 live test, market paper trading, the three shadows, season sim, market bias tests, risk lab, Brier decomposition, OpenTimestamps stamp.
- Fixes and bugs after results are in a separate list, not counted as tries.
- Open checks for Manager: the LightGBM 6-cell grid comes from engineer-b status only (no D entry); the Elo and xG grid winners are in status/code, not separately in D. Row 2 (plain LightGBM) has no slice check recorded on the final test.
- I2 and I3 wait for Engineer B (per Manager).

## DONE (W1-I3): dashboard sections (src/dashboard.py)
- New sections: 5b beat-Elo bar (main minus Elo, 98.33% range, note until 30 games); 6 season simulator table and chart from `live/season_sim.csv` (plain empty line until it has rows); 7 market study from `market_study.study()` (CLV headline, line moves, steam, margin, implied ratings, best-price line, three bias tests as progress numbers with no verdict); 8 risk lab charts copied from committed `reports/risk_ruin.png` and `risk_fan.png` (simulated, not live); 10 Rules page copying D51, D58, D68, D73, D79.
- Full suite: 283 passed. Real `live/` builds with no failed section.
- **Deviations for Manager:** (1) risk lab charts come from committed `reports/` (the dashboard reads live/ only, D75; the risk lab is too slow for nightly); (2) I changed three exact-count assertions in Engineer B's `tests/test_dashboard_build.py`: the "Not enough games yet" counts go 5 to 6 and 3 to 4 (the new beat-Elo note), and the empty-page PNG check now allows the two risk-lab charts. No other test was changed.
- Not done: Brier decomposition chart and the W1-B3 risk-lab numbers beyond the charts (not asked for in I3's list).
- W1-I2 (nightly season sim and OTS stamp): B1 is posted, so it is unlocked. Not started in this entry.

## DONE (W1-I2): nightly season sim and OpenTimestamps stamp
- `nightly.yml`: two new steps after the shadow step, before the odds step, both `continue-on-error: true`: `python src/season_sim.py`, then the stamp (copy `live/predictions.csv` to a temp folder, `ots stamp` the copy, move the `.ots` to `live/stamps/<UTC date>.ots`). Stamping a copy keeps the same hash, because the client has no output-path option (checked in Context7 docs).
- `requirements.txt`: `opentimestamps-client==0.8.0` plus its dependencies pinned at the installed versions (GitPython, gitdb, opentimestamps, python-bitcoinlib, pycryptodomex, platformdirs, PySocks, smmap). `pip check` clean.
- Real check in a scratch copy: season sim wrote 30 rows (7 s); stamp produced a real OTS proof (header matches the library's HEADER_MAGIC; `ots verify` says pending, as expected).
- Guardrails added to `tests/test_guardrails_live.py` (6 tests): season file append-only vs last commit; one row per team per day, playoff 16, Presidents 1, division 4, first pick 1; no prediction-file write in `season_sim.py`; every stamp named by day with the OTS header; step order and `continue-on-error`. Negative checks in the scratch copy: an edited committed season row, and a corrupt stamp, each fail the right test.
- **Known limits (for Manager):** stamps stay "pending" until someone runs `ots upgrade` (no upgrade step yet); the calendars' network is needed, so a calendar outage leaves that day with no stamp (gap, not a block). Not run on GitHub's servers (only locally), so the first real nightly run is the check.

## DONE (W2-I1): phone and dark CSS, Atom feed, JSON API, nightly ots upgrade, Dockerfile, tests workflow
- CSS (in `src/dashboard.py`): phone rules (under 600 px, tables scroll sideways) and dark mode (follows the device setting). Charts keep a white background in dark mode so they stay readable.
- `src/site_api.py`: `site/feed.xml` (Atom, one entry per game day, newest first, each with that day's home-win picks) and `site/api/{predictions,shadows,season_odds,market}.json`. The market file is reduced to game_id, snapshot_utc, kind, home_nv_prob. Every file is written, empty if no data. `dashboard.build` calls it.
- `tests/test_site_api.py` (6 tests): no price-like field in any output on real files; a market file WITH price and margin columns still publishes only the no-vig probability; API count = prediction rows; feed is valid Atom with one entry per day; empty folder gives valid empty outputs; the upgrade step cannot block.
- Nightly: `ots upgrade` for each `live/stamps/*.ots`, after the stamp step, `continue-on-error`. Real check: `ots upgrade` exits 1 while a proof is still pending (it did, on a scratch proof, file unchanged). So the step logs "still pending" and exits 0 instead of showing red every night.
- `tests.yml`: pytest on pushes that change `src/`, `tests/` or `requirements.txt` (bot commits touch only `live/`, so they never match). Full suite: 308 pass in the repo; 299 pass, 12 skip in a no-data copy that keeps `.git`.
- `Dockerfile` (`python:3.14.10-slim`, pip install, runs pytest) and `.dockerignore`. **Docker is not installed here, so I did NOT build the image.** The first build is the check.
- **Commit note:** `src/dashboard.py` has an uncommitted edit by Engineer B (moved `slope_range` into `live_grade`). I did not commit it. I staged HEAD plus my hunks only. B's edit stays in the working tree.
- W2-I2 waits for W2-B1 (not in B's status yet; `src/why_pick.py` exists but is not posted).

## DONE (W2-I2): Plotly charts, team pages (32), game pages, Leafs page, monthly calibration, drift panel
- **Plotly 7.2.0** (latest on PyPI; pinned with narwhals 2.30.0 and packaging 26.4). Charts are rendered with `to_html(include_plotlyjs=False)`; one local `plotly.min.js` (from `plotly.offline.get_plotlyjs()`) is copied into `site/` on every build. No CDN; a test checks it.
- **`src/site_pages.py`** writes `teams/<slug>.html` (32 teams: one per team id; Utah appears under two names in TEAM_IDS, first one used), `games/<game_id>.html` (one per predicted game: the why-this-pick split from `why_pick`, shadows, latest no-vig market probability), `leafs.html` (Toronto's games and season odds, Leafs-tax progress, goalie form status). `dashboard.build` calls it.
- **Index** (`dashboard.py`): monthly calibration chart with its 95% range and the 0.8 to 1.2 band, plus a banner if any month's slope is outside the band (information only); a Drift watch panel; team links.
- **Season odds on team pages** join `season_sim.csv` (abbreviations) to team ids through `ABBR`, a standard 32-team map. Checked against the simulator's own abbreviation set (test; skipped until the nightly writes `season_sim.csv`).
- **Tests (`tests/test_site_pages.py`, 9):** 32 team pages and one game page per prediction on real data; local plotly only; no pass/fail word on any page; no price word on team, game or Leafs pages; honest empty state; a fake 1,344-game season builds in under 60 s (about 18 s for the whole test) and shows the monthly chart; the real why-pick split on 1,344 game pages (built in about 20 s, none missing); model code never mentions the site or plotly. `tests/test_dashboard_build.py`: its no-script rule now allows only the local Plotly script and Plotly's own inline chart code (D82 replaces D75's no-JavaScript rule); one count changed 6 to 7 for the monthly chart's honest note.
- **Not done / waiting:** the **drift panel is a waiting message** (W2-B1 part 3 needs A's drift inputs, not posted). **Goalie form** on the Leafs page is a status note: the live data does not keep the goalie (A's W2-A2 go/no-go is with the Manager). The Plotly charts were not looked at in a browser; the tests check their markup only.
- **Not done, flag:** `ABBR` is a standard NHL abbreviation map typed in by hand. It matches the simulator's 32 abbreviations as a set, but the id-to-abbreviation pairing is only verified when the real file exists.

## DONE (W2-I3): drift panel wired to drift_flags
- The index's Drift watch panel now calls `drift_flags.drift_flags(live)` (`site_pages.drift_block(live)`; `dashboard.build` passes the live folder). Shows a plain "No data yet" paragraph with the watchdog's note while `live/game_shots.csv` is missing. Otherwise: a banner when any metric is on watch (information only, no retrain), and a table per metric (normal range, latest value and date, days outside, recent days on one side, WATCH or no), plus the watchdog's own note.
- Tests in `tests/test_site_pages.py` (+3): no shot file gives "No data yet" and no WATCH; clean made-up shots (30 shots per team-game from the real 2026-27 games) give a table and no watch; four made-up bad days give the watch banner naming shots per team per game on the index page.
- Full suite: 337 pass, 7 skip. Committed locally, not pushed.
- W2-I4 (goalie file guardrail, Leafs goalie form) waits for A's W2-A4; not started.
- Note: the empty-shot-file state is the real state today, so the panel shows "No data yet" on the live site until the nightly writes `game_shots.csv`.

## DONE (W2-I4): goalie guardrail and Leafs goalie form
- **Guardrail:** A's four `goalie_games` guardrails in `tests/test_guardrails_live.py` already cover the exact header, append-only against the last commit, sane numbers, and "no model or prediction code mentions goalie_games". I left them as they are and added a read-only check to `tests/test_goalie_live.py`: no line that names the goalie file may also hold a write call (in `goalie_live.py` and `site_pages.py`).
- **`src/goalie_live.py`:** Toronto goalies in the latest live season. Goals saved above expected = xG against minus goals against. Shrinkage is `goalie_eval.shrink` (the goalie evaluator's own), fitted over every goalie in the season, so the "average" is the same yardstick. Shortcut: per-shot variance approximated from each goalie's average xG (the live file keeps no per-shot probabilities). Goalies under 500 shots are shown but not ranked (D26). Names: NHL player landing endpoint (`firstName.default`, `lastName.default`, checked on a real roster response), 2 tries only, falls back to the id.
- **Leafs page:** "Goalie form (live season)": table (shots, shrunk value, 95% range, above the average goalie, ranked or not) and a Plotly dot-and-range chart. Honest states: no file, or no Toronto rows.
- **Tests (`tests/test_goalie_live.py`, 9):** raw value by hand; shrunk value equals the evaluator's `shrink` on the same numbers; range contains the value; under-500 not ranked; empty states; name fallback when the API fails; name from the landing page; Leafs block shows goalies and the chart; read-only guard; real folder shows the empty state. Updated one W2-I2 assertion to the new empty-state text.
- **Full suite:** 346 pass, 7 skip. Committed locally, not pushed.
- **Not verified:** the real goalie file does not exist yet, so the live table has not been run on real numbers. The first nightly after the push writes it. The page's numbers are checked only against made-up rows.
- **Flag for Manager:** the name lookup adds up to two NHL calls per Toronto goalie on each nightly page build. If the API is down, the page falls back to ids and the build still finishes.

## DONE (T-I1): Eastern time on pages and the feed (D89)
- New `src/eastern.py`: `to_et(utc)` gives `2026-12-08 07:00 PM ET` for pages; `to_et(utc, offset=True)` gives `2026-12-08T19:00:00-05:00` for the feed (RFC 3339, so the offset is explicit). Missing or odd values come back as text, so a page never breaks. `now_et()` for "page built".
- Shown in ET: dashboard "Start (ET)" column, "Last prediction written", "Last odds snapshot", "Page built"; game page start and "made"; Atom feed `<updated>`.
- Stays UTC (D89): stored files, cron, the JSON API (`predictions.json`, `shadows.json`, `market.json` keep the `Z` times). Tested.
- Tests: `tests/test_eastern.py` (6): winter -5, summer -4 (DST), feed offset, bad values as text, now in ET, feed and JSON API on real files.
- Also fixed my own W2-I3 test: it assumed no `live/game_shots.csv` in the real folder; the nightly now writes it. The test now builds its own folder without the shot file.
- Checked: scratch build of the dashboard has no UTC time text on the pages (only inside Plotly's JavaScript); the built Leafs page shows the two real Toronto goalies by name with "not ranked yet".
- Full suite: 365 pass, 1 skip. Committed locally, not pushed.
- Not mine, left alone: uncommitted `src/market_fetch.py` and `tests/test_data_market_fetch.py` (another engineer's work), untracked `live/arenas.csv` (A's W3-A1).

## DONE (W3-I1): guardrails for `live/game_goals.csv` (W3-A3)
- Added to `tests/test_guardrails_live.py` (6 tests, all skip until the nightly writes the file): exact header; append-only against the last commit; sane numbers (no duplicate rows, 10-digit game ids, periods 1 to 4, seconds inside each period's window with OT ending at 3,900, team ids among the 32 NHL teams, empty_net 0 or 1, strength like 5v5, scores step up by exactly one per goal); a cross-check that every regular-time game in the shot file has goal rows, the last goal's winner matches `home_win`, and no team-game has fewer goal rows than shot-file goals; and no model or prediction file mentions `game_goals` (12 named files plus `shadow_*`).
- **Why the cross-check:** the score-step rule alone missed a dropped goal (dropping a one-goal game's goal, or the last goal of a game, still leaves a valid-looking sequence). Found by a broken copy in a scratch run; fixed before the commit.
- **Real data:** A's real-data goal file (3,118 rows, 493 games; scratch copy from W3-A3) passes all six. Cross-check on it: 456 regular-time games, all with goal rows, winner match 456 of 456, no team-game short of shot-file goals.
- **Broken copies, each must fail:** one-goal game dropped (fails the cross-check), last goal of a multi-goal game dropped (fails), a committed row changed (fails append-only), `game_goals` mentioned in `src/why_pick.py` (fails the no-reader rule). All four failed as intended.
- Not run: the real `live/game_goals.csv` is not in the repo yet; the first nightly writes it. The checks run then.
- Not done: `market_totals.csv` guardrails (A's W3-A2 handoff item 3) are not in this task; the Manager's GO was for the goal file only.
- Full suite: 393 pass, 6 skip. Committed locally, not pushed.

## DONE (W3-I2): Wave 3 pages (D94). Information only; no advice wording; times in ET; not pushed
- **New `src/research_pages.py`** and `research.html` (linked from every page's nav and from the index's nav block):
  1. **Feature test:** all 8 features from `reports/feature_test_table.csv`, gain with its 99.375% range, range above 0, slope, kept. Banner "None kept." Links to the frozen spec and `reports/feature_test.md`.
  2. **Scorecards:** Poisson engine (moneyline, overtime, puck line, totals) and props tables, with the "research only, not a replacement for V5" banner. Calibration pictures copied into `research/` when the file exists; links to both reports.
  3. **Morning totals line:** reads `live/market_totals.csv` through an allow-list of columns (game, line, no-vig over chance, times). Price columns are never read or shown (tested with a file that has prices). Empty state until the file has rows. The engine's own over chance for live games is NOT shown: nothing writes it yet (see flags).
  4. **Win curve:** lead -2 to +2 by minute from `reports/ingame_win_curve_table.csv` (leads with 50 or more games only).
  5. **Goalie pull:** one line only: "Tried. The pull optimizer failed its reality check, so no pull advice is shown." Links to `reports/ingame.md`. No chart.
- **Game pages:** "Win chance through the game" from `live/game_goals.csv` through `ingame.chart_data` with the saved curve parameters. Empty states: no goal file, no goals for the game, no result yet, shootout (no chart). Shows the biggest swing. Wired through an optional `game_extra` hook in `site_pages.write_all` (no circular import).
- **Wiring:** `site_pages.shell` nav and `nav_block` link to Research; `game_page` takes `extra_html`; `dashboard.build` passes `rp.game_extra_fn(live)` and calls `rp.write_research`.
- **Tests (`tests/test_research_pages.py`, 10):** all 8 features and "None kept."; no-file and no-rows empty states; totals with the line and no-vig only (no price in the output); wrong columns show nothing from the file; post-game chart empty state; a made-up finished game shows the chart and its biggest swing; shootout and no-result cases; the page builds on the real reports with no odds or price words; only report pictures are copied; the module writes no CSV.
- **End to end (scratch):** full dashboard build with a made-up goal file for one finished 2025-26 game: that game page shows the chart and "Biggest swing: away goal at minute 6, from 54% to 37%". Real `live/` (no goal file yet) shows the "No data yet" state.
- **Full suite:** 433 pass, 6 skip. Committed locally, not pushed.

**Flags for the Manager and B:**
1. **Engine totals for live games:** the Manager asked for the morning totals line "vs the engine". B's `poisson_engine` has the pricing function but no live step that writes an engine over chance for each game. The page says so and shows no comparison. Needs B to add a live step, or the Manager to drop the comparison.
2. **Player value (TASKS line 180):** the Manager's W3-I2 spec does not list it (it lists five items), so I did not build it. Said in the TASKS line as "player value"; please confirm it is out.
3. **Browser check:** the Plotly charts were checked in markup and in the built HTML, not in a browser.
4. **Totals comparison and the goal chart rely on committed reports and live files:** the research pictures and win-curve parameters come from tracked `reports/` files, which exist now; the goal chart waits for the nightly to write `live/game_goals.csv`.

## DONE (W3-I3): engine nightly step, guardrails, engine vs market on the research page (D95). Not pushed
- **Nightly step** (`.github/workflows/nightly.yml`): `python src/engine_predict.py`, `continue-on-error: true`, placed after the shadow step and BEFORE the odds step (guardrail checks the order). The commit step already picks up `live/engine_predictions.csv` (`git add live/`).
- **Guardrails** (`tests/test_guardrails_live.py`, 7; skip until the nightly writes the file, except the recorder and step checks): exact header; append-only against the last commit; made before each game's puck drop (checked against `live/schedule.csv`); one row per game; sane numbers (10-digit ids, goal rates 0.2 to 10, probabilities 0 to 1); the recorder never names a market word (`market`, `odds`, `med_price`, `n_books`, `over_nv`, `moneyline`); no model or prediction file mentions `engine_predictions`; the engine step is after the shadows, before the odds step, and cannot block.
- **Research page:** the morning totals table now has an "Engine over" column (B's `p_over` on the recorded rates at the market's own line), the market's no-vig over, and the gap in points. The engine's number appears only for games it recorded before puck drop; other games show "-". Three honest notes: no engine file yet, file present but nothing before puck drop, or the comparison. Prices are still never read.
- **Tests:** `tests/test_research_pages.py` +2 (comparison at the same line matches `p_over` directly; a row made after puck drop is not compared).
- **Real-data check (scratch copy):** B's recorder wrote 11 real rows for 2026-12-10's games (made 20:00 UTC on 12-09, before their 00:00 UTC on 12-11 start). Committed in the scratch repo: all 7 engine guardrails pass. Broken copies each fail as they should: a row made after puck drop, a duplicate game, a changed committed row, a market word in the recorder, a model file naming the engine file, and the step moved after the odds step.
- **A mistake I made and fixed:** a scratch command ran some edits in the REAL repo for a moment (cwd did not carry over). Checked afterwards: `engine_predict.py`, `why_pick.py` and the rest unchanged; the nightly diff is only my 4 lines. Used absolute paths in scratch runs after that.
- **Also found:** my first "made after puck drop" copy was not after the real start time (game starts 00:00 UTC on 12-11). Re-ran with a time after the start; the guardrail then fails as it should.
- **Full suite:** 444 pass, 10 skip. Committed locally, not pushed.
- **Flag for the Manager:** the real `live/engine_predictions.csv` is written by the first nightly after the push. Until then the comparison shows its "not written yet" note.

## DONE (W4-I1): case study, site page, number audit (D97). Committed locally, not pushed
- **`docs/case_study.md`** (one page, about 530 words): problem, approach, what makes it honest, results so far, limits, skills. Every paragraph with a number has a source marker (`<!-- src: ... -->`).
- **Site page** `site/case_study.html` from that file (`src/case_page.py`, built by `dashboard.build`). Uses `markdown-it-py` (commonmark plus tables), pinned in `requirements.txt` with its dependency `mdurl`. Nav link added to every page.
- **`tests/test_number_audit.py`** (5 pass): every number in a marked block must appear in the cited file (or as the season text 2025-26); a block with numbers and no marker fails; a marker to a missing file fails; the audit catches a planted made-up number and passes a sourced one. Exceptions are explicit and have reasons.
- **Post 1 markers:** 22 `<!-- src: -->` comments added to `posts/01-leafs-goaltending.md`. Checked that the wording is identical once the markers are removed. Sources: `reports/report.md`, `reports/team_split_leafs.csv`, `docs/DECISIONS.md`.
- **Post 1 exceptions (3), each reasoned in the test:** the title's 389,000 (rounds 389,191); 39 (rounds the 2025 volume, 38.8, from the team-split CSV); 99% ("more than 99%", the report shows 99.8% and 99.5%).
- **Caught by the check:** the audit first found "30 shots / 30 rebounds" in Post 1 as numbers with no source. The planted illustration matches the report's "-30" bound by coincidence, so the audit passes it. It is an illustration, not a finding. I removed the unused exception and noted the limit in the test docstring: presence is checked, meaning is not. **Flag for the Manager.**
- **Scope decision:** the audit reads the case study plus every write-up that is tracked in git. Untracked drafts are checked once they are committed.

**RED SUITE, NOT MINE:** B committed `posts/02-honest-xg.md`, `posts/03-preregistration.md`, `posts/04-eight-features-zero-winners.md` and `paper/paper.md` in `ca2ece9` with no source markers. The audit correctly fails on 89 unmarked number blocks (paper 43, posts 2 to 4 at 17, 17 and 11). I did not edit B's files. Needs B to add markers (same rule as Post 1), or the Manager to decide.
- Full suite on the working tree: 463 pass, 10 skip, 1 fail (that audit test). Everything else passes, including the case-study page tests.

**Flags:**
1. The red suite above (B's files).
2. "Markers say where a number is; they do not say the number means the same thing there. Read the sources too."
3. `markdown-it-py` and `mdurl` are new pinned dependencies (the nightly `pip install -r requirements.txt` will fetch them).
4. The user does every upload; the byline stays `{{AUTHOR}}`. Nothing published.

## DONE (W4-I2): talk slides and PDF (D97). Committed locally, not pushed
- **`talk/talk.md`:** 15 slides, Marp Markdown (front matter `marp: true`, page numbers). Story: the question, the data (389,191 shots, 6,560 games), what the model sees, how a goalie is scored, the pass line and the one failed slice, goalies, the Leafs verdict, why (shot volume), 2025-26 shots, the attempts to break it, limits, what did not work, live progress only, and links. Every slide's numbers have a source marker, held in a comment on each numeric bullet (the slide-level marker also stays).
- **`talk/talk.pdf`:** built with `npx --yes @marp-team/marp-cli@4.5.1 --pdf talk/talk.md -o talk/talk.pdf` (Marp CLI 4.5.1, the free open-source tool) using the Google Chrome already installed here. The build line is also in a comment at the top of `talk.md`.
- **Checks:** PDF has 15 pages (PyMuPDF, run with the system Python); no source comment or `src:` text appears on any page; key figures present in the PDF text; slides 1 and 12 rendered and looked at. Audit: `talk/talk.md` passes (its "more than 99%" bound is an exception with the same reason as Post 1).
- **Tests (`tests/test_talk.py`, 4 pass, 1 skip):** 13 to 17 slides and Marp front matter; every slide has a title; the build command is in the talk; PDF is a PDF. The page-count and no-comment check skips in the venv because PyMuPDF is not installed there (it runs where PyMuPDF is).
- **Audit scope:** `talk/*.md` is now tracked, so the number audit covers it from this commit on.
- **Full suite:** 470 pass, 11 skip (the earlier red suite from B's posts is green after B's W4-B1 markers, commit 7bc30de).
- **Not done / flags:** the title slide's author is the `{{AUTHOR}}` placeholder (the user fills it in). Layout checked on two slides only, not in a browser. Marp's PDF is built on this Mac with Chrome; another machine needs Chrome too. Nothing published: the user uploads.

## DOING
- Nothing. W1-I1 done (committed). I2 and I3 wait for B. Gate: "GO after B posts V6-C1". As of now B has not posted: `src/sim_study.py` exists (10:44), but `reports/sim_study.md` and the three `reports/sim_*.png` plots do not exist, and engineer-b.md has no V6-C1 entry. Not started. I will write the tests once B posts and I can see the real function names.

## BLOCKED
- V5-I1 (not pushed): waiting for Manager review and the B3 fix (see earlier entry).

## DONE (I5, run on user's direct request)
- `.venv/bin/python src/check_shots.py`, exit code 0. Output exactly as printed:

```
Rows: 389,191  games: 6,560

Rows and goal rate by season:
  2021: 82,498 rows, goal rate 9.29%  ok
  2022: 81,508 rows, goal rate 9.56%  ok
  2023: 78,994 rows, goal rate 9.65%  ok
  2024: 73,666 rows, goal rate 10.00%  ok
  2025: 72,525 rows, goal rate hidden (held-out)  ok

Goal rate by distance band (closer should score more), seasons 2021-2024:
distance
[0.0, 15.0)     17.94%
[15.0, 30.0)    13.57%
[30.0, 50.0)     6.11%
[50.0, inf)      1.98%

Goal rate, rebound vs not:
  no rebound: 9.02%   rebound: 17.99%

Missing values (share of rows):
  shot_type: 0.02%

Net direction (a wrong net would push goal distances far out):
  median distance: goals 17.7 ft, all shots 32.1 ft

All sanity checks passed.
```
- Note: the 2025 row count (72,525) IS printed by the script. Goal rate for 2025 is hidden. Flagged earlier; user asked for the run anyway.

## DONE (V5-I1): nightly workflow and live guardrails (NOT PUSHED)
- `.github/workflows/nightly.yml`: cron `0 13 * * *` (13:00 UTC) and `workflow_dispatch`. `permissions: contents: write`. Steps: checkout (actions/checkout@v4), setup-python (actions/setup-python@v5, python 3.14.10), `pip install -r requirements.txt`, `python src/live_update.py`, `python src/live_predict.py`, then commit and push `live/` only with message "nightly <UTC date>". Nothing to commit exits 0. Parsed with PyYAML: triggers and permissions as above.
- `tests/test_guardrails_live.py` (4 tests): (1) predictions.csv is append-only vs HEAD (prefix check, skips if absent); (2) every made_at_utc is before its start_utc (skips if absent); (3) `git ls-files data` is empty (PASS); (4) no odds/moneyline/sportsbook in quoted strings or URLs in src/live_*.py, no line column, and no banned headers in live/*.csv (PASS).
- Result: 2 passed, 2 skipped (`.venv/bin/python -m pytest tests/test_guardrails_live.py -v`). The skips are the two predictions.csv checks, which need the file.
- NOT pushed. Manager reviews, user OKs the first push.
- **Flag for Manager (B3 gap):** the workflow runs `live_predict.py` nightly. `live/predictions.csv` does not exist yet, and the D62 fix is not confirmed in. Once this is pushed, the first run (or a manual run) would create that file with whatever `live_predict.py` does at that moment. The `--today` option already exists in the code. Do not push until B3 (D62 fix) is in, or confirm the script is final.
- Python pin: "3.14.10" is the venv version. If setup-python cannot find it on the runner, the job fails at setup. Easy to change to "3.14" if you want.

## DONE (V4-I1): game_eval functions and V4 guardrails
- `src/game_eval.py` (functions only, numpy only, no file reads): `baseline_rate`, `log_loss`, `brier`, `calibration_slope` (Newton fit of y on logit(p), with intercept), `bootstrap_gap(y, p_model, p_base, n=2000, seed=42)` returns (mean gap, 2.5%, 97.5%). Gap = baseline log loss minus model log loss per game (positive = model better).
- Fake-data check (20,000 games): calibrated slope 1.002; sharpened x3 gives 0.334; flattened x0.5 gives 2.004. Bootstrap gap 0.062 (0.058 to 0.067) for a model vs flat 0.5 baseline.
- `tests/test_game_eval.py`: 7 tests, fake data only.
- V4 guardrails in `tests/test_guardrails.py`:
  1. No V4 source has "odds" in a quoted string (paths or columns).
  2. V4 prediction files hold no 2025 game_ids. Reads only `game_id` and `season`. Skips until the files exist.
  3. `game_eval.py` has no open/read*/load* calls (checked with ast).
- Result at commit d5b86ac: 23 passed, 1 skipped (`.venv/bin/python -m pytest tests/test_game_eval.py tests/test_guardrails.py -q`). The skip is guardrail 2, as expected.
- Test file location: Manager confirmed `tests/test_game_eval.py` stays its own file. Guardrails stay in `tests/test_guardrails.py`. Accepted in D54.

## V3-I4 number check: Blender end card and counters

Checked the rendered MP4 (`reports/shot_flood.mp4`) by pulling frames with ffmpeg and reading them: frame 899 (last frame with counters), frame 900 (end card), and frame at 29.9 s. Also checked `data/processed/sim_shots.csv` and `reports/report.md` §11. Frames are in my scratchpad, not in the repo. Nothing edited.

| number | where it shows | source | value | status |
|---|---|---|---|---|
| Leafs shots, end card | end card (frame 900) | sim_shots.csv: group leafs, row count | 2,638 | OK |
| Leafs shots, final counter | counter, frame 899 | sim_shots.csv row count; report §11 L239 (2,638) | 2,638 | OK |
| League-average shots, end card | end card | sim_shots.csv row count; report §11 L239 (average 2,266) | 2,266 | OK |
| League-average shots, final counter | counter, frame 899 | sim_shots.csv row count | 2,266 | OK |
| Leafs goals, final counter | counter, frame 899 | sim_shots.csv is_goal sum; report §6 L105 (goals against 271) | 271 | OK |
| League-average goals, final counter | counter, frame 899 | sim_shots.csv is_goal sum (236). Not in report (see note). | 236 | OK (CSV) |
| Leafs xG, final counter | counter, frame 899 | sim_shots.csv xg sum 277.0637, shown to 1 dp = 277.1; report §6 L105 expected 277.1 | 277.1 | OK |
| League-average xG, final counter | counter, frame 899 | sim_shots.csv xg sum 250.3057, shown to 1 dp = 250.3 | 250.3 | OK |
| "extra shots cost about 39 goals" | end card | team_split.parquet 2025 Leafs volume 38.796 (rounds to 38.8, report §11 L233 +38.8, rounds to 39) | 39 | OK |
| Leafs average-group row count | CSV | 2,638 (equals Leafs 2025 N in team_split) | 2,638 | OK |
| League-average row count | CSV | 2,266 (team_split 2025 mean N = 2,266.41, rounds to 2,266) | 2,266 | OK |

**Notes (not mismatches):**
1. The frame at 29.9 s shows average goals 235. That is a count taken before the last goal arrives, not an error. Frame 899 shows the final 236.
2. The counters are removed the moment the end card appears (frame 900). So the final counts are on screen for the last frame before the card only, and viewers do not see them held. The end card does not repeat the goal counts. If you want the final counts held on screen, that is a Blender change for Engineer B.
3. Average goals 236 and average xG 250.3 are not in the report. They come only from the CSV, which is the draw from the 2025 shots. Report §11 does not show them, so the video is the only place they appear.
4. The video uses the 2025 shots by design (D47). This is not a model run.

**Summary:** all numbers on screen match the CSV and the report. 0 mismatches.

## V3-I3 number check: article.md and case-study.md vs reports/report.md

Checked by reading both files line by line and the whole report. Also checked DECISIONS.md, src/download_games.py, and `pytest --collect-only` (93 tests). Nothing edited. "§" = section of reports/report.md. "L" = line number in the file.

**MISMATCH (6), for you to fix:**

| # | file | claim | where checked | status |
|---|---|---|---|---|
| 1 | article.md L13 | "A shot from the slot might be 15%; a point shot might be 3%" | Not in report. The report has no distance-band table. The only close figures are in the I5 check_shots output (2021-2024 pooled: 0-15 ft 17.94%, 50+ ft 1.98%). Those are not the article's 15% and 3%. Illustrative numbers, no source. | MISMATCH (unsupported) |
| 2 | article.md L31 | "Joseph Woll: middle of the pack all three seasons" | §6 L88, L92, L95: ranks 24 of 66, 17 of 62, 44 of 65. 44 of 65 is lower half. | MISMATCH (wording) |
| 3 | article.md L39 | "I matched over 99.5% of shots" | §9 L153: 99.8% (2023), 99.5% (2024). 2024 is exactly 99.5%, not over. | MISMATCH (wording) |
| 4 | article.md L39 | "re-ranked every goalie with MoneyPuck's numbers" | §9 L152, L173-176: MoneyPuck comparison covers 2023-24 and 2024-25 only. 2025-26 is not covered. | MISMATCH (scope) |
| 5 | case-study.md L8 | "One season is about 1,000 to 1,800 shots per goalie" | §6 L88-95: Leafs goalie-seasons have 548 to 1,220 shots. Report has no 1,000-1,800 range. | MISMATCH (not supported) |
| 6 | case-study.md L30 | "Tip-ins and rebounds score less every year" | §4 L65: tip-in rates year by year (16.9, 15.9, 15.1, 14.8, 13.3). Rebounds only given as endpoints (21.4% to 16.4%, §4 L68). "Every year" for rebounds is not in report. | MISMATCH (wording) |

**NOT CHECKABLE (chart only):**
- article.md L21-25: "almost every goalie's range crosses the red league average line", "Leafs goalies in blue". Only in reports/goalie_ranking.png. I did not check the picture.

**OK (all other claims):**

| file | claim | backed up by | status |
|---|---|---|---|
| article L5 | 389,191 shots, five regular seasons | §2 L17, L19 | OK |
| article L17 | 2025-26 held out, pass line written before, tested once | §4 L54-58; D17, D18, D29 | OK |
| article L17 | off by about 0.6 goals per 100 shots overall | §3 L50 (ECE 0.0059 = about 0.6 per 100) | OK |
| article L21 | every goalie with 500+ shots, 2023-24 to 2025-26 | §5 L75 (193 ranked), D26 | OK |
| article L25 | 3 of 193 clearly above, none clearly below | §5 L78 | OK |
| article L29 | Stolarz 2024-25: 8th of 62, range includes average | §6 L91 | OK |
| article L30 | Samsonov 2023-24: 64th of 66, the worst, range includes average | §6 L90, L108 | OK |
| article L33 | about 18 goals more, range -30 to +66 | §6 L106 (+18.2, -29.8 to +66.1) | OK |
| article L33 | "about average, maybe a little better", "Not bad" | §1 L3 | OK |
| article L39 | MoneyPuck scores shots more sharply than ours | §9 L181 ("the better shot model"), L165 (lower log loss). "Sharper" is a paraphrase. | OK |
| article L39 | rankings almost the same; no Leafs verdict changed | §9 L175-179 (Spearman 0.90 and 0.96) | OK |
| article L40 | a goalie's year-to-year swing is as big as the gap between goalies | §10 L188 | OK |
| article L40 | last season's numbers barely predict next season's | §10 L198 | OK |
| article L40 | pooling seasons: Leafs verdicts did not change | §10 L200 | OK |
| article L41 | shooter skill helped a little for best shooters, missed the bar | §8 L134, L144 | OK |
| article L53 | about 21 more goals than an average team | §11 L234 (+20.8), L239 | OK |
| article L55-59 | table: volume +43, quality -11, goalies -12 | §11 L234 (+43.4, -10.6, -11.9) | OK (rounded) |
| article L63 | 2025-26: 2,638 shots, most in league, average 2,266 | §11 L239 | OK |
| article L63 | volume cost about 39 goals in 2025-26 | §11 L233 (+38.8) | OK |
| article L69 | one season about 2,400 shots | §7 L112 | OK |
| article L69 | luck moves a team about ±27 goals | §7 L112 | OK |
| article L70 | tip-ins over-rated by about 4 points, failed the pass line | §4 L58, L60 (+4.0) | OK |
| article L70 | tip-ins have scored less every season | §4 L65 | OK |
| article L78 | 6,560 games, 2021-22 to 2025-26, shots on goal only, no empty-net, shootout or penalty shots | §2 L17-19 | OK |
| article L79 | LightGBM + isotonic, fitted per rebound group; ECE 0.0059 (passed at 0.010); slice failed on tip-ins | §3 L32, L48; §4 L55-60 | OK |
| article L79 | trained on earlier seasons only, time-based splits | §3 L25 | OK |
| article L80 | goalie method: honest predictions, empirical Bayes, 95% ranges | §5 L73-74 | OK |
| article L81 | checks: MoneyPuck, hierarchical model, shooter skill, team split | §8-§11 | OK |
| case L14 | 6,560 games; 389,191-row shots table | §2 L17, L19 | OK |
| case L14 | resumable, atomic writes | src/download_games.py L4, L69-71 (temp file, then os.replace). Not in report. | OK (code) |
| case L14 | every API field name checked against a real response | docs/status/manager.md and DECISIONS D2. Not in report. | OK (DECISIONS) |
| case L14 | goals are a separate event type; penalty shots needed their own filter | §2 L18-19 | OK |
| case L14 | missing shot types were only ever goals | DECISIONS D14: 48 of 48 missing shot types are goals (2021-2024 only). Report §7 L119 says only "the feed leaves shot type off some goals". | OK (DECISIONS; the "only goals" fact is for 2021-2024) |
| case L15 | splits by whole season, never shuffled | §3 L25 | OK |
| case L16 | pass line ECE ≤ 0.010, every slice 2,000+ within 2 points; ran once | §4 L54-56; D29 | OK |
| case L19 | decision log over 40 entries | DECISIONS.md has 45 entries (D1-D45) | OK |
| case L19 | test suite of 93 tests | `pytest --collect-only`: 93 collected | OK |
| case L19 | fresh-clone test rebuilt every output identically | DECISIONS D35 (max difference 0.0; leafs csv byte-identical). Not in report. | OK (DECISIONS) |
| case L23 | ECE 0.0059 pass, AUC 0.759, tip-ins +4.0 fail | §3 L48; §4 L58-60 | OK |
| case L24 | 3 of 193 clearly above, none below | §5 L78 | OK |
| case L25 | about 18 better, range -30 to +66; unchanged under MoneyPuck and hierarchical | §6 L106; §9 L179; §10 L200 | OK |
| case L26 | about 21 more goals; volume +43; most shots in 2025-26 | §11 L234, L239 | OK |
| case L31 | plain LightGBM ECE 0.0043 vs calibrated 0.0059 | §3 L47-48 | OK |
| case L32 | ranking bug, moved Leafs ranks both ways | §7 L117 (Jones 18th to 36th, Hildeby 28th to 22nd) | OK |
| case L33 | shooter skill missed log-loss bar; hierarchical tied | §8 L134; §10 L198 | OK |
| case L34 | twice an approval was not written down before the step ran | DECISIONS D29-D30 and the note on the target_accept change (line 253). Not in report. | OK (DECISIONS) |

**Summary:** 6 MISMATCH, 1 chart-only check not done, all other claims OK. Mismatches are in article.md L13, L31, L39 (x2) and case-study.md L8, L30.

## DONE (V3-I2): team split guardrails on real output
- Added 2 tests to tests/test_guardrails.py (now 14 tests, all pass: `.venv/bin/python -m pytest tests/test_guardrails.py -q` → 14 passed).
  - `test_team_split_pieces_add_up_on_real_output`: per season, N̄ = mean N over teams, ḡ = league GA / league N (D43). Checks volume + quality + goalie = GA − N̄×ḡ for every row, to 1e-6.
  - `test_team_split_has_32_teams_per_season`: every season has exactly 32 distinct team_id.
  - Both skip with a message if data/processed/team_split.parquet is missing.
- Real file checked: 96 rows, seasons 2023, 2024, 2025, 32 teams each. Largest gap in the sum check: 2.8e-14.
- Note: the file includes 2025 rows by design (D43 covers 2023 to 2025). The test reads them, as the Manager asked for the real output.

## DONE (V3-I1): PyMC pinned and tested
- Python in .venv: 3.14.10. Newest PyMC release: 6.4.0. Installs fine on Python 3.14.
- Dry run first: 6.4.0 changes NO other pinned package (numpy, pandas, scipy, scikit-learn, lightgbm, pyarrow, requests, matplotlib, pytest all unchanged). Only adds PyMC and its own dependencies (pytensor, arviz, numba, etc.).
- Added `pymc==6.4.0` to requirements.txt (only change; file kept alphabetical).
- Installed into .venv. Pins re-checked after install: numpy 2.5.5, pandas 3.1.2, scipy 1.18.1, scikit-learn 1.9.1, lightgbm 4.7.0, pyarrow 26.0.1, requests 2.34.2, matplotlib 3.11.2, pytest 9.2.0. All unchanged.
- Output of import + tiny test model (2 chains, 500 tune, 500 draws, seed 42), exactly as printed:

```
Initializing NUTS using jitter+adapt_diag...
Sequential sampling (2 chains in 1 job)
NUTS: [mu, sigma]
Sampling 2 chains for 500 tune and 500 draw iterations (1_000 + 1_000 draws total) took 0 seconds.
pymc.__version__ = 6.4.0
mu mean = 1.472  (true 1.5)
sigma mean = 0.888  (true 1.0)
divergences = 0
```
- Whole process took about 10.5 s wall time.
- Guardrail tests: 12 passed (MoneyPuck "2025" check is green now after Engineer A's rewording in 92f0a8b).

## DONE (V2-I2) with one FAILING check (now resolved by 92f0a8b)
- Added to tests/test_guardrails.py (now 13 tests; 11 pass, 1 fails):
  - `test_no_moneypuck_feature_names`: no feature has "moneypuck", "xgoal" or "p_moneypuck". PASS.
  - `test_moneypuck_code_never_loads_2025`: for the 3 MoneyPuck files: no `load_FINAL_TEST_ONLY`, and no text "2025". Missing file = pytest.skip. All 3 files exist, so none skipped.
- Result: **FAIL on "2025" text**. The `load_FINAL_TEST_ONLY` check passes for all 3 files.
  - `src/download_moneypuck.py` line 1 (docstring): "...seasons 2022, 2023, 2024 (V2, D39). Never 2025."
  - `src/moneypuck_match.py` line 5 (docstring): "...2025 is never read." Line 56 comment: "# 2021-2024 only: 2025 rows never enter memory" (comment).
  - `src/compare_moneypuck.py`: no "2025".
- I did NOT edit src/ (not mine). Options for Manager:
  (a) Engineer A/B change those comments to not say "2025", or
  (b) I relax the test to ignore comments. Your call. Test stays red until then.

## DONE (V2-I1)
- Added 2 tests to tests/test_guardrails.py (now 10 tests at the time):
  - `test_shooter_skill_code_never_loads_2025`: reads source of src/shooter_skill.py and src/try_shooter_skill.py. Fails if any has `load_FINAL_TEST_ONLY`.
  - `test_shooter_skill_not_in_mvp_features`: `shooter_skill` not in features.FEATURES.
- Result now: **9 passed, 1 FAILED**. The failure is expected: `src/try_shooter_skill.py` does not exist yet (V2-B1 not landed). Test says "missing (V2-B1 not landed yet)". It will go green when B1 lands and has no 2025 loader.
- I did NOT make the missing-file case skip. A skip would pass silently.

## DONE (I7)
- README "How to run" section added under Setup, before Results. Command block copied from "How to reproduce" in reports/report.md by script (verbatim check: True). Added the Manager's one line under it. Handed off.

## DONE (I6)
- README "Results" section filled with the Manager's exact text from docs/status/manager.md (REQUESTS, To INTERN). Checked: block matches README verbatim. Links checked: reports/goalie_ranking.png and reports/report.md exist.

## BLOCKED
- Nothing.
- (Old I6 wait note removed.)
  - Manager note in TASKS.md: "I6 comes after M7, with the exact numbers I give you."
  - M7 (Manager report) is still open. No "final numbers" have been handed to intern.
  - I will not copy numbers from DECISIONS.md or the Manager status. Brief says fill exactly as given.
  - Ready to do I6 once the Manager posts the exact README numbers here or in the status file.
- (Earlier I5 stop is resolved by the user's direct request. Old note: src/check_shots.py prints 2025 row count; commit bd4432c says it should be hidden.)
  - What is wrong: `src/check_shots.py` line ~29, `df.groupby("season")` runs on the full table before any held-out filter. It prints a row count for EVERY season, including 2025. Only the 2025 goal rate is hidden.
  - Commit bd4432c says "hide held-out goal rate, rows per season". So the 2025 row count should be hidden too. The code does not do that.
  - Why I stopped: pasting the output would show held-out (2025) row counts. Brief says never look at 2025, and if something looks wrong, write it here and stop.
  - Fix needed (Engineer A's file, not mine): hide 2025 row count too, or drop 2025 before the per-season table. Then I run I5.
  - Also: the script's header and pooled checks are fine. Only the per-season table is the issue.

## QUESTIONS / NOTES FOR MANAGER
- Plain `python3` has no pytest. Use `.venv/bin/python -m pytest`. Fine to put this in README if you want.
- The brief's file names do not match the repo. Real files: `Team.md` and `Tasks.md` at root (now docs/TEAM.md and docs/TASKS.md, as you moved them). I used the real ones.
- I3 said to ask about a feature list file. `src/features.py` exists, so I did not ask.
- I5 done. check_shots still prints the 2025 row count. Engineer A may want to hide it.
