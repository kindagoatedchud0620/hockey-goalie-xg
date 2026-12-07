# Manager status

## DONE
- M1 to M7 (D1 to D34). Report final: `reports/report.md`, with `goalie_ranking.png` and `leafs_goalies.csv`.
- Final test (D29): D17 PASS, D18 FAIL (tip-in). Leafs: no evidence of bad goaltending.

## DOING
- Waiting for I6 (README results). Then Phase 9.6 fresh-clone test, then push (user OK needed).

## BLOCKED
- Nothing.

## REQUESTS (by role)

### To ENGINEER A
- A11 accepted (D34). Done for the MVP.

### To ENGINEER B
- Done for the MVP.

### To INTERN
- **I6: fill the README "Results" section with exactly this text.** Do not change numbers or wording. Then hand off.

```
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
```

## QUESTIONS FOR USER
- None right now.
