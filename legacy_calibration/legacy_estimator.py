#!/usr/bin/env python3
"""
Prevalence estimation via noncentral hypergeometric MLE.

Based on: Ladau et al. (2024) "Estimating geographic variation of
infection fatality ratios during epidemics", Infectious Disease Modelling.

Uses CDC NSSP ED visit fractions + hospital admission rates as two
differently-biased observations of the same underlying prevalence.
Census covariates (income, density, age) drive the ED visit odds ratio.

Output: data/prevalence_estimates.json consumed by the dashboard.
"""

import json
import urllib.request
import urllib.parse
import sys
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from datetime import datetime, timedelta

# ---------------------------------------------------------------------------
# Data fetching
# ---------------------------------------------------------------------------

def fetch_json(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'health-dashboard/1.0'})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def soda_url(base, params):
    """Build a properly encoded Socrata SODA API URL."""
    return base + '?' + urllib.parse.urlencode(params)


def fetch_nssp(weeks=8):
    since = (datetime.now() - timedelta(weeks=weeks)).strftime('%Y-%m-%d')
    url = soda_url("https://data.cdc.gov/resource/rdmq-nq56.json", {
        "$where": f"county='All' AND week_end>='{since}'",
        "$limit": "5000",
        "$order": "week_end DESC",
    })
    return fetch_json(url)


def fetch_hospital(weeks=8):
    since = (datetime.now() - timedelta(weeks=weeks)).strftime('%Y-%m-%d')
    url = soda_url("https://data.cdc.gov/resource/ua7e-t2fy.json", {
        "$where": f"weekendingdate>='{since}'",
        "$limit": "5000",
        "$order": "weekendingdate DESC",
    })
    return fetch_json(url)


def fetch_census():
    """Fetch median income, population, median age, and land area."""
    acs_url = (
        "https://api.census.gov/data/2024/acs/acs5"
        "?get=NAME,B19013_001E,B01003_001E,B01002_001E&for=state:*"
    )
    geo_url = (
        "https://api.census.gov/data/2023/geoinfo"
        "?get=NAME,AREALAND_SQMI&for=state:*"
    )
    acs_raw = fetch_json(acs_url)
    geo_raw = fetch_json(geo_url)

    covs = {}
    for row in acs_raw[1:]:
        name, income, pop, age, fips = row
        if income and pop and age:
            try:
                covs[name] = dict(
                    fips=fips,
                    income=float(income),
                    population=float(pop),
                    median_age=float(age),
                )
            except ValueError:
                continue

    for row in geo_raw[1:]:
        name, area, fips = row
        if name in covs and area:
            try:
                a = float(area)
                if a > 0:
                    covs[name]['area_sqmi'] = a
                    covs[name]['density'] = covs[name]['population'] / a
            except ValueError:
                pass

    # Drop states missing density
    return {k: v for k, v in covs.items() if 'density' in v}

# ---------------------------------------------------------------------------
# Data alignment
# ---------------------------------------------------------------------------

def sfloat(v):
    if v is None or v == '':
        return None
    try:
        return float(v)
    except (ValueError, TypeError):
        return None


# State abbreviation → full name mapping for hospital data join
ABBR_TO_NAME = {
    'AL': 'Alabama', 'AK': 'Alaska', 'AZ': 'Arizona', 'AR': 'Arkansas',
    'CA': 'California', 'CO': 'Colorado', 'CT': 'Connecticut', 'DE': 'Delaware',
    'FL': 'Florida', 'GA': 'Georgia', 'HI': 'Hawaii', 'ID': 'Idaho',
    'IL': 'Illinois', 'IN': 'Indiana', 'IA': 'Iowa', 'KS': 'Kansas',
    'KY': 'Kentucky', 'LA': 'Louisiana', 'ME': 'Maine', 'MD': 'Maryland',
    'MA': 'Massachusetts', 'MI': 'Michigan', 'MN': 'Minnesota', 'MS': 'Mississippi',
    'MO': 'Missouri', 'MT': 'Montana', 'NE': 'Nebraska', 'NV': 'Nevada',
    'NH': 'New Hampshire', 'NJ': 'New Jersey', 'NM': 'New Mexico', 'NY': 'New York',
    'NC': 'North Carolina', 'ND': 'North Dakota', 'OH': 'Ohio', 'OK': 'Oklahoma',
    'OR': 'Oregon', 'PA': 'Pennsylvania', 'RI': 'Rhode Island', 'SC': 'South Carolina',
    'SD': 'South Dakota', 'TN': 'Tennessee', 'TX': 'Texas', 'UT': 'Utah',
    'VT': 'Vermont', 'VA': 'Virginia', 'WA': 'Washington', 'WV': 'West Virginia',
    'WI': 'Wisconsin', 'WY': 'Wyoming', 'DC': 'District of Columbia',
    'PR': 'Puerto Rico',
}


