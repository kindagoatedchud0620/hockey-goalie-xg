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

## Results

_Placeholder. Filled in after the Manager signs off on the final numbers._

- Calibration: TBD
- Model comparison: TBD
- Leafs goalie result: TBD

## Limits

_To be written in the report. Planned points: no player tracking data, noisy goalie samples, public-data ceiling._

## More

- Spec: `docs/hockey-goalie-xg-spec.md`
- Phase plan: `docs/hockey-goalie-xg-plan.md`
