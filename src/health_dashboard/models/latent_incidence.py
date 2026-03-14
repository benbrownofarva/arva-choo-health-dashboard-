from __future__ import annotations

import numpy as np


def active_prevalence_from_incidence(incidence: np.ndarray, mean_duration_weeks: int = 2) -> np.ndarray:
    if mean_duration_weeks <= 0:
        raise ValueError("mean_duration_weeks must be positive")
    incidence = np.asarray(incidence, dtype=float)
    window = np.ones(int(mean_duration_weeks), dtype=float)
    return np.convolve(incidence, window, mode="full")[: len(incidence)]


def smoothness_penalty(log_incidence: np.ndarray, weight: float) -> float:
    diffs = np.diff(np.asarray(log_incidence, dtype=float))
    return float(weight * np.sum(diffs * diffs))
