# Risk lab (D79 I). SIMULATED games only. PROGRESS ONLY: nothing here is a result about the live model.

Seed 42. 10,000 simulated seasons per case, 286 days of 7 games (about 2,002 games). Bankroll starts at 100. Bets as D68: EV above 3%, one side per game. Ruin = ends a day below 50.
The true win chances are the 2025-26 walk-forward predictions, resampled. The model is a calibrated partial-information model with a true edge of 0.005 or 0.01 (log loss over the constant baseline; a perfect model has 0.017). The market is simulated: a calibrated signal with edge 0.012 and an overround of 4.5% (assumed: fewer than 300 recorded rows).
If the market is better than the model, no sizing rule makes money: this lab shows how fast each rule loses, not a plan to win.

## Model edge 0.005 (1222 bets a season)

| rule | median final | 5% to 95% of final | ended below 100 | risk of ruin | median max drawdown |
|---|---|---|---|---|---|
| kelly_1/8 | 68.9 | 24.9 to 196.9 | 72% | 45.4% | 58% |
| kelly_1/4 | 31.7 | 4.1 to 257.3 | 82% | 82.4% | 86% |
| kelly_1/2 | 1.9 | 0.0 to 128.5 | 94% | 97.3% | 99% |
| kelly_full | 0.0 | 0.0 to 0.1 | 100% | 100.0% | 100% |
| flat_1pct | 73.4 | 37.9 to 143.1 | 78% | 24.6% | 45% |
| capped_1/4 | 54.6 | 17.0 to 180.8 | 80% | 61.4% | 66% |
| simul_1/4 | 38.2 | 6.3 to 246.2 | 80% | 78.5% | 82% |

## Model edge 0.01 (1119 bets a season)

| rule | median final | 5% to 95% of final | ended below 100 | risk of ruin | median max drawdown |
|---|---|---|---|---|---|
| kelly_1/8 | 134.8 | 55.2 to 329.6 | 30% | 8.2% | 38% |
| kelly_1/4 | 136.3 | 23.0 to 806.6 | 39% | 40.7% | 65% |
| kelly_1/2 | 58.2 | 1.6 to 2054.1 | 60% | 78.5% | 93% |
| kelly_full | 0.2 | 0.0 to 336.2 | 92% | 98.0% | 100% |
| flat_1pct | 107.8 | 57.5 to 201.5 | 42% | 4.3% | 31% |
| capped_1/4 | 117.5 | 39.7 to 335.2 | 41% | 21.2% | 48% |
| simul_1/4 | 137.3 | 26.8 to 692.7 | 38% | 36.2% | 61% |

## Sharpe (per bet) and deflated Sharpe, on ONE simulated season of each case (capped rule bets)

- edge 0.005: 1203 bets, Sharpe -0.004, 95% bootstrap range -0.060 to +0.053. After 428 tries (best Sharpe expected from luck alone +0.087): deflated Sharpe 0.00 (chance the true Sharpe is above 0).
- edge 0.01: 1054 bets, Sharpe +0.021, 95% bootstrap range -0.037 to +0.081. After 428 tries (best Sharpe expected from luck alone +0.093): deflated Sharpe 0.01 (chance the true Sharpe is above 0).

Shortcuts: fixed 7 games a day; ruin checked at day ends; simultaneous Kelly is a second-order approximation; the deflated Sharpe uses the null variance 1/(T-1) for the trials' Sharpe ratios; the market and its overround are assumed (see top).
