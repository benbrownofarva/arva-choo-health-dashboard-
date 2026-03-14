from __future__ import annotations

import numpy as np
from scipy.special import gammaln


def logistic(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=float)
    return 1.0 / (1.0 + np.exp(-np.clip(x, -35, 35)))


def ed_prob_from_incidence(incidence_rate: np.ndarray, alpha: float, beta: float) -> np.ndarray:
    incidence_rate = np.asarray(incidence_rate, dtype=float)
    return logistic(alpha + beta * incidence_rate)


def binomial_logpmf(k: np.ndarray, n: np.ndarray, p: np.ndarray) -> float:
    k = np.asarray(k, dtype=float)
    n = np.asarray(n, dtype=float)
    p = np.clip(np.asarray(p, dtype=float), 1e-9, 1 - 1e-9)
    valid = np.isfinite(k) & np.isfinite(n) & (n >= 0) & (k >= 0) & (k <= n)
    if not np.any(valid):
        return 0.0
    k = k[valid]
    n = n[valid]
    p = p[valid]
    return float(np.sum(gammaln(n + 1) - gammaln(k + 1) - gammaln(n - k + 1) + k * np.log(p) + (n - k) * np.log1p(-p)))


def fractional_binomial_loglike(frac: np.ndarray, n_eff: float, p: np.ndarray) -> float:
    frac = np.asarray(frac, dtype=float)
    valid = np.isfinite(frac)
    if not np.any(valid):
        return 0.0
    frac = np.clip(frac[valid], 0.0, 1.0)
    p = np.asarray(p, dtype=float)[valid]
    k_eff = frac * float(n_eff)
    n = np.full_like(k_eff, fill_value=float(n_eff))
    return binomial_logpmf(k_eff, n, p)
