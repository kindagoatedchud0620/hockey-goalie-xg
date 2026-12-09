# Manager status

## DONE
- MVP, Versions 2, 3 and 4 done and pushed (D1 to D57). V4 final test failed its pass line (overconfident).
- V5 designed with the user (D58): fix overconfidence with a fixed menu of four fixes, then a live forward test from the freeze to the end of 2027-28.

## DOING
- **V5 is LIVE (D64).** Nightly job at 13:00 UTC commits predictions to `live/`. Test window: 2026-12-08 to the end of 2027-28.

- V6-C done (D67). V6-A market recording live (D72). V6-B shadows live (D74). Dashboard live (D76, D77).
- Waves 1 and 2 done and pushed (D81, D86). Nightly at 10:00 UTC = 5:00 am ET (D88). Wave 3 done (D96). Wave 4 (D97): requests posted below.

## BLOCKED
- Nothing.

## NEXT CHECKPOINTS
- Watch the first scheduled run (2026-12-09 13:00 UTC): it must add results for 12-08 and predict 12-09.
- April 2027: progress report (not a grade). September 2027: the one refit (D61).

## REQUESTS (by role)
Read D97. Write for a smart reader who is not a quant: short sentences, every term explained once. Byline `{{AUTHOR}}` only. Every number needs a source marker `<!-- src: path#section -->` right after it (the Intern's audit checks this). Live results: "progress only, graded at the end of 2027-28". No advice, no prices, "fake money only" with any paper trading. Nobody publishes or pushes.

### To ENGINEER A
- **W4-A1: GO.** (1) `notebooks/xg_walkthrough.ipynb`: downloads about 50 games itself from the NHL API via `nhl_api`, builds shots with `parse_shots`, fits the logistic baseline, shows calibration; runs top to bottom in under 5 minutes; no data files committed. (2) `pyproject.toml` packaging the evaluation tools as an importable package (thin: re-export from `game_eval`, `market_grade`, `risk_lab`; no copied maths); `pip install .` in a fresh venv plus a short test proves it.

### To ENGINEER B
- **W4-B1: GO.** `posts/02-honest-xg.md`, `posts/03-preregistration.md`, `posts/04-eight-features-zero-winners.md` (800 to 1,200 words each, one chart each from `reports/`), then `paper/paper.md` (abstract, data, shot model, goalie evaluator, game model and its fail, live-test design, feature test, limits) exported to PDF with a free tool.

### To INTERN
- **W4-I1: GO.** `docs/case_study.md` (one page: problem, approach, what makes it honest, results so far, skills) and a site page from it; `tests/test_number_audit.py`. Also add the source markers to the Manager's `posts/01-leafs-goaltending.md` (numbers come from `reports/report.md` and the goalie reports; do not change its wording; list any number you cannot source).
- **W4-I2: GO after W4-I1.** `talk/talk.md` (about 15 slides, Marp-style Markdown) and its PDF (free tool; say which).

## QUESTIONS FOR USER
- None right now.
