"""Shared analysis helpers: one-way tables, exact Poisson intervals, credibility."""
import numpy as np, pandas as pd
from scipy import stats
from src.common import CFG, G

FULL_CRED = CFG["modelling"]["full_credibility_claims"]

ORDER = {
    "AgeBand": ["18-24", "25-29", "30-39", "40-49", "50-59", "60+"],
    "BMBand": ["50", "51-59", "60-69", "70-79", "80-99", "100+"],
    "VehAgeBand": ["0-2", "3-5", "6-9", "10-14", "15+"],
    "VehClassGrp": ["Cheapest", "Cheaper", "Cheap", "Medium low", "Medium", "Medium high+"],
    "VehPowerGrp": ["P8 or less", "P9-P10", "P11-P12", "P13-P14", "P15+"],
    "LicenceGrp": ["1", "2", "3+"],
    "PayFreq": ["Annual", "Half-yearly", "Quarterly", "Monthly"],
    "Garage": ["Closed zbox", "Closed collective parking", "Opened collective parking", "Street"],
    "AreaGrp": ["A2", "A3", "A4", "A5", "A6", "A7", "A8", "A9+"],
    "Region": ["Center", "Headquarters", "Paris area", "South West"],
    "Channel": ["A", "B", "L"],
    "UsageGrp": ["Private", "Professional"],
    "VehGas": ["Regular", "Diesel"],
    "DrivGender": ["F", "M"],
}
FACTORS = list(ORDER)


def pois_ci(k, n, level=0.95):
    """Exact (Garwood) interval for a Poisson rate k/n."""
    a = (1 - level) / 2
    lo = np.where(k > 0, stats.chi2.ppf(a, 2 * np.maximum(k, 1)) / 2, 0.0)
    hi = stats.chi2.ppf(1 - a, 2 * (np.asarray(k) + 1)) / 2
    return lo / n, hi / n


def credibility(claims):
    return np.minimum(1.0, np.sqrt(np.asarray(claims, dtype=float) / FULL_CRED))


def oneway(df: pd.DataFrame, var: str, paid_col="Paid", prem_col="PremTot", basis_col="PremClaimsBasis") -> pd.DataFrame:
    order = ORDER.get(var)
    g = df.groupby(var, observed=True).agg(policies=("IDpol", "size"), premium=(prem_col, "sum"), basis_premium=(basis_col, "sum"),
                                           claims=("Claims", "sum"), paid=(paid_col, "sum"), paid_capped=("Paid_capped", "sum"))
    if order:
        g = g.reindex([o for o in order if o in g.index])
    g["pct_policies"] = g.policies / g.policies.sum() * 100
    g["pct_premium"] = g.premium / g.premium.sum() * 100
    g["avg_premium"] = g.premium / g.policies
    g["freq"] = g.claims / g.policies
    lo, hi = pois_ci(g.claims.values, g.policies.values)
    g["freq_lo"], g["freq_hi"] = lo, hi
    g["pct_claims"] = g.claims / g.claims.sum() * 100
    g["pct_paid"] = g.paid / g.paid.sum() * 100
    g["avg_paid_per_claim"] = g.paid / g.claims.replace(0, np.nan)
    g["paid_per_policy"] = g.paid / g.policies
    g["capped_paid_per_policy"] = g.paid_capped / g.policies
    g["paid_to_premium"] = g.paid / g.premium
    g["capped_paid_to_basis_premium"] = g.paid_capped / g.basis_premium
    g["credibility"] = credibility(g.claims)
    g.insert(0, "variable", var)
    return g.reset_index().rename(columns={var: "level"})
