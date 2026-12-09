# Player and goalie props, calibration only (W3-B3, D90 3b). No prop odds; information only.

Walk-forward over 2024-25 and 2025-26: 94,456 skater-games, 5,240 starting goalie-games. Every rate uses earlier games only (history from 2023-24). `gap_vs_constant` = baseline (prior season's rate for the position group) minus model log loss, positive = model better; 95% range from resampling games (2,000, seed 42). `slope` = calibration slope, 1 = calibrated.

## Scorecard

| prop | rows | mean_predicted | actual_rate | log_loss | baseline_log_loss | slope | gap_vs_constant | gap_low | gap_high |
|---|---|---|---|---|---|---|---|---|---|
| skater shots at least 1 | 94456 | 0.7749 | 0.7295 | 0.5482 | 0.5812 | 1.2002 | 0.0329 | 0.0316 | 0.0342 |
| skater shots at least 2 | 94456 | 0.4605 | 0.4263 | 0.6217 | 0.6777 | 1.2419 | 0.056 | 0.0542 | 0.0578 |
| skater shots at least 3 | 94456 | 0.2225 | 0.2171 | 0.4625 | 0.5188 | 1.2442 | 0.0563 | 0.0546 | 0.058 |
| skater shots at least 4 | 94456 | 0.092 | 0.1006 | 0.2827 | 0.3235 | 1.1829 | 0.0408 | 0.0394 | 0.0423 |
| skater scores a goal | 94456 | 0.1428 | 0.1424 | 0.3821 | 0.3967 | 1.1218 | 0.0145 | 0.0138 | 0.0153 |
| goalie saves at least 20 | 5240 | 0.8666 | 0.7714 | 0.5574 | 0.543 | 0.7816 | -0.0144 | -0.0219 | -0.0072 |
| goalie saves at least 22 | 5240 | 0.7586 | 0.6643 | 0.6484 | 0.647 | 0.7277 | -0.0014 | -0.0083 | 0.0056 |
| goalie saves at least 24 | 5240 | 0.6203 | 0.5471 | 0.679 | 0.7003 | 0.865 | 0.0213 | 0.0147 | 0.0275 |
| goalie saves at least 26 | 5240 | 0.4691 | 0.4305 | 0.6651 | 0.6967 | 0.8711 | 0.0316 | 0.0246 | 0.0383 |
| goalie saves at least 28 | 5240 | 0.3261 | 0.3223 | 0.6068 | 0.6408 | 0.8948 | 0.034 | 0.027 | 0.0411 |
| goalie saves at least 30 | 5240 | 0.2078 | 0.2275 | 0.5172 | 0.5501 | 0.8969 | 0.0329 | 0.0252 | 0.0404 |
| goalie saves at least 32 | 5240 | 0.1213 | 0.1536 | 0.4166 | 0.44 | 0.8792 | 0.0234 | 0.0154 | 0.0313 |

## Notes

- Goalie saves: mean predicted 25.29, actual mean 24.41; actual variance 50.2 vs Poisson 25.3. If the actual variance is larger, the 'at least' tails are too thin.
- Skaters: dressed players include those who played very little; the model has no ice time, so low-minute players are over-predicted. That is the biggest known miss.
- Poisson counts, no home effect, no goalie skill in the saves model, no ice time: all stated shortcuts. Nothing here touches a live file or a price.
