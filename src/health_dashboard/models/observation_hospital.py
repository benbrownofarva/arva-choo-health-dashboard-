from __future__ import annotations

import numpy as np
from scipy.special import gammaln


def delayed_mean(incidence: np.ndarray, kernel: np.ndarray, scale: float) -> np.ndarray:
    kernel = np.asarray(kernel, dtype=float)
    if kernel.ndim != 1 or kernel.size == 0 or np.any(kernel < 0):
        raise ValueError("hospital kernel must be a nonnegative one-dimensional vector")
    total = kernel.sum()
    if total <= 0:
        raise ValueError("hospital kernel must have positive mass")
    kernel = kernel / total
    conv = np.convolve(np.asarray(incidence, dtype=float), kernel, mode="full")[: len(incidence)]
    return np.clip(scale * conv, 1e-9, None)


def negbin_logpmf(y: np.ndarray, mu: np.ndarray, phi: float) -> float:
    y = np.asarray(y, dtype=float)
    mu = np.clip(np.asarray(mu, dtype=float), 1e-9, None)
    r = float(phi)
    if r <= 0:
        raise ValueError("phi must be positive")
    p = np.clip(r / (r + mu), 1e-12, 1 - 1e-12)
    return float(np.sum(gammaln(y + r) - gammaln(r) - gammaln(y + 1) + r * np.log(p) + y * np.log1p(-p)))
