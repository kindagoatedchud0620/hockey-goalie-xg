"""Model features. Only facts known before the shot. No ids of any kind (D12)."""
import pandas as pd

NUMERIC = ["distance", "angle", "rebound", "secs_since_last_event",
           "shooter_skaters", "defender_skaters", "score_diff", "shooter_is_home"]
CATEGORICAL = {
    "shot_type": ["wrist", "snap", "slap", "backhand", "tip-in", "deflected",
                  "wrap-around", "poke", "bat", "between-legs", "cradle", "other"],
    "last_event_type": ["faceoff", "shot-on-goal", "hit", "blocked-shot", "missed-shot",
                        "giveaway", "takeaway", "delayed-penalty", "stoppage", "other"],
}
# Leak guard: in the data every shot with a missing shot_type is a goal (48 of 48 in 2021-2024),
# so "missing" would reveal the answer. Fill with the most common type instead.
MISSING_SHOT_TYPE = "wrist"
FEATURES = NUMERIC + list(CATEGORICAL)
FORBIDDEN = {"goalie_id", "shooter_id", "shooting_team_id", "defending_team_id",
             "shot_id", "game_id"}
assert not FORBIDDEN & set(FEATURES)


def make_X(df, onehot=False):
    """Feature matrix. Category levels are fixed here, so train/valid always match.
    onehot=True for logistic regression; False gives pandas categories for LightGBM."""
    X = df[NUMERIC].astype(float).copy()
    df = df.assign(shot_type=df["shot_type"].fillna(MISSING_SHOT_TYPE))
    for col, levels in CATEGORICAL.items():
        v = df[col].where(df[col].isin(levels), "other")  # unseen or missing -> "other"
        X[col] = pd.Categorical(v, categories=levels)
    return pd.get_dummies(X, columns=list(CATEGORICAL), dtype=float) if onehot else X
