from __future__ import annotations

import numpy as np
import pandas as pd


# All 50 states + DC with approximate 2024 populations
STATE_POPULATIONS = {
    "AL": 5_108_000, "AK": 733_000, "AZ": 7_431_000, "AR": 3_068_000,
    "CA": 39_030_000, "CO": 5_912_000, "CT": 3_617_000, "DE": 1_018_000,
    "FL": 22_610_000, "GA": 11_030_000, "HI": 1_440_000, "ID": 1_964_000,
    "IL": 12_580_000, "IN": 6_862_000, "IA": 3_207_000, "KS": 2_940_000,
    "KY": 4_526_000, "LA": 4_573_000, "ME": 1_395_000, "MD": 6_180_000,
    "MA": 7_001_000, "MI": 10_040_000, "MN": 5_737_000, "MS": 2_940_000,
    "MO": 6_196_000, "MT": 1_133_000, "NE": 1_967_000, "NV": 3_194_000,
    "NH": 1_402_000, "NJ": 9_290_000, "NM": 2_114_000, "NY": 19_460_000,
    "NC": 10_700_000, "ND": 783_000, "OH": 11_780_000, "OK": 4_019_000,
    "OR": 4_241_000, "PA": 12_960_000, "RI": 1_096_000, "SC": 5_282_000,
    "SD": 909_000, "TN": 7_126_000, "TX": 30_500_000, "UT": 3_417_000,
    "VT": 647_000, "VA": 8_680_000, "WA": 7_812_000, "WV": 1_770_000,
    "WI": 5_893_000, "WY": 577_000, "DC": 672_000,
}

