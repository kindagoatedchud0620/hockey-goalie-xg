"""Thin front door for the evaluation tools. It re-exports; it holds no maths of its own (W4-A1).

    from hockey_xg import log_loss, brier, calibration_slope   # game_eval
    from hockey_xg import market_grade, risk_lab                # whole modules
"""
import game_eval
import market_grade
import risk_lab
from game_eval import (baseline_rate, bootstrap_gap, brier, brier_decomposition,
                       calibration_slope, log_loss)

__all__ = ["game_eval", "market_grade", "risk_lab", "baseline_rate", "bootstrap_gap",
           "brier", "brier_decomposition", "calibration_slope", "log_loss"]
