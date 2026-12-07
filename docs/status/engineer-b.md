# Engineer B status

## DONE
- Read: CLAUDE.md, spec, plan, api-field-notes, role prompts.
- B1: time-split proposal written (below). Waiting for Manager.

## DOING
- Nothing. Waiting for approval of B1 in docs/DECISIONS.md.

## BLOCKED
- docs/TEAM.md, docs/TASKS.md, docs/DECISIONS.md do not exist yet. I cannot read data contracts 1 and 2 or the exact B1-B10 task text.
  I used the plan's "shots table columns" as the input contract. Output contract (predictions.parquet) is unknown to me.

## B1: TIME-SPLIT PROPOSAL (needs Manager approval)

Real `data/processed/shots.parquet` already exists. Shots per season: 21-22 = 82,498; 22-23 = 81,508; 23-24 = 78,994; 24-25 = 73,666; 25-26 = 72,525 (held out, not touched, only counted).
Season column is int like `20252026`. "Held-out season 2025" = `20252026`.

| Slice | Season(s) | Shots | Job |
|---|---|---|---|
| TRAIN | 20212022, 20222023 | ~164k | fit logistic + LightGBM |
| CALIBRATE | 20232024 | ~79k | fit isotonic on LightGBM scores only |
| VALIDATE | 20242025 | ~74k | all reported metrics, plots, slice checks, pass-line choice |
| HELD-OUT | 20252026 | ~73k | one final test, after pass line is in DECISIONS.md |

Why this shape:
- Each slice is later in time than the one before. No season in two slices. No shuffling.
- Whole seasons, not date cuts, so no game is split across slices.
- Validation is separate from calibration slice, so isotonic is not graded on the data it learned from.
- Goal rate drifts up each season (about 9.3% to 10.0% in the dev seasons). Whole-season gaps make the validation test honest about drift. Held-out is one more step ahead, so expect similar drift there.

Choices I want the Manager to confirm (my recommendation first):
1. Final test uses the SAME fitted models. No refit on train+calib+validate. Simple, and the one-shot test stays clean. (Alt: refit on all four dev seasons for the final test. More data, but then the final model was never validated.)
2. LightGBM settings: choose by forward-chaining INSIDE train only (fit 21-22, check 22-23), then refit on both train seasons with fixed rounds. No early stopping on calibrate or validate slices.
3. ECE: 10 equal-count bins (quantile bins), because most shots are low probability and equal-width bins would be nearly empty at the top.
4. Features (from the plan): distance, angle, shot_type, rebound, secs_since_last_event, last_event_type, shooter_skaters, defender_skaters, score_diff, shooter_is_home. NOT: goalie_id, shooter_id, shooting_team_id, defending_team_id, any id.
   Note: `shooter_is_home` is a team-side flag, not an identity. Keeping it. Tell me if you disagree.

Alternative considered: train on 3 seasons, calibrate on first half of 24-25, validate on second half. More training data, but half-season slices are small and seasonal (trade deadline, playoff push) so I do not recommend it.

## QUESTIONS (for Manager)
- Approve split above? Approve choices 1 to 4?

## REQUESTS
- Manager: please create/commit docs/TEAM.md, docs/TASKS.md, docs/DECISIONS.md so I can follow data contract 2 (predictions.parquet) exactly.
- Manager: tell me when to switch B2 from fixture to the real shots.parquet. (It exists now. Do I use it for dev slices only? I plan to load it and drop 20252026 right at read time.)
