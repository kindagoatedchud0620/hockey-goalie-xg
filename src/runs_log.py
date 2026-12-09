"""W2-B1 (D82 K94): append-only run log, reports/runs.csv. One line per training run: when, which script, its settings, its score, the commit.

  from runs_log import log_run
  log_run("game_xg_logit.py", {"W": 40, "K": 20}, {"log_loss": 0.669})

Called at the END of a script's real run, so it can never change a result. It never raises: a logging problem prints a warning and the
script goes on. Rows are only ever appended; an existing file with a different header is left alone (warning, nothing written).
Under pytest nothing is written to the real file (a test passes its own path, or sets RUNS_CSV).
"""
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DEFAULT = ROOT / "reports" / "runs.csv"
COLS = ["date_utc", "script", "settings", "score", "git_commit", "git_dirty"]


def _clean(x):
    if isinstance(x, dict):
        return {str(k): _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else round(float(x), 6)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.bool_,)):
        return bool(x)
    return x


def _git():
    try:
        sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
        dirty = bool(subprocess.run(["git", "status", "--porcelain", "--untracked-files=no", "src"], cwd=ROOT, capture_output=True, text=True,
                                    check=True).stdout.strip())
        return sha, dirty
    except Exception:
        return "unknown", ""


def log_run(script: str, settings: dict, score: dict, path=None, now=None):
    """Append one row. Returns the row as a dict, or None if nothing was written."""
    try:
        path = Path(path or os.environ.get("RUNS_CSV") or DEFAULT)
        if path == DEFAULT and "PYTEST_CURRENT_TEST" in os.environ:
            return None
        sha, dirty = _git()
        row = {"date_utc": (now or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ"), "script": script,
               "settings": json.dumps(_clean(settings), sort_keys=True), "score": json.dumps(_clean(score), sort_keys=True),
               "git_commit": sha, "git_dirty": dirty}
        if path.exists() and list(pd.read_csv(path, nrows=0).columns) != COLS:
            print(f"warning: {path} has a different header; run not logged", file=sys.stderr)
            return None
        path.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame([row], columns=COLS).to_csv(path, mode="a", header=not path.exists(), index=False)
        return row
    except Exception as e:  # logging must never break a training run
        print(f"warning: run not logged ({e})", file=sys.stderr)
        return None
