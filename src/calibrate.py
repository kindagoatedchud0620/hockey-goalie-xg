"""Isotonic recalibration. Fit on its own time slice, scores from a model that never saw that slice."""
from sklearn.isotonic import IsotonicRegression


def fit_isotonic(p_calib, y_calib):
    return IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip").fit(p_calib, y_calib)


def apply_isotonic(iso, p):
    return iso.predict(p)
