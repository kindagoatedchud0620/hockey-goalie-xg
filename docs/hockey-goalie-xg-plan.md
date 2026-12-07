# Hockey Goalie xG Project: Phase Plan

Built with the 9-step planning guide: goal, user stories, data models, MVP, wireframe, future, packaging, stack, dev process.

Me explain simple. Cave rule: plan first, code second. One hour of plan save days of code.

**How to use this file:** Phases 1 to 8 are the thinking (mostly done already). Phase 9 is the building, split into sub-phases. Tick the boxes as you go.

---

## Phase 1: Goal (why, who, what is valuable)

**Why make this?**
1. Most important: model must be as **accurate** as possible. Accurate means **calibrated**: when model says 8%, about 8 of 100 such shots go in.
2. Next: a **portfolio and resume** project.
3. Last: answer own question: **is Leafs goaltending bad, or just unlucky?**

**Who is it for?**
- Main reader: someone looking at your resume (university applications, summer job and internship applications). They have two minutes. They must see a clean repo, honest plots, a clear answer.
- Second reader: you, a Leafs fan.

**What makes it valuable?**
- Probabilities are honest (calibration plot proves it).
- Anyone can clone the repo, run it, get the same numbers.
- Goalie ranking says how sure it is (uncertainty), not just a naked number.

**Because the goal is accuracy and resume, we choose:** clean tested code and honest checks over fancy tricks.

- [ ] Goal written down and still true

---

## Phase 2: User stories (what can a reader do?)

Keep simple. No tech words here.

**MVP stories (must have):**
1. Reader can **clone the repo and run the pipeline** to rebuild all the numbers.
2. Reader can **see a shot table** with one row per shot on goal for 5 seasons.
3. Reader can **see the calibration plot** on the held-out season.
4. Reader can **compare three models** (logistic, boosting, boosting plus recalibration) on the same checks.
5. Reader can **see calibration by slice** (shot type, distance, rebound, strength).
6. Reader can **see every NHL goalie ranked** by goals saved above expected (GSAx).
7. Reader can **see how sure** the ranking is (uncertainty range per goalie).
8. Reader can **see where each Leafs goalie lands** in the league over the 5 seasons.
9. Reader can **read a short report** that answers "bad or unlucky?"
10. Reader can **read the README** and know what the project is in one minute.

**Version 2 stories (nice to have, after MVP):**
11. Reader can see if **shooter skill** makes calibration better.
12. Reader can see how my model **compares to MoneyPuck**.

**Version 3 stories (later):**
13. Reader can see **goalie vs defense split** (goalie saves vs shot quality allowed).
14. Reader can see a **hierarchical model** and whether rankings change.
15. Reader can watch a **Blender 3D sim** driven by the model's numbers.
16. Reader can read a **published article** about the Leafs result.

- [ ] Stories reviewed, nothing important missing

---

## Phase 3: Data models (what data, how it connects)

All software just moves data around. Get data right first.

```
RAW GAME FILE          one JSON per game (data/raw/{gameId}.json)
      |
      v   (parse + filter)
SHOTS TABLE            one row per shot on goal (data/processed/shots.parquet)
      |
      v   (model)
PREDICTIONS TABLE      one row per shot: p_logreg, p_boost, p_boost_calibrated
      |
      v   (add up by goalie and season)
GOALIE-SEASON TABLE    one row per goalie per season
      |
      v
REPORT + PLOTS
```

**Shots table: columns**
- ids: `shot_id` (add: game id plus running number), `game_id`, `season`, `game_date`
- time: `period`, `game_seconds`
- answer to predict: `is_goal`
- features: `shot_type`, `distance`, `angle`, `rebound`, `secs_since_last_event`, `last_event_type`, `shooter_skaters`, `defender_skaters`, `score_diff`, `shooter_is_home`
- kept for later, **never a model feature**: `goalie_id`, `shooter_id`, `shooting_team_id` (also add `defending_team_id` so we know which team a goalie played for)

**Goalie-season table: columns**
- `goalie_id`, `season`, `team`, `shots_faced`, `goals_against`, `expected_goals_against`
- `gsax_raw` (expected minus actual), `gsax_shrunk` (after empirical Bayes), `interval_low`, `interval_high`, `league_rank`

**How they connect:**
- One game has many shots.
- One goalie faces many shots.
- Goalie-season table is just the shots added up, grouped by goalie and season.

