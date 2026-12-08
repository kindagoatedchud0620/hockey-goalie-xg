# Hockey Goalie xG

A shot-probability (xG) model for NHL shots on goal, plus a league-wide goalie evaluator (goals saved above expected). It answers one question: is Leafs goaltending bad, or just unlucky?

## Folder layout

```
src/        pipeline scripts (download, parse, check, train, calibrate, evaluate, goalie_eval)
data/       raw and processed data (not in git)
reports/    plots and report.md
tests/      small tests
docs/       spec, phase plan, team docs
```

## Setup

Use a virtual environment so the pinned packages stay separate from the rest of your system.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Run the tests:

```bash
pytest
```

## How to run

```bash
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
python src/download_games.py      # 6,560 games into data/raw/ (resumable; rerun if it stalls)
python src/parse_shots.py         # data/processed/shots.parquet
python src/check_shots.py         # sanity check
python src/train_models.py        # validation 2024, predictions.parquet
python src/write_oos.py           # honest predictions for 2023 and 2024
python src/final_test.py --rehearsal   # repeats the validation numbers; never loads 2025
python src/final_test.py --reproduce    # rebuilds the 2025 predictions and checks they match final_test.txt exactly
python src/goalie_eval.py         # goalie table and Leafs tables
pytest
```

The final test on 2025-26 was run once. `--reproduce` rebuilds its predictions and stops if any number differs from `reports/final_test.txt`.

## Results

**Is Leafs goaltending bad, or just unlucky?** No evidence it was bad. Over 2023-24 to 2025-26, Toronto's goalies saved about 18 goals more than an average goalie would have on the same shots (95% range: -30 to +66). Every Leafs goalie-season's range includes league average.

| | |
|---|---|
| Shots modelled | 389,191 shots on goal, 2021-22 to 2025-26 |
| Final model | LightGBM + isotonic calibration (split by rebound) |
| Held-out 2025-26 ECE | 0.0059 (pass line 0.010: pass) |
| Held-out 2025-26 AUC | 0.759 |
| Slice check (every slice within 2 points) | Fail: tip-ins over-predicted by 4.0 points |
| Goalie-seasons ranked | 193 (500+ shots); 3 clearly above average, 0 clearly below |

![Goalie ranking](reports/goalie_ranking.png)

Full write-up, including limits: [reports/report.md](reports/report.md).

![The shot flood: Leafs vs an average team, 2025-26](reports/shot_flood.gif)

Short reads: [article.md](article.md) (the Leafs story, for fans) · [case-study.md](case-study.md) (approach and lessons).

**Version 2:** a shooter-skill feature did not pass its pre-set rule (report section 8). Against MoneyPuck, our model scores shots less sharply but is about as well calibrated, and the goalie rankings agree closely; no Leafs verdict changes (section 9). MoneyPuck data: source MoneyPuck.com.

**Version 4 (game win probability, first step to a moneyline model):** the chosen model beat the home-team baseline on average but failed its pre-set pass line on the held-out 2025-26 season (overconfident, calibration slope 0.74). Not ready for betting. Report section 12.

## Limits

- **Noise is big.** One season is about 2,400 shots per team; luck alone moves a team by roughly ±27 goals. A real gap of 10 to 15 goals a season would not show up.
- **One calibration slice failed:** the model over-rates tip-ins by about 4 points on 2025-26 (tip-in goal rates fell every season).
- **Drift:** goal rates change year to year, and each season's model learns from earlier ones.
- **No tracking data:** no screens, passes before the shot, or goalie position. Public play-by-play has a ceiling.
- **Goalie rankings cover 2023-24 to 2025-26 only:** earlier seasons have nothing before them to predict them honestly.

Full list: [reports/report.md](reports/report.md#7-what-could-be-wrong-limits).

## More

- Spec: `docs/hockey-goalie-xg-spec.md`
- Phase plan: `docs/hockey-goalie-xg-plan.md`
