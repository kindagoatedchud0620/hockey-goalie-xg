"""D22: the one dev-only try. Validation 2024 only. Prints both results and the keep-or-drop verdict."""
import sys
import pandas as pd
sys.path.insert(0, "src")
from evaluate import ece, slice_table
from split import load_dev, validation_split
from train_models import run_recipe

train, calib, valid = validation_split(load_dev())
y = valid["is_goal"]
res = {}
for name, grouped in (("pooled", False), ("grouped", True)):
    p = run_recipe(train, calib, grouped=grouped)(valid)["p_boost_cal"]
    t = slice_table(valid, p)
    res[name] = (ece(y, p), t[t.n >= 2000].set_index(["slice", "value"]))
pd.set_option("display.width", 140)
for name, (e, t) in res.items():
    print(f"\n{name}: ECE {e:.5f}"); print(t.round(4).to_string())
e, t = res["grouped"]
reb = t.loc[("rebound", "rebound"), "gap"]
keep = abs(reb) <= 0.02 and e <= 0.010
print(f"\nrebound gap {reb:+.4f} (<= 0.02?), ECE {e:.5f} (<= 0.010?) -> {'KEEP' if keep else 'DROP'}")