**Rules baked into the data:**
- Shots on goal only. Empty-net, shootout and penalty shots removed.
- Score and rebound are measured **before** the shot, never after (no peeking at the answer).
- Goalie id never goes into the model, or model eats the goalie's skill and evaluator has nothing left to measure.

- [x] Columns match what the parse script produces; `shot_id` and `defending_team_id` added

---

## Phase 4: MVP (be ruthless, cut half)

**Ask for each feature: does the project work without it? If yes, cut it from MVP.**

**IN the MVP:**
- Shots table for 5 seasons (latest full season held out)
- Logistic baseline, gradient boosting, recalibrated boosting
- Calibration test on the held-out season (plus slice checks)
- Goalie ranking with empirical Bayes uncertainty, league-wide
- Leafs section
- README and short report

**CUT from MVP (come back later):**
- Shooter-skill experiment (Version 2)
- MoneyPuck comparison (Version 2)
- Goalie vs defense split (Version 3)
- Hierarchical model (Version 3)
- Blender sim, web page, article (Version 3)

**MVP done when:**
- [x] `shots.parquet` exists and passes the sanity check
- [x] Calibration **pass line** written down **before** touching the held-out season
- [x] Held-out season tested **once**
- [x] Goalie table and Leafs results exist
- [x] Someone else can clone and run it

**Scope guard:** new idea shows up? Write it in Version 3 list. Do not build it now.

---

## Phase 5: Stupid simple wireframe (paper sketch)

No fancy tool. Ugly boxes on paper is fine. Here is the sketch.

**Pipeline sketch:**
```
[download] -> [parse] -> [features] -> [train 3 models] -> [calibrate]
                                                             |
                          [Leafs result] <- [goalie ranking] <- [test on held-out season]
```

**Report page sketch (top to bottom):**
```
+----------------------------------------+
| Title + one-sentence answer            |
+----------------------------------------+
| 1. The question (Leafs goaltending)    |
+----------------------------------------+
| 2. Data (5 seasons, what was removed)  |
+----------------------------------------+
| 3. Model ladder: 3 models, table       |
+----------------------------------------+
| 4. CALIBRATION PLOT (the main picture) |
|    + slice plots                       |
+----------------------------------------+
| 5. Goalie ranking (dots + ranges)      |
+----------------------------------------+
| 6. Leafs goalies highlighted           |
+----------------------------------------+
| 7. What could be wrong (limits)        |
+----------------------------------------+
```

Paper cheap, code expensive. Draw first.

- [ ] Sketched on paper (or tick when reading this counts)

---

## Phase 6: Future of the project (before picking tools)

**What kind of project is this?**
- A resume and portfolio project. No users, no traffic, no scaling.
- You will return to it and add Version 2 and 3 later, so it must stay clean.

**Decisions today that matter in six months:**
- Pipeline is **reproducible**: one command per stage, fixed random seeds, pinned package versions.
- Time-based splits only. Held-out season untouched until the end.
- No goalie id in model. Ever.
- Spend **no money**. All tools free (no paid hosting or subscriptions).

**Do not over-engineer:** no database, no server, no web framework. Parquet files on disk are enough.

- [ ] Agreed this is a local, free, reproducible project

---

## Phase 7: Packaging (what shape is the project?)

**Shape:** a **Python data pipeline run from the terminal**, plus a **written report**.

- No backend, no frontend, no browser extension, no app.
- Folder idea:
```
hockey-goalie-xg/
  README.md
  requirements.txt
  .gitignore
  src/
    download_games.py
    parse_shots.py
    check_shots.py
    train_models.py
    calibrate.py
    evaluate.py
    goalie_eval.py
  data/            (not in git)
  reports/
    report.md      (plots saved here)
  tests/
```
- Later, **Blender sim** is a separate add-on that reads the model's numbers. A Blender render is a pre-made picture or video. A live click-around version would need export to the web. Decide after results exist.

- [x] Folder layout created

---

## Phase 8: Pick the stack (simplest tools that do the job)

Pick tools **after** plan, not before.