# Top counties per state (name, approximate share of state population)
STATE_COUNTIES = {
    "AL": [("Jefferson", 0.13), ("Mobile", 0.08), ("Madison", 0.07), ("Montgomery", 0.05), ("Other", 0.67)],
    "AK": [("Anchorage", 0.39), ("Fairbanks North Star", 0.13), ("Matanuska-Susitna", 0.15), ("Other", 0.33)],
    "AZ": [("Maricopa", 0.61), ("Pima", 0.14), ("Pinal", 0.06), ("Yavapai", 0.03), ("Other", 0.16)],
    "AR": [("Pulaski", 0.13), ("Benton", 0.09), ("Washington", 0.08), ("Sebastian", 0.04), ("Other", 0.66)],
    "CA": [("Los Angeles", 0.25), ("San Diego", 0.08), ("Orange", 0.08), ("Riverside", 0.06), ("San Bernardino", 0.06), ("Other", 0.47)],
    "CO": [("Denver", 0.12), ("El Paso", 0.12), ("Arapahoe", 0.11), ("Jefferson", 0.09), ("Adams", 0.09), ("Other", 0.47)],
    "CT": [("Fairfield", 0.26), ("Hartford", 0.25), ("New Haven", 0.24), ("Other", 0.25)],
    "DE": [("New Castle", 0.57), ("Sussex", 0.25), ("Kent", 0.18)],
    "FL": [("Miami-Dade", 0.12), ("Broward", 0.08), ("Palm Beach", 0.07), ("Hillsborough", 0.06), ("Orange", 0.06), ("Other", 0.61)],
    "GA": [("Fulton", 0.10), ("Gwinnett", 0.09), ("Cobb", 0.07), ("DeKalb", 0.07), ("Other", 0.67)],
    "HI": [("Honolulu", 0.69), ("Hawaii", 0.14), ("Maui", 0.11), ("Kauai", 0.06)],
    "ID": [("Ada", 0.25), ("Canyon", 0.12), ("Kootenai", 0.09), ("Other", 0.54)],
    "IL": [("Cook", 0.41), ("DuPage", 0.07), ("Lake", 0.06), ("Will", 0.06), ("Other", 0.40)],
    "IN": [("Marion", 0.14), ("Lake", 0.07), ("Allen", 0.06), ("Hamilton", 0.05), ("Other", 0.68)],
    "IA": [("Polk", 0.15), ("Linn", 0.07), ("Scott", 0.06), ("Johnson", 0.05), ("Other", 0.67)],
    "KS": [("Johnson", 0.21), ("Sedgwick", 0.18), ("Shawnee", 0.06), ("Other", 0.55)],
    "KY": [("Jefferson", 0.17), ("Fayette", 0.07), ("Kenton", 0.04), ("Other", 0.72)],
    "LA": [("East Baton Rouge", 0.10), ("Jefferson", 0.09), ("Orleans", 0.08), ("Other", 0.73)],
    "ME": [("Cumberland", 0.21), ("York", 0.15), ("Penobscot", 0.11), ("Other", 0.53)],
    "MD": [("Montgomery", 0.17), ("Prince George's", 0.15), ("Baltimore County", 0.13), ("Baltimore City", 0.09), ("Other", 0.46)],
    "MA": [("Middlesex", 0.23), ("Worcester", 0.12), ("Suffolk", 0.11), ("Essex", 0.11), ("Other", 0.43)],
    "MI": [("Wayne", 0.17), ("Oakland", 0.13), ("Macomb", 0.09), ("Kent", 0.07), ("Other", 0.54)],
    "MN": [("Hennepin", 0.22), ("Ramsey", 0.09), ("Dakota", 0.08), ("Anoka", 0.06), ("Other", 0.55)],
    "MS": [("Hinds", 0.08), ("Harrison", 0.07), ("DeSoto", 0.06), ("Rankin", 0.05), ("Other", 0.74)],
    "MO": [("St. Louis County", 0.16), ("Jackson", 0.11), ("St. Charles", 0.07), ("St. Louis City", 0.05), ("Other", 0.61)],
    "MT": [("Yellowstone", 0.14), ("Missoula", 0.10), ("Gallatin", 0.10), ("Flathead", 0.09), ("Other", 0.57)],
    "NE": [("Douglas", 0.30), ("Lancaster", 0.16), ("Sarpy", 0.10), ("Other", 0.44)],
    "NV": [("Clark", 0.73), ("Washoe", 0.15), ("Other", 0.12)],
    "NH": [("Hillsborough", 0.29), ("Rockingham", 0.22), ("Merrimack", 0.11), ("Other", 0.38)],
    "NJ": [("Bergen", 0.10), ("Middlesex", 0.09), ("Essex", 0.08), ("Hudson", 0.07), ("Other", 0.66)],
    "NM": [("Bernalillo", 0.33), ("Dona Ana", 0.10), ("Santa Fe", 0.07), ("Other", 0.50)],
    "NY": [("Kings", 0.13), ("Queens", 0.12), ("New York", 0.08), ("Suffolk", 0.08), ("Bronx", 0.07), ("Other", 0.52)],
    "NC": [("Mecklenburg", 0.10), ("Wake", 0.10), ("Guilford", 0.05), ("Forsyth", 0.04), ("Other", 0.71)],
    "ND": [("Cass", 0.23), ("Burleigh", 0.12), ("Grand Forks", 0.09), ("Other", 0.56)],
    "OH": [("Franklin", 0.11), ("Cuyahoga", 0.10), ("Hamilton", 0.07), ("Summit", 0.05), ("Other", 0.67)],
    "OK": [("Oklahoma", 0.20), ("Tulsa", 0.16), ("Cleveland", 0.07), ("Other", 0.57)],
    "OR": [("Multnomah", 0.19), ("Washington", 0.14), ("Clackamas", 0.10), ("Lane", 0.09), ("Other", 0.48)],
    "PA": [("Philadelphia", 0.12), ("Allegheny", 0.09), ("Montgomery", 0.06), ("Bucks", 0.05), ("Other", 0.68)],
    "RI": [("Providence", 0.58), ("Kent", 0.15), ("Washington", 0.11), ("Other", 0.16)],
    "SC": [("Greenville", 0.10), ("Richland", 0.08), ("Charleston", 0.08), ("Horry", 0.07), ("Other", 0.67)],
    "SD": [("Minnehaha", 0.21), ("Pennington", 0.12), ("Lincoln", 0.08), ("Other", 0.59)],
    "TN": [("Shelby", 0.13), ("Davidson", 0.10), ("Knox", 0.07), ("Hamilton", 0.05), ("Other", 0.65)],
    "TX": [("Harris", 0.16), ("Dallas", 0.09), ("Tarrant", 0.07), ("Bexar", 0.07), ("Travis", 0.04), ("Other", 0.57)],
    "UT": [("Salt Lake", 0.33), ("Utah", 0.19), ("Davis", 0.10), ("Weber", 0.07), ("Other", 0.31)],
    "VT": [("Chittenden", 0.25), ("Rutland", 0.09), ("Washington", 0.09), ("Other", 0.57)],
    "VA": [("Fairfax", 0.13), ("Prince William", 0.06), ("Virginia Beach City", 0.05), ("Loudoun", 0.05), ("Other", 0.71)],
    "WA": [("King", 0.28), ("Pierce", 0.12), ("Snohomish", 0.10), ("Spokane", 0.07), ("Other", 0.43)],
    "WV": [("Kanawha", 0.10), ("Berkeley", 0.07), ("Cabell", 0.05), ("Other", 0.78)],
    "WI": [("Milwaukee", 0.16), ("Dane", 0.09), ("Waukesha", 0.07), ("Brown", 0.04), ("Other", 0.64)],
    "WY": [("Laramie", 0.17), ("Natrona", 0.13), ("Campbell", 0.08), ("Other", 0.62)],
    "DC": [("District of Columbia", 1.0)],
}

