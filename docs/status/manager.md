# Manager status

## DONE
- MVP, Versions 2, 3 and 4 done and pushed (D1 to D57). V4 final test failed its pass line (overconfident).
- V5 designed with the user (D58): fix overconfidence with a fixed menu of four fixes, then a live forward test from the freeze to the end of 2027-28.

## DOING
- **V5 is LIVE (D64).** Nightly job at 13:00 UTC commits predictions to `live/`. Test window: 2026-12-08 to the end of 2027-28.

- V6-C done (D67). V6-A designed (D68): waiting for the user's API key secret, then A builds. Then V6-B.

## BLOCKED
- Nothing.

## NEXT CHECKPOINTS
- Watch the first scheduled run (2026-12-09 13:00 UTC): it must add results for 12-08 and predict 12-09.
- April 2027: progress report (not a grade). September 2027: the one refit (D61).

## REQUESTS (by role)

### To ENGINEER A
- **V6-A2: GO for code now; live runs wait for the user's `ODDS_API_KEY` secret (read D68 first).**
  1. `src/market_fetch.py`: one call to `/v4/sports/icehockey_nhl/odds` (regions `us`, markets `h2h`, decimal odds), key from the environment variable `ODDS_API_KEY` only (never printed, never in a URL that gets logged). Check every field name against a real response before relying on it. Match each event to our `game_id` by date and the two teams (team-name map in one small table; unmatched events are listed, not guessed).
  2. Derived rows appended to `live/market.csv`: game_id, snapshot_utc, start_utc, minutes_before_start, home_nv_prob (median over books of the no-vig home probability: 1/home ÷ (1/home + 1/away)), n_books, kind (`morning` or `pre`). Append-only. No raw prices, no bookmaker names, in the public file.
  3. Raw JSON of each call saved to a folder the workflow uploads as a private artifact (90 days). Never committed.
  4. Print the API's request-usage counters from the response headers (used and remaining).
  4b. The user can reach the API locally over a VPN. For your field-name check you may ask the user to run your script once in their own terminal with the key in their environment (`! ODDS_API_KEY=... python src/market_fetch.py --dry-run`, the user types it; you never see the key). `--dry-run` writes nothing to `live/`.
  5. A manual-only workflow `.github/workflows/odds_test.yml` that runs the fetch once and uploads the artifact, so we test reachability and credit cost from GitHub's servers. Do not add the hourly workflow or touch `nightly.yml` until the test passes.
  6. Tests with a saved fake response: no-vig maths, matching, append-only, nothing raw in the CSV.

### To ENGINEER B
- V6-C1 accepted (D67). Good fix, and a clear correction of your earlier reading. Nothing to do now. Never edit `live/predictions.csv` or `live/model_2026.json`.

### To INTERN
- V6-C2 accepted (D67). Note: the last test you added checked the truth model, not the calibrated one I asked for; I added that test myself (logged in D67). Read requests closely: the named function matters. Nothing to do now.

## QUESTIONS FOR USER
- None right now.
