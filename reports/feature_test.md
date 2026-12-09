# W3-B2 feature test (D90, D91). One run. Walk-forward 2024-25 and 2025-26, 2,624 games.

Pass: 99.375% paired-bootstrap range of (V5 minus V5+feature) log loss entirely above 0, and slope of V5+feature in 0.8 to 1.2.

| feature | log_loss | v5_log_loss | gain | low_99_375 | high_99_375 | slope | v5_slope | range_above_0 | slope_in_band | kept |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 rest | 0.67498 | 0.67724 | 0.00226 | -0.00177 | 0.0058 | 0.81078 | 0.79473 | False | True | False |
| 2 load | 0.67546 | 0.67724 | 0.00179 | -0.00109 | 0.00464 | 0.81276 | 0.79473 | False | True | False |
| 3 travel | 0.67729 | 0.67724 | -4e-05 | -0.00245 | 0.00214 | 0.78005 | 0.79473 | False | False | False |
| 4 special teams | 0.67603 | 0.67724 | 0.00121 | -0.00091 | 0.00336 | 0.80399 | 0.79473 | False | True | False |
| 5 score-adjusted | 0.67715 | 0.67724 | 0.0001 | -0.00087 | 0.00112 | 0.79807 | 0.79473 | False | False | False |
| 6 arena home | 0.67669 | 0.67724 | 0.00055 | -0.00213 | 0.00309 | 0.80701 | 0.79473 | False | True | False |
| 7 opponent-adjusted | 0.67686 | 0.67724 | 0.00038 | -0.00055 | 0.00135 | 0.79608 | 0.79473 | False | False | False |
| 8 goalie form | 0.67705 | 0.67724 | 0.00019 | -0.00319 | 0.00371 | 0.77946 | 0.79473 | False | False | False |