def align_data(nssp_raw, hosp_raw, covariates):
    """
    Build per-state, per-week observation records merging NSSP + hospital.
    Hospital data has raw admission counts + state abbreviations;
    we convert to per-capita weekly rates and join on full state names.
    """
    # Index NSSP by (state_name, date)
    nssp = {}
    for r in nssp_raw:
        st = r.get('geography')
        if not st or r.get('county') != 'All':
            continue
        dt = r.get('week_end', '')[:10]
        nssp[(st, dt)] = dict(
            covid_f=sfloat(r.get('percent_visits_smoothed_covid')),
            flu_f=sfloat(r.get('percent_visits_smoothed_1')),
            rsv_f=sfloat(r.get('percent_visits_smoothed_rsv')),
        )

    # Index hospital by (state_name, date), converting counts → per-capita
    hosp = {}
    for r in hosp_raw:
        abbr = r.get('jurisdiction', '')
        st = ABBR_TO_NAME.get(abbr)
        if not st or st not in covariates:
            continue
        pop = covariates[st]['population']
        dt = r.get('weekendingdate', '')[:10]
        # Raw weekly admission counts → per-capita weekly rate
        hosp[(st, dt)] = dict(
            covid_h=_rate(sfloat(r.get('totalconfc19newadm')), pop),
            flu_h=_rate(sfloat(r.get('totalconfflunewadm')), pop),
            rsv_h=_rate(sfloat(r.get('totalconfrsvnewadm')), pop),
        )

    # Diagnostics: check join coverage
    nssp_states = set(s for s, _ in nssp.keys())
    hosp_states = set(s for s, _ in hosp.keys())
    census_states = set(covariates.keys())
    missed_hosp = nssp_states - hosp_states
    missed_census = nssp_states - census_states
    if missed_hosp:
        print(f"  Warning: {len(missed_hosp)} NSSP states missing hospital data: {sorted(missed_hosp)}")
    if missed_census:
        print(f"  Warning: {len(missed_census)} NSSP states missing census data: {sorted(missed_census)}")

    # Merge on (state, date) — only states present in all three sources
    all_states = sorted(nssp_states & hosp_states & census_states)
    all_dates = sorted(set(d for _, d in nssp.keys()))

    records = []
    for st in all_states:
        for dt in all_dates:
            n = nssp.get((st, dt))
            h = hosp.get((st, dt), {})
            if n is None:
                continue
            records.append(dict(
                state=st, date=dt,
                covid_f=n['covid_f'], flu_f=n['flu_f'], rsv_f=n['rsv_f'],
                covid_h=h.get('covid_h'), flu_h=h.get('flu_h'), rsv_h=h.get('rsv_h'),
                income=covariates[st]['income'],
                density=covariates[st]['density'],
                median_age=covariates[st]['median_age'],
                population=covariates[st]['population'],
            ))

    return records, all_states, all_dates


def _rate(count, population):
    """Convert raw count to per-capita rate, or None."""
    if count is None or population is None or population == 0:
        return None
    return count / population

# ---------------------------------------------------------------------------
# Noncentral hypergeometric MLE
# ---------------------------------------------------------------------------