| Job | Tool | Why |
|-----|------|-----|
| Language | Python | You know it; data science standard |
| Get data | `requests` | Simple HTTP |
| Tables | `pandas`, `numpy`, `pyarrow` | Fast tables; parquet files |
| Baseline model + calibration | `scikit-learn` | Logistic regression, isotonic calibration, metrics |
| Main model | `LightGBM` (or XGBoost) | Strong on tables, handles interactions |
| Plots | `matplotlib` | Calibration plots, ranking plots |
| Empirical Bayes | plain `numpy` / `scipy` | Closed-form, no heavy library |
| Hierarchical model (Version 3) | `PyMC` or Stan | Only if time, only for comparison |
| Version control | `git` + GitHub (free) | Public repo is the deliverable |

**Add to `requirements.txt` when needed:** `scikit-learn`, `lightgbm`, `matplotlib`, `scipy`.

**Can I deploy it?** Yes: push to a public GitHub repo with a good README. No hosting needed. (A free GitHub Pages page for the report is optional later.)

**Rule:** use tools you already know. Learn new ones only if learning is the goal. PyMC waits for Version 3.

- [x] Stack agreed, `requirements.txt` up to date

---

## Phase 9: Development process (build in small tested steps)

Small bit of code, test it, then next step. No giant untested pile.

### 9.1 Project skeleton (Week 1)
- [x] Project folder, `.venv`, `requirements.txt`, `git init`, `.gitignore` (`data/`, `.venv/`)
- [x] Empty `README.md` with the one-sentence goal
- [x] First commit

### 9.2 Data layer (Week 1) **get data right before anything uses it**
- [x] Run `inspect_one_game.py`: confirm field names (`xCoord`, `situationCode`, `homeTeamDefendingSide`, and so on)
- [x] Download all games (`download_games.py`, about 6,560 files, resumable)
- [x] Parse to `shots.parquet` (`parse_shots.py`)
- [x] Add `shot_id` and `defending_team_id`
- [x] Sanity check passes (`check_shots.py`): about 9% goal rate each season, closer shots score more, rebounds score more, few missing values
- [x] Commit. **Push to GitHub now** (deploy early, even though project is unfinished)

### 9.3 Baseline model (Week 2)
- [x] Time-based split: older seasons for training, a later slice for calibration fitting, latest full season locked away
- [x] Logistic regression on the baseline features
- [x] Metrics: log loss, Brier score, AUC, expected calibration error
- [x] First reliability plot on a **validation slice** (not the locked season)
- [x] Commit

### 9.4 Boosting and recalibration (Week 2)
- [x] LightGBM model
- [x] Isotonic (or Platt) calibration fitted on the separate calibration slice
- [x] Slice checks: shot type, distance band, rebound vs not, strength state
- [x] **Write the calibration pass line into the plan BEFORE the final test**
- [x] Test on the locked season **once**
- [x] Commit

### 9.5 Goalie evaluator (Week 3)
- [x] Add up expected goals against per goalie per season
- [x] GSAx = expected minus actual
- [x] Empirical Bayes shrinkage toward league average, with uncertainty ranges
- [x] Pick minimum-shots cutoff after looking at shot counts
- [x] League-wide ranking
- [x] Leafs goalies: league position and whether range is clearly below average or just overlaps it (seasons 2023 to 2025, D23)
- [x] Commit

### 9.6 Report and README (Week 4)
- [x] Save plots to `reports/`
- [x] Write `report.md` following the Phase 5 sketch
- [x] README: what it is, how to run it, key result, limits
- [x] Fresh-clone test: new folder, clone, run, same numbers
- [x] Commit and push. **MVP done.**

### 9.7 Version 2: experiments (Week 4 if time)
- [x] Shooter-skill feature built only from each shooter's past shots (no future leak). Report if calibration improves.
- [x] MoneyPuck comparison: used as a yardstick only, never training input, converted to shots-on-goal footing. Bonus, not required.

### 9.8 Version 3: later
- [ ] Goalie vs defense split
- [ ] Hierarchical model, check if rankings change
- [ ] Blender 3D sim (decide: pre-rendered video or web export)
- [ ] Published article

### Tests to write (small and few)
- [x] `goalie_id` is not in the model's feature list
- [x] Splits are by time (no season appears in both train and test)
- [x] Score and rebound features use only events **before** the shot
- [x] Calibration function returns near-diagonal on fake perfectly-calibrated data

---

## Guardrails (keep these taped to the cave wall)
- No goalie identity in the model.
- Time-based splits only. No random shuffling across seasons.
- Held-out season touched once.
- Pass line fixed before the final test.
- New idea? It goes on the Version 3 list, not into the MVP.
- Spend no money.
