"""Isotonic recalibration. Fit on its own time slice, scores from a model that never saw that slice."""
from sklearn.isotonic import IsotonicRegression


def fit_isotonic(p_calib, y_calib):
    return IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip").fit(p_calib, y_calib)


def apply_isotonic(iso, p):
    return iso.predict(p)


def fit_isotonic_by_group(p_calib, y_calib, group_calib):
    """D22: one isotonic curve per group (group = rebound True/False), same fit as fit_isotonic."""
    return {g: fit_isotonic(p_calib[group_calib == g], y_calib[group_calib == g]) for g in (True, False)}


def apply_isotonic_by_group(isos, p, group):
    out = p.astype(float).copy()
    for g, iso in isos.items():
        out[group == g] = iso.predict(p[group == g])
    return out