def run_mle(records, pathogen):
    """
    MLE for one pathogen.

    Two observation equations per state-week:

        ED fraction:   f = p·ω / (p·ω + 1 − p)      [noncentral hypergeometric]
        Hosp per cap:  h = p · s                       [hospitalization = prevalence × case hosp rate]

    where:
        ω_i = exp(β₀ + β₁·z_inc + β₂·z_dens + β₃·z_age)   [ED odds ratio]
        s_i = expit(γ₀ + γ₁·z_age)                          [case hosp. rate]
        p   = true prevalence                                [profiled out from ED eqn]

    Profile: given (β, γ), solve for p_i from ED eqn, evaluate fit to hosp eqn.
    The hospital data identifies the parameters since it provides an independent
    (differently-biased) observation of the same underlying prevalence.
    """
    f_key = f'{pathogen}_f'
    h_key = f'{pathogen}_h'

    # Filter to records with valid ED data
    valid = [r for r in records if r[f_key] is not None and r[f_key] > 0]
    if not valid:
        return None

    # Build arrays
    f_obs = np.array([r[f_key] / 100.0 for r in valid])  # convert % → fraction
    h_obs = np.array([r[h_key] if r[h_key] is not None else np.nan for r in valid])
    has_h = ~np.isnan(h_obs)
    h_obs_clean = np.nan_to_num(h_obs, nan=0.0)

    X_raw = np.array([[r['income'], r['density'], r['median_age']] for r in valid])
    z_age = np.array([r['median_age'] for r in valid])

    # Standardize covariates for numerical stability
    X_mean = X_raw.mean(axis=0)
    X_std = X_raw.std(axis=0)
    X_std[X_std == 0] = 1.0
    X = (X_raw - X_mean) / X_std
    z_age_mean = z_age.mean()
    z_age_s = z_age.std() if z_age.std() > 0 else 1.0
    z_age_std = (z_age - z_age_mean) / z_age_s

    n_obs = len(valid)
    n_hosp = int(has_h.sum())
    print(f"  {n_obs} observations, {n_hosp} with hospital data")

    # Diagnostic: print data scale
    f_valid = f_obs[f_obs > 0]
    h_valid = h_obs_clean[has_h & (h_obs_clean > 0)]
    print(f"  ED fraction range: {f_valid.min():.6f} – {f_valid.max():.6f}")
    if len(h_valid) > 0:
        print(f"  Hosp per-cap range: {h_valid.min():.2e} – {h_valid.max():.2e}")
        # Naive prevalence range (assuming omega=1, no bias):
        # p ≈ f, and case hosp rate ≈ h/f
        median_f = np.median(f_valid)
        median_h = np.median(h_valid)
        naive_chr = median_h / median_f
        print(f"  Naive case hosp rate (h/f): {naive_chr:.4f} ({naive_chr*100:.2f}%)")

    def objective(params):
        beta = params[:4]   # β₀, β₁, β₂, β₃
        gamma = params[4:6] # γ₀, γ₁

        # Odds ratio per observation
        log_omega = beta[0] + X @ beta[1:]
        omega = np.exp(np.clip(log_omega, -2, 4))  # bound ω ∈ [~0.14, ~55]

        # Profile prevalence from ED equation:
        #   f = p·ω / (p·ω + 1−p)  ⟹  p = f / (ω(1−f) + f)
        f = np.clip(f_obs, 1e-10, 1 - 1e-10)
        denom = omega * (1.0 - f) + f
        prev = f / denom
        prev = np.clip(prev, 1e-10, 0.5)  # prevalence capped at 50%

        # Case hospitalization rate (bounded 0–1 via sigmoid)
        s = expit(gamma[0] + gamma[1] * z_age_std)

        # Expected per-capita hospital admission rate
        expected_h = prev * s

        # Loss: squared error on hospital rate (log scale)
        loss_h = 0.0
        if n_hosp > 0:
            mask = has_h & (h_obs_clean > 0) & (expected_h > 1e-15)
            if mask.any():
                log_resid = np.log(h_obs_clean[mask]) - np.log(expected_h[mask])
                loss_h = np.sum(log_resid ** 2) / mask.sum()

        # Regularization: covariate betas + gamma covariate effects
        reg = 0.01 * (np.sum(beta[1:] ** 2) + gamma[1] ** 2)

        return loss_h + reg

    # Initialize using naive estimates:
    # If omega=1 (no bias), then prevalence = ED fraction, and s = h/p = h/f
    # Start omega a bit above 1 (mild bias)
    x0 = np.array([np.log(3.0), 0.0, 0.0, 0.0, -4.0, 0.0])

    # Use bounded optimizer
    bounds = [
        (np.log(1.1), np.log(50)),  # β₀: omega base ∈ [1.1, 50]
        (-2, 2), (-2, 2), (-2, 2),  # β₁–β₃: covariate effects
        (-10, -1),                    # γ₀: case hosp rate base (low)
        (-2, 2),                      # γ₁: age effect on hospitalization
    ]

    result = minimize(objective, x0, method='L-BFGS-B', bounds=bounds,
                      options=dict(maxiter=50000, ftol=1e-12))

    # Extract results
    beta = result.x[:4]
    gamma = result.x[4:6]

    log_omega = beta[0] + X @ beta[1:]
    omega = np.exp(np.clip(log_omega, -2, 4))  # must match clipping inside objective
    f = np.clip(f_obs, 1e-10, 1 - 1e-10)
    prev = f / (omega * (1.0 - f) + f)
    prev = np.clip(prev, 1e-10, 0.5)
    s = expit(gamma[0] + gamma[1] * z_age_std)

    return dict(
        beta=beta.tolist(),
        gamma=gamma.tolist(),
        X_mean=X_mean.tolist(),
        X_std=X_std.tolist(),
        converged=bool(result.success),
        message=str(result.message),
        # Per-observation results
        records=valid,
        prevalence=prev,
        omega=omega,
        case_hosp_rate=s,
    )

# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

def build_output(mle_results):
    """Build the JSON structure for the dashboard."""
    output = dict(
        generated=datetime.now().isoformat(),
        method='Noncentral hypergeometric calibration (Ladau et al. 2024)',
        description=(
            'Estimated population prevalence of respiratory pathogens, '
            'corrected for ED visit sampling bias using the noncentral '
            'hypergeometric framework. The odds ratio (how much more likely '
            'an infected person is to visit the ED vs. uninfected) is modeled '
            'as a function of median household income, population density, '
            'and median age.'
        ),
        data_sources=dict(
            ed_visits='CDC NSSP (rdmq-nq56)',
            hospital='CDC Hospital Admissions (ua7e-t2fy)',
            covariates='US Census ACS 2024 5-year',
        ),
        parameters={},
        states={},
    )

    for pathogen, res in mle_results.items():
        if res is None:
            continue

        output['parameters'][pathogen] = dict(
            beta=res['beta'],
            gamma=res['gamma'],
            converged=res['converged'],
            base_omega=round(float(np.exp(res['beta'][0])), 3),
        )

        # Group by state, take latest date
        by_state = {}
        for i, rec in enumerate(res['records']):
            st = rec['state']
            dt = rec['date']
            if st not in by_state or dt > by_state[st]['date']:
                by_state[st] = dict(
                    date=dt,
                    ed_pct=round(rec[f'{pathogen}_f'], 4),
                    prevalence_pct=round(float(res['prevalence'][i]) * 100, 4),
                    omega=round(float(res['omega'][i]), 3),
                    case_hosp_rate=round(float(res['case_hosp_rate'][i]) * 100, 2),
                )

        for st, vals in sorted(by_state.items()):
            if st not in output['states']:
                output['states'][st] = dict(state=st, date=vals['date'])
            output['states'][st][f'{pathogen}_ed_pct'] = vals['ed_pct']
            output['states'][st][f'{pathogen}_prevalence_pct'] = vals['prevalence_pct']
            output['states'][st][f'{pathogen}_omega'] = vals['omega']

    # Convert states dict to list
    output['states'] = sorted(output['states'].values(), key=lambda x: x['state'])
    return output

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    print("=== Respiratory Pathogen Prevalence Estimation ===\n")

    print("Fetching NSSP ED visit data...")
    nssp_raw = fetch_nssp()
    print(f"  {len(nssp_raw)} records")

    print("Fetching hospital admission data...")
    hosp_raw = fetch_hospital()
    print(f"  {len(hosp_raw)} records")

    print("Fetching Census covariates...")
    census = fetch_census()
    print(f"  {len(census)} states with complete covariates")

    print("\nAligning data...")
    records, states, dates = align_data(nssp_raw, hosp_raw, census)
    print(f"  {len(records)} state-week observations across {len(states)} states, {len(dates)} weeks")

    results = {}
    for pathogen in ['covid', 'flu', 'rsv']:
        print(f"\n--- MLE for {pathogen.upper()} ---")
        res = run_mle(records, pathogen)
        if res is None:
            print("  No valid data — skipping")
            continue
        results[pathogen] = res

        omega = res['omega']
        prev = res['prevalence']
        print(f"  Converged: {res['converged']} ({res['message']})")
        print(f"  Base odds ratio (exp β₀): {np.exp(res['beta'][0]):.2f}")
        print(f"  β (intercept, income, density, age): "
              f"{[round(b, 4) for b in res['beta']]}")
        print(f"  γ (intercept, age): {[round(g, 4) for g in res['gamma']]}")
        print(f"  Omega range: {omega.min():.2f} – {omega.max():.2f}")
        print(f"  Prevalence range: {prev.min()*100:.4f}% – {prev.max()*100:.4f}%")

    print("\nBuilding output...")
    output = build_output(results)

    outpath = 'data/prevalence_estimates.json'
    with open(outpath, 'w') as fp:
        json.dump(output, fp, indent=2)

    print(f"Wrote {outpath} ({len(output['states'])} states)")
    print("\nDone! Refresh the dashboard to see prevalence estimates.")


if __name__ == '__main__':
    main()
