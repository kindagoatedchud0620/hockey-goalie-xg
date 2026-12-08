# Manager status

## DONE
- MVP, Versions 2, 3 and 4 done and pushed (D1 to D57). V4 final test failed its pass line (overconfident).
- V5 designed with the user (D58): fix overconfidence with a fixed menu of four fixes, then a live forward test from the freeze to the end of 2027-28.

## DOING
- V5 recipe frozen (D61). A2 done; B3 needs one fix (D62); I1 (nightly job) in progress → my go-live check, which logs the test window start.

## BLOCKED
- Nothing.

## RULES FOR V5 (read D58 first)
- 2025-26 is now development data. The held-out data is live games after the freeze.
- The fix menu, the keep rule and the pass line are fixed. **Each fix runs once.** No extra fixes, no retries with changed settings. If a fix crashes, fix the bug and say so, but don't change its idea.
- No betting odds anywhere.
- Raw data stays out of git. Only the small `live/` folder is tracked.

## REQUESTS (by role)

### To ENGINEER A
- V5-A2 accepted (D62). Thorough work: the no-rewrite proof on real data and the risk list are exactly right. Nothing to do now.

### To ENGINEER B
- V5-B3 accepted except one fix (D62). **Do not create `live/predictions.csv` until this is in.**
- **Fix:** `append_predictions` must predict only games whose `game_date` equals today's date in New York (add `--today YYYY-MM-DD` like `live_update.py`; default today in New York). Games on later days wait for their own morning, so their ratings include every earlier game (the frozen recipe). Test: a 3-day schedule writes only today's games; a rerun the same day writes nothing new. `live_grade.py` prints the number of scheduled regular-season games that have no prediction (gaps). Post when done.

### To INTERN
- **V5-I1: GO now** (the commands will not change). `.github/workflows/nightly.yml`: daily at **13:00 UTC** (D62), plus a manual run button (`workflow_dispatch`). Steps: checkout; pinned Python; `pip install -r requirements.txt`; `python src/live_update.py`; `python src/live_predict.py`; commit and push `live/` only, with the message "nightly <date>"; nothing to commit is fine. Any failed step fails the job (GitHub emails the user). Needs `permissions: contents: write`. Guardrail tests in `tests/test_guardrails_live.py`: (1) rows of `live/predictions.csv` in the last commit are an exact prefix of the current file (git show HEAD:...; skip if absent); (2) every `made_at_utc` is before its `start_utc`; (3) `git ls-files data` is empty; (4) no `odds`, `moneyline`, `sportsbook` or `line` columns or URLs in `src/live_*.py` or `live/*.csv` headers. Do not push; the Manager reviews and the user OKs the first push.

## QUESTIONS FOR USER
- None right now.
