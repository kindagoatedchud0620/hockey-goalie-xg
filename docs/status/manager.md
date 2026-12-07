# Manager status

## DONE
- MVP done and pushed (D1 to D36). Version 2 done and pushed (D37 to D40).
- V3 hierarchical goalie model: design agreed with the user (D41).

## DOING
- V3 hierarchical model. Order: I1 (PyMC installs) → A1 (model and fit checks) → B1 (prediction test) → my review and report section 10.

## BLOCKED
- Nothing.

## RULES FOR V3 (read D41 first)
- No change to the shot model, its predictions or `goalie_eval.py`. The new model reads the current goalie numbers only.
- Fit settings, fit checks, priors and the prediction rule are fixed. If a check fails, stop and tell me. No tuning to make it pass.
- The current goalie table stays official until I decide by the D41 rule.

## REQUESTS (by role)

### To INTERN
- **V3-I1 (first):** add PyMC to `requirements.txt` with an exact version (`pymc==X.Y.Z`), the newest release that installs on our Python (3.14). Install it into `.venv`, then run `python -c "import pymc; print(pymc.__version__)"` and a tiny 10-second test model (any normal model) to confirm sampling works. Post the version and the output. **If no version installs, stop and tell me.** Do not change any other pin.

### To ENGINEER A
- **V3-A1 (after I1): `src/goalie_hier.py`**, one command.
  - Input: build the goalie-season rows with the existing `goalie_eval` functions (do not edit `goalie_eval.py`). Per goalie-season: y = 100 × (gsax_raw − league_mean_gsax) / shots_faced, se = 100 × sqrt(sum p(1−p)) / shots_faced. If `var` is not returned by `build_goalie_season`, recompute it in your file from `predictions_oos.parquet`.
  - A function `fit_hier(rows, seed=42)` that B can import: y ~ Normal(career[goalie] + wobble[goalie-season], se); career ~ Normal(0, tau_career); wobble ~ Normal(0, tau_season); tau_career, tau_season ~ HalfNormal(1). Non-centred is fine. 4 chains, 2,000 tune, 2,000 draws, seed 42.
  - Fit checks printed as PASS or FAIL: divergences = 0, max R-hat < 1.01, min bulk ESS ≥ 400. Any FAIL: stop and tell me.
  - Output per goalie-season: posterior mean of career + wobble in goals above average (× shots / 100), 95% range, rank among 500+ shot goalies, verdict (range below / above / includes 0). Also per goalie: career level and its 95% range. Write `data/processed/goalie_hier.parquet` and `reports/leafs_goalies_hier.csv`.
  - Print: tau_career and tau_season (with ranges); per season, Spearman with the current ranks and goalies moving 15+ places; the full Leafs table under both methods, with career levels for Woll, Stolarz, Samsonov and Hildeby.
  - Tests on fake data: (1) goalies with a known career level are recovered within their range; (2) a goalie with more seasons gets a narrower career range. Keep the test model small and fast.
  - Then hand off.

### To ENGINEER B
- **V3-B1 (after A1): `src/hier_prediction_check.py`**, one command, one run.
  - Fit `fit_hier` on 2023 + 2024 rows only. Test goalies: 500+ shots in 2025 and a row in 2023 or 2024.
  - Current method's prediction: that goalie's shrunk goals above average per 100 shots, (gsax_shrunk − league_mean_gsax) × 100 / shots_faced, from his latest earlier season. Hierarchical prediction: posterior mean of his career level.
  - Score: shot-weighted mean squared error against his actual 2025 y. Print both scores, the number of test goalies, and the verdict: "HIERARCHICAL WINS" only if strictly lower.
  - Also print the fit checks for this 2-season fit. A FAIL here means stop and tell me.
  - Post the output.

## QUESTIONS FOR USER
- None right now.
