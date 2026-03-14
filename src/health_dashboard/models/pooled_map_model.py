from __future__ import annotations

from dataclasses import dataclass
import numpy as np
import pandas as pd
from scipy.optimize import minimize

from .latent_incidence import smoothness_penalty, active_prevalence_from_incidence
from .observation_ed import ed_prob_from_incidence, binomial_logpmf, fractional_binomial_loglike
from .observation_hospital import delayed_mean, negbin_logpmf


@dataclass
class StateFitDiagnostics:
    state: str
    used_ed_counts: bool
    used_ed_fraction: bool
    hospital_loglike: float
    ed_loglike: float
    objective: float


class PooledMAPModel:
    def __init__(
        self,
        hospital_kernel=None,
        hosp_scale: float = 0.02,
        hosp_phi: float = 20.0,
        ed_alpha: float = -6.0,
        ed_beta: float = 120.0,
        n_eff_fraction: float = 500.0,
        smooth_weight: float = 5.0,
        prevalence_duration_weeks: int = 2,
    ):
        self.hospital_kernel = np.array([0.15, 0.55, 0.30]) if hospital_kernel is None else np.asarray(hospital_kernel, dtype=float)
        self.hosp_scale = float(hosp_scale)
        self.hosp_phi = float(hosp_phi)
        self.ed_alpha = float(ed_alpha)
        self.ed_beta = float(ed_beta)
        self.n_eff_fraction = float(n_eff_fraction)
        self.smooth_weight = float(smooth_weight)
        self.prevalence_duration_weeks = int(prevalence_duration_weeks)
        self.last_diagnostics: list[StateFitDiagnostics] = []

    def _likelihood_parts(self, theta: np.ndarray, state_df: pd.DataFrame) -> tuple[float, float]:
        incidence = np.exp(theta)
        population = state_df["population"].to_numpy(dtype=float)
        incidence_rate = incidence / population

        hosp_y = state_df["hospital_admissions"].to_numpy(dtype=float)
        hosp_mu = delayed_mean(incidence, self.hospital_kernel, self.hosp_scale)
        hosp_ll = negbin_logpmf(hosp_y, hosp_mu, self.hosp_phi)

        ed_ll = 0.0
        p = ed_prob_from_incidence(incidence_rate, self.ed_alpha, self.ed_beta)
        source = state_df["ed_data_source"].astype(str).to_numpy()
        count_mask = source == "counts"
        frac_mask = source == "fraction"

        if np.any(count_mask):
            k = state_df.loc[count_mask, "ed_visits_pathogen"].to_numpy(dtype=float)
            n = state_df.loc[count_mask, "ed_visits_total"].to_numpy(dtype=float)
            ed_ll += binomial_logpmf(k, n, p[count_mask])

        if np.any(frac_mask):
            frac = pd.to_numeric(state_df.loc[frac_mask, "ed_fraction_observed"], errors="coerce").to_numpy(dtype=float)
            ed_ll += fractional_binomial_loglike(frac, self.n_eff_fraction, p[frac_mask])

        return hosp_ll, ed_ll

    def _objective_state(self, theta: np.ndarray, state_df: pd.DataFrame) -> float:
        hosp_ll, ed_ll = self._likelihood_parts(theta, state_df)
        penalty = smoothness_penalty(theta, self.smooth_weight)
        return -(hosp_ll + ed_ll) + penalty

    def fit(self, panel: pd.DataFrame) -> pd.DataFrame:
        outputs = []
        self.last_diagnostics = []
        for state, sdf in panel.groupby("state", sort=False):
            y0 = np.log(np.maximum(sdf["hospital_admissions"].to_numpy(dtype=float), 0.0) + 1.0)
            res = minimize(self._objective_state, y0, args=(sdf,), method="L-BFGS-B")
            theta_hat = res.x
            incidence = np.exp(theta_hat)
            prev = active_prevalence_from_incidence(incidence, self.prevalence_duration_weeks)

            hosp_ll, ed_ll = self._likelihood_parts(theta_hat, sdf)
            objective = self._objective_state(theta_hat, sdf)
            source = sdf["ed_data_source"].astype(str)
            self.last_diagnostics.append(
                StateFitDiagnostics(
                    state=state,
                    used_ed_counts=bool((source == "counts").any()),
                    used_ed_fraction=bool((source == "fraction").any()),
                    hospital_loglike=float(hosp_ll),
                    ed_loglike=float(ed_ll),
                    objective=float(objective),
                )
            )

            population = sdf["population"].to_numpy(dtype=float)
            out = sdf[["state", "week"]].copy()
            out["population"] = population
            out["incidence"] = incidence
            out["active_prevalence"] = prev
            out["incidence_lower"] = incidence * 0.85
            out["incidence_upper"] = incidence * 1.15
            out["prevalence_lower"] = prev * 0.85
            out["prevalence_upper"] = prev * 1.15
            out["ed_data_source"] = sdf["ed_data_source"].to_numpy()
            out["hospital_admissions_observed"] = sdf["hospital_admissions"].to_numpy(dtype=float)
            outputs.append(out)
        return pd.concat(outputs, ignore_index=True)

    def diagnostics_frame(self) -> pd.DataFrame:
        return pd.DataFrame([d.__dict__ for d in self.last_diagnostics])
