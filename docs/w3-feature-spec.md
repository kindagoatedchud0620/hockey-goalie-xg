# W3-B1: exact feature spec (D90 procedure). POSTED FOR FREEZE. Nothing has been run.

Author: Engineer B. Status: **draft until the Manager freezes it in its own D entry.** After the freeze nothing in this file changes; a change means a new freeze and a new count of tries. No code for these features exists yet; the code is written after the freeze, and the test is run once (W3-B2).

## 0. Common rules (apply to every feature)

- **Base = V5 recipe (D61), unchanged:** logit P(home wins) = intercept + b1 x home_exp + b2 x away_exp. home_exp / away_exp = shrunk team xG ratings (W = 40 earlier games, K = 20 pseudo-games, reset each season, league mean from strictly earlier dates). Coefficients fitted on the single prior season. Intercept FIXED at logit of the home-win rate of the two seasons before the test season (`v5_fixes.home_offset`). Fit routine = `v5_fixes.fit_with_offset` (unpenalised, BFGS).
- **Test seasons:** 2024-25 (fit 2023-24) and 2025-26 (fit 2024-25). Every game of both seasons is scored by both models; **no game is dropped for a missing feature value** (each feature has a defined value for a team's first game).
- **"Earlier"** = a game with a strictly earlier `game_date` (same-day games are never used, as in the nightly job). Event times inside a game are never used for a rating of a game on the same day.
- **How a feature enters (the "V5+feature" model):**
  - Features **1, 2, 3, 4, 8** are extra columns added after home_exp and away_exp in the same logistic fit (same offset, same prior-season fit, columns defined below, all scaled to roughly -3 to 3 so BFGS behaves).
  - Features **5 and 7** change what the ratings are made from. The rating formula, W, K, fit and offset stay exactly V5; only the per-game numbers fed into the rating change (formulas below). No extra column.
  - Feature **6** replaces the fixed intercept with a per-arena offset (below). No extra column.
- **Pass rule (D90, repeated so the file is self-contained):** a feature is KEPT only if (a) the paired bootstrap (2,000 resamples of the pooled 2024-25 + 2025-26 games, seed 42, `numpy.random.default_rng(42)`) of per-game log loss difference (V5 minus V5+feature) has a **99.375% range** (percentiles 0.3125 and 99.6875) with its lower end above 0, and (b) V5+feature's calibration slope (`game_eval.calibration_slope`, pooled) is in 0.8 to 1.2. If a 9th feature is added before any run, the range becomes 99.44%. Every result goes into `docs/TRIES.md`, kept or not. V5's own pooled slope is printed beside it for context; it is not part of the rule.
- **v7cand:** V5 plus every kept feature (all columns together, all replacements together), same recipe, fitted on 2025-26, frozen.
- **Proof each feature uses only earlier events (to be run with the test, and kept as unit tests):** for every feature a "poison test": take a game g on date d, replace every result, xG, shot, goalie line and schedule detail dated d or later with garbage (random numbers; for schedule inputs only the dates of games BEFORE d are kept), recompute the feature for g. The value must be identical to the real one (exact for integers, 1e-12 for floats). Plus one hand-worked example per feature (numbers given below).
- Goalie id is never a model feature (D58). Feature 8 feeds a rating of the likely starter, computed from that goalie's earlier shots, exactly like a team rating; the id is used only to look the rating up.

## 1. Rest days and back-to-backs

- rest(T, g) = (date of g) - (date of T's previous regular-season game) - 1, in days; 0 = back-to-back. The previous game may be in the previous season for a first game (calendar days, summer included, so the rest is large). Before 2021-22 there is no earlier game: rest = 3 (a fixed constant) for a team's very first game in the data; this affects no test game.
- Column: `rest_diff` = min(rest_home, 3) - min(rest_away, 3). Range -3 to +3; the cap makes "3 or more days" count as rested.
- Hand example: home rested 2 days, away on a back-to-back: 2 - 0 = +2.
- Earlier events only: uses the dates of games before d (the schedule is public in advance, but only past dates are read).

## 2. Games in the last 7 days

- n7(T, g) = number of T's regular-season games with date in [d - 7, d - 1] (the 7 calendar days before the game; the game itself excluded). Range 0 to 4.
- Column: `load_diff` = n7_home - n7_away. Positive = home has played more recently = more tired.
- Hand example: home played on d-1, d-3, d-6 (3 games); away played d-2 only (1 game): +2.
- Earlier events only: counts dates strictly before d.

## 3. Travel and time zones since the last game (needs A's arena table, W3-A1)

- Site of a game = arena of its home team (`live/arenas.csv`: lat, lon, tz). A neutral-site game (outdoor or international) is treated as the home team's arena (shortcut, a handful of games a season).
- For team T in game g: previous site = site of T's previous game (any season). For a team's first game of a season, previous site = its own arena (it arrives from home). Distance km(T, g) = great-circle (haversine, Earth radius 6371 km) from the previous site to this site; 0 for a home team playing at home again.
- Time zones crossed tz(T, g) = absolute difference of UTC offsets (hours) of the two sites on the date of g (daylight saving handled by the zone database).
- Columns (two, one feature): `km_diff` = (min(km_away, 4000) - min(km_home, 4000)) / 1000 (positive = away travelled more); `tz_diff` = tz_away - tz_home (hours, range about -3 to +3).
- Hand example: away came from Toronto (43.64, -79.38) to Vancouver (49.28, -123.11): about 3,360 km, 3 zones; home played at home the night before: km_diff = 3.36, tz_diff = 3.
- Earlier events only: the previous site and date come from games before d.

## 4. Special teams xG

- Needs per-shot strength. A shot is **power play** if shooter_skaters > defender_skaters; **short-handed defending** is the same shot seen from the defending team. Empty-net, shootout and penalty shots are already removed from the shots table. xG per shot = `p_boost_cal` (honest step-forward xG, D59).
- Per team-game: pp_for(T, g) = sum of xG of T's shots on the power play; pk_against(T, g) = sum of xG of the opponent's shots while T is short-handed.
- Rates: exactly the V5 smoother applied to each quantity: shrunk mean over the last W = 40 earlier games of the season, K = 20 pseudo-games toward the league mean of strictly earlier dates (the same `add_ratings` code with the two new quantities).
- Expected power-play xG: pp_exp_home = rate_pp_for(home) + rate_pk_against(away) - league_pp_mean; pp_exp_away = rate_pp_for(away) + rate_pk_against(home) - league_pp_mean. The league mean is the mean pp_for per team-game over earlier dates.
- Column: `st_diff` = pp_exp_home - pp_exp_away.
- Penalty minutes are not used: they are not in the games table and the shrunk xG per game already carries how often a team gets power plays (opportunity and quality together). Said as a limit.
- Hand example: rate_pp_for(home) 0.55, rate_pk_against(away) 0.60, league 0.50 -> pp_exp_home 0.65; away side 0.45 -> st_diff 0.20.
- Live dependency (for v7cand only): A must write per team-game pp_for and pk_against into the live game xG file.

## 5. Score-adjusted xG ratings (replaces the inputs of the V5 rating)

- State of a shot: s = clip(score_diff, -2, 2) where score_diff is the shooter's team goals minus the opponent's **before the shot** (already in the table; never after).
- Weights fitted on the PRIOR season (the fit season of that walk) only: for each state s, q_s = (sum xG of shots taken in state s) / (sum xG of shots taken in state s + sum xG of shots taken in state -s, i.e. the other team's shots in the mirror state). q_0 = 0.5 by definition; q_-s = 1 - q_s. Weight w_s = 0.5 / q_s. A leading team shoots less, so q for s = +1 is below 0.5 and its weight is above 1.
- Adjusted xG: each shot's xG is multiplied by w_s of its shooter's state. xg_for_adj(T, g) = sum over T's shots; xg_against_adj(T, g) = sum over the opponent's shots (weighted by the OPPONENT's state).
- These replace xg_for and xg_against as the inputs of the V5 rating (same W, K, league mean from the adjusted values, same fit).
- No time-in-state is used (not stored); the weights correct for the average xG share by state, which is the effect we want to remove. Said as a limit.
- Hand example: q_+1 = 0.45 -> w = 1.111; a shot of xG 0.09 taken while leading counts 0.100.
- Earlier events only: weights from the prior season; per-game values only from the shots of that game, used only after the game, as the V5 rating uses xG.
- Live dependency (v7cand only): A must write per team-game xG by score state (five states) into the live game xG file.

## 6. Per-arena home advantage (replaces the fixed intercept)

- Arena = home team's arena (one per team, `live/arenas.csv`).
- For the test season S: all regular-season games of seasons before S from 2021-22 on (games table, results only). H_a = home wins at arena a, n_a = games at a. r_L = home-win rate of the two seasons before S (the V5 rate). Shrunk rate u_a = (H_a + M x r_L) / (n_a + M) with **M = 400 pseudo-games** (fixed now from: binomial noise 0.25 per game divided by an assumed true spread of arena advantage of 0.025 squared; not tuned on any result).
- Offset for a game at arena a = logit(u_a). The coefficients are fitted on the fit season with these same offsets (as V5 uses one offset for fit and test games), then applied to the test season with the same offsets.
- An arena with no earlier games gets r_L.
- Altitude and the like are not tested alone; they are read from the arena effect only (D90).
- Hand example: n_a = 200, H_a = 120 (0.60), r_L = 0.54, M = 400 -> u_a = (120 + 216) / 600 = 0.56.
- Earlier events only: results of seasons before S.

## 7. Opponent-adjusted ratings (replaces the inputs of the V5 rating)

- For a past game h of team T against opponent O on date d_h: pre-game V5 ratings of the opponent (rate_for_O, rate_against_O) and the league mean (lm) are the ones V5 already computed before h (earlier games only).
- adj_for(T, h) = xg_for(T, h) - (rate_against_O - lm); adj_against(T, h) = xg_against(T, h) - (rate_for_O - lm). A team that scored 3.0 against a leaky defence (rate_against above the mean) gets less credit.
- These replace xg_for and xg_against as the inputs of the V5 rating (same W, K; the league mean of the adjusted values equals the plain one up to rounding). One pass over the season in date order, not a recursion: the opponent's rating is the plain V5 rating, not an adjusted one.
- Hand example: xg_for 3.0, opponent rate_against 3.2, league mean 3.0 -> adj_for = 3.0 - 0.2 = 2.8.
- Earlier events only: the opponent's rating before h uses games before h.

## 8. Team goalie form (rating of the likely starter)

- **Starter of a past game** = the goalie who faced the most shots for that team in that game (ties: the one with the first shot). The same definition works for the test seasons and for `live/goalie_games.csv`.
- **Likely starter of T in game g** = among T's last 10 earlier games (crossing into the previous season if fewer than 10 this season), the goalie who was the starter in most of them; ties go to the starter of the most recent game. **Back-to-back rule:** if rest(T, g) = 0 and that goalie started T's previous game, use the goalie with the next most starts in those 10 games (if none, keep the same goalie). The actual starter of g is never used.
- **Goalie form** of goalie x before g: GSAx per shot = (sum over all earlier shots faced by x of xG - goals) / (n + K_s), n = number of those shots, **K_s = 3,000 pseudo-shots at 0** (fixed now: per-shot variance of goal minus xG about 0.08 divided by an assumed true spread across goalies of 0.005 goals per shot squared). Honest-xG shots only (2023-24 on). Shots of the goalie in every earlier game from 2023-24 on, no cap. Scaled x 100: goals saved above expected per 100 shots. A goalie with no earlier shots: 0.
- Column: `goalie_diff` = form(home likely starter) - form(away likely starter). Positive = home goalie better.
- Hand example: goalie faced 1,500 shots with 12.0 more xG than goals: 12 / 4500 x 100 = 0.267; away goalie with n = 0: 0 -> goalie_diff +0.267.
- Earlier events only: shots and starters of games before d. xG of a shot in game g itself is never in the form used for g.
- Live: `live/goalie_games.csv` already carries goalie, shots and xG per team-game.

## 9. Referee crew: NOT in this spec

Added only if A shows the crew is published before puck drop (W3-A1 part 2) AND it is added here before any run. Otherwise none.

## Limits said openly

Two columns for feature 3 and one-feature-one-column elsewhere mean a feature with two columns has two degrees of freedom against one 99.375% test. Features 4 and 5 need per-shot data that the live files do not yet carry (v7cand only). Neutral-site games use the home arena. About 2,600 games is small: most features will probably not pass a 99.375% range; that is the point of the rule.
