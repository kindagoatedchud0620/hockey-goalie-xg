# In-game win curves and the goalie-pull optimizer (W3-B4, D90 3c). Display / research only.

## Win curve: choice on 2025-26 (fit 2021-22 to 2024-25), 78,720 minute marks

| candidate | log_loss | slope |
|---|---|---|
| poisson | 0.51745 | 0.972 |
| table | 0.51824 | 0.992 |
| constant (home win rate) | 0.69217 |  |

Rule fixed before the scores: lower log loss is used. **Used: poisson.** Final curve refitted on all five seasons. Home win rate of games tied after regulation: 0.524.

P(home wins) by minute and goal lead (the displayed curve):

| minute | lead -3 | lead -2 | lead -1 | lead +0 | lead +1 | lead +2 | lead +3 |
|---|---|---|---|---|---|---|---|
| 0 | 0.1306 | 0.2349 | 0.376 | 0.5375 | 0.693 | 0.819 | 0.9054 |
| 10 | 0.1112 | 0.2147 | 0.3624 | 0.5363 | 0.7034 | 0.8347 | 0.9197 |
| 20 | 0.0884 | 0.1886 | 0.3438 | 0.5346 | 0.7177 | 0.8548 | 0.9365 |
| 30 | 0.0588 | 0.1493 | 0.3119 | 0.5297 | 0.7387 | 0.8826 | 0.9568 |
| 40 | 0.0301 | 0.1011 | 0.2654 | 0.5244 | 0.7727 | 0.9186 | 0.9773 |
| 50 | 0.0093 | 0.05 | 0.1968 | 0.5185 | 0.8259 | 0.9578 | 0.9925 |
| 55 | 0.0032 | 0.0255 | 0.1467 | 0.5187 | 0.8703 | 0.9784 | 0.9975 |
| 59 | 0.0001 | 0.0035 | 0.058 | 0.5233 | 0.951 | 0.9973 | 0.9999 |

## Goalie pull (rates from real empty-net spells)

Empty-net rates (per second, pulled team): all qualifying spells 6,114 (348075 s): goals for 0.00240, goals against 0.00685; spells of 30 s or more 3,741: for 0.00153, against 0.00437. Normal play (per team, last 10 minutes, no empty net): 0.00072.

Best pull time with 10 minutes left (kept pulled to the end), all spells:

| deficit | best_pull_at_sec_left | exp_points | exp_points_never | gain | p_tie_or_win | p_tie_or_win_never |
|---|---|---|---|---|---|---|
| 1 | 0 | 0.4428 | 0.4428 | 0.0 | 0.2758 | 0.2758 |
| 2 | 10 | 0.1083 | 0.1083 | 0.0 | 0.0684 | 0.0685 |
| 3 | 290 | 0.0193 | 0.0128 | 0.0065 | 0.012 | 0.0082 |

Same, spells of 30 seconds or more only (sensitivity):

| deficit | best_pull_at_sec_left | exp_points | exp_points_never | gain | p_tie_or_win | p_tie_or_win_never |
|---|---|---|---|---|---|---|
| 1 | 0 | 0.4428 | 0.4428 | 0.0 | 0.2758 | 0.2758 |
| 2 | 0 | 0.1083 | 0.1083 | 0.0 | 0.0685 | 0.0685 |
| 3 | 280 | 0.0147 | 0.0128 | 0.0019 | 0.0093 | 0.0082 |

What teams really do (spells of 30 s or more):

| deficit | median_seconds_left | spells |
|---|---|---|
| 1 | 104.0 | 1808 |
| 2 | 152.0 | 1538 |
| 3 | 251.0 | 418 |

**Reality check (trailing at the 50-minute mark; share tied or ahead at the end of regulation).** Version 1 (one normal goal rate for both teams) FAILED it: it under-predicted how often trailing teams tie (see the table below). Version 2 (used) only changes the normal-play rates to the trailing and the leading team's own rates by deficit, measured in minutes 50 to 56 (before pulls are common). Version 2 was built AFTER seeing version 1 fail; both are shown.

Version 1:

| deficit | games | real_tie_or_win | model_never_pull | model_pull_at_real_median |
|---|---|---|---|---|
| 1 | 2198 | 0.318 | 0.2487 | 0.2067 |
| 2 | 1488 | 0.084 | 0.0488 | 0.0515 |
| 3 | 891 | 0.0123 | 0.0067 | 0.0114 |

Version 2 (used):

| deficit | games | real_tie_or_win | model_never_pull | model_pull_at_real_median |
|---|---|---|---|---|
| 1 | 2198 | 0.318 | 0.2758 | 0.2223 |
| 2 | 1488 | 0.084 | 0.0685 | 0.0615 |
| 3 | 891 | 0.0123 | 0.0082 | 0.012 |

Version 1 best pull times (for the record):

| deficit | best_pull_at_sec_left | exp_points | exp_points_never | gain | p_tie_or_win | p_tie_or_win_never |
|---|---|---|---|---|---|---|
| 1 | 0 | 0.3974 | 0.3974 | 0.0 | 0.2487 | 0.2487 |
| 2 | 110 | 0.083 | 0.0765 | 0.0065 | 0.0521 | 0.0488 |
| 3 | 330 | 0.0185 | 0.0104 | 0.0081 | 0.0115 | 0.0067 |

Normal rates by deficit (trailing, leading; goals per second): {1: (0.00078, 0.00064), 2: (0.00087, 0.00068), 3: (0.00079, 0.00078)}.

## Limits

Constant rates; no team strength, penalties or ice time; the pulled rates come from the pulls teams really chose (mostly under 3 minutes left), so a pull earlier than that is extrapolation; extra-attacker moments on a delayed penalty are inside the all-spells rates; a pulled team that regains the puck and then returns the goalie is treated as pulled to the end. Information only: not a model of any team's decision.