# Census region mapping for correlated incidence patterns
REGION_MAP = {
    "Northeast": ["CT", "ME", "MA", "NH", "RI", "VT", "NJ", "NY", "PA"],
    "Midwest": ["IL", "IN", "MI", "OH", "WI", "IA", "KS", "MN", "MO", "NE", "ND", "SD"],
    "South": ["DE", "FL", "GA", "MD", "NC", "SC", "VA", "DC", "WV", "AL", "KY", "MS", "TN", "AR", "LA", "OK", "TX"],
    "West": ["AZ", "CO", "ID", "MT", "NV", "NM", "UT", "WY", "AK", "CA", "HI", "OR", "WA"],
}


def _region_for_state(state: str) -> str:
    for region, states in REGION_MAP.items():
        if state in states:
            return region
    return "South"


def _region_base_incidence(region: str, rng: np.random.Generator) -> float:
    """Different base incidence rates by region to create realistic geographic variation."""
    bases = {"Northeast": 2800, "Midwest": 2200, "South": 2500, "West": 1800}
    return bases.get(region, 2200) + rng.normal(0, 300)


def simulate_panel(
    states=None,
    weeks=10,
    seed=7,
    include_fraction_only_state: bool = False,
    include_counties: bool = True,
    pathogen_share: float = 1.0,
    seasonal_weights=None,
) -> pd.DataFrame:
    if states is None:
        states = list(STATE_POPULATIONS.keys())

    rng = np.random.default_rng(seed)
    rows = []
    dates = pd.date_range("2025-01-05", periods=weeks, freq="W-SUN")
    kernel = np.array([0.15, 0.55, 0.30])

    # Seasonal modulation (default: flat)
    if seasonal_weights is not None:
        seasonal = np.asarray(seasonal_weights, dtype=float)
        # Pad or truncate to match weeks
        if len(seasonal) < weeks:
            seasonal = np.pad(seasonal, (0, weeks - len(seasonal)), mode="edge")
        else:
            seasonal = seasonal[:weeks]
    else:
        seasonal = np.ones(weeks)

    # Pre-generate regional trends so nearby states correlate
    regional_trends = {}
    for region in REGION_MAP:
        regional_trends[region] = np.cumsum(rng.normal(0, 80, size=weeks))

    # Pick a few states to use fraction-only ED data (simulating incomplete data)
    fraction_only_states = set()
    if include_fraction_only_state:
        fraction_candidates = [s for s in states if s in ("NY", "OH", "GA", "WA", "MN")]
        fraction_only_states = set(fraction_candidates[:3]) if fraction_candidates else set()
        if not fraction_only_states and len(states) > 3:
            fraction_only_states = {states[-1]}

    for state in states:
        population = STATE_POPULATIONS.get(state, 3_000_000)
        region = _region_for_state(state)
        base = _region_base_incidence(region, rng)

        # State-specific random walk on top of regional trend
        state_noise = np.cumsum(rng.normal(0, 100, size=weeks))
        incidence = np.maximum(base + regional_trends[region] + state_noise, 200)

        # Apply pathogen share and seasonal modulation
        incidence = incidence * pathogen_share * seasonal

        # Scale incidence roughly by population (larger states → more cases)
        pop_factor = population / 5_000_000
        incidence = incidence * np.clip(pop_factor, 0.3, 8.0)

        hospital_mean = 0.02 * np.convolve(incidence, kernel, mode="full")[:weeks]
        hospital = rng.negative_binomial(n=20, p=20 / (20 + np.maximum(hospital_mean, 0.1)))

        ed_total = rng.poisson(int(20000 * np.clip(pop_factor, 0.2, 5.0)), size=weeks)
        ed_prob = 1.0 / (1.0 + np.exp(-(-6 + 120 * (incidence / population))))
        ed_path = rng.binomial(ed_total, np.clip(ed_prob, 0, 1))

        use_fraction = state in fraction_only_states

        for t in range(weeks):
            row = {
                "state": state,
                "week": dates[t],
                "population": population,
                "hospital_admissions": int(hospital[t]),
            }
            if use_fraction:
                row["ed_fraction"] = float(ed_path[t] / max(ed_total[t], 1))
            else:
                row["ed_visits_total"] = int(ed_total[t])
                row["ed_visits_pathogen"] = int(ed_path[t])
            rows.append(row)

        # Generate county-level breakdown
        if include_counties and state in STATE_COUNTIES:
            counties = STATE_COUNTIES[state]
            for county_name, share in counties:
                county_pop = int(population * share)
                # County incidence tracks state with some noise
                county_noise = rng.normal(1.0, 0.15, size=weeks)
                county_incidence = incidence * share * np.clip(county_noise, 0.5, 1.5)
                county_hosp_mean = 0.02 * np.convolve(county_incidence, kernel, mode="full")[:weeks]
                county_hospital = rng.negative_binomial(
                    n=20, p=20 / (20 + np.maximum(county_hosp_mean, 0.1))
                )
                county_ed_total = rng.poisson(int(max(ed_total.mean() * share, 100)), size=weeks)
                county_ed_prob = 1.0 / (1.0 + np.exp(-(-6 + 120 * (county_incidence / max(county_pop, 1)))))
                county_ed_path = rng.binomial(county_ed_total, np.clip(county_ed_prob, 0, 1))

                for t in range(weeks):
                    crow = {
                        "state": state,
                        "county": county_name,
                        "week": dates[t],
                        "population": county_pop,
                        "hospital_admissions": int(county_hospital[t]),
                    }
                    if use_fraction:
                        crow["ed_fraction"] = float(
                            county_ed_path[t] / max(county_ed_total[t], 1)
                        )
                    else:
                        crow["ed_visits_total"] = int(county_ed_total[t])
                        crow["ed_visits_pathogen"] = int(county_ed_path[t])
                    rows.append(crow)

    return pd.DataFrame(rows)
