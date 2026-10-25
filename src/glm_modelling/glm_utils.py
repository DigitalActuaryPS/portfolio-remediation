"""GLM helpers: formula building with fixed levels, Wald-BIC backward elimination, deviance, Gini, calibration."""
import numpy as np, pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy import stats
from src.analysis_utils import ORDER

LOG = sm.families.links.Log()


def ref_level(df: pd.DataFrame, var: str) -> str:
    return df[var].value_counts().idxmax()


def term(df, var):
    levels = ORDER[var]
    return f"C({var}, Treatment(reference='{ref_level(df, var)}'), levels={levels!r})"


def build_formula(df, y, factors, extra=()):
    rhs = [term(df, v) for v in factors] + list(extra)
    return f"{y} ~ " + (" + ".join(rhs) if rhs else "1")


def fit(df, y, factors, family="poisson", extra=(), weights=None, offset=None):
    f = build_formula(df, y, factors, extra)
    fam = sm.families.Poisson(link=LOG) if family == "poisson" else sm.families.Gamma(link=LOG)
    kw = {}
    if weights is not None: kw["freq_weights"] = weights
    if offset is not None: kw["offset"] = offset
    return smf.glm(f, data=df, family=fam, **kw).fit(maxiter=200)


def wald_by_term(res):
    t = res.wald_test_terms(skip_single=False, scalar=True).table
    t = t[t.index != "Intercept"]
    return t


def backward_bic(df, y, candidates, family="poisson", extra=(), keep=(), max_iter=30, log=None, pen=None):
    """Backward elimination using the Wald approximation to the information-criterion change: drop the term whose chi2 - pen*df is smallest while negative.
    pen = ln(n) gives BIC, pen = 2 gives AIC."""
    n = len(df); cur = list(candidates); lnn = np.log(n) if pen is None else pen
    for _ in range(max_iter):
        res = fit(df, y, cur, family, extra)
        w = wald_by_term(res)
        w.index = [i.split("(")[1].split(",")[0] if i.startswith("C(") else i for i in w.index]
        score = {v: float(w.loc[v, "statistic"] - w.loc[v, "df_constraint"] * lnn) for v in cur if v in w.index}
        cand = {v: s for v, s in score.items() if v not in keep}
        if not cand: break
        worst = min(cand, key=cand.get)
        if cand[worst] >= 0: break
        cur.remove(worst)
        if log is not None: log.append((worst, cand[worst]))
    return cur


def poisson_dev(y, mu):
    y, mu = np.asarray(y, float), np.maximum(np.asarray(mu, float), 1e-12)
    t = np.where(y > 0, y * np.log(np.where(y > 0, y, 1) / mu), 0.0)
    return float(2 * np.sum(t - (y - mu)))


def gamma_dev(y, mu):
    y, mu = np.asarray(y, float), np.maximum(np.asarray(mu, float), 1e-12)
    return float(2 * np.sum(-np.log(y / mu) + (y - mu) / mu))


def tweedie_dev(y, mu, p=1.6):
    y, mu = np.asarray(y, float), np.maximum(np.asarray(mu, float), 1e-12)
    a = np.where(y > 0, np.power(np.where(y > 0, y, 1), 2 - p) / ((1 - p) * (2 - p)), 0.0)
    return float(2 * np.sum(a - y * np.power(mu, 1 - p) / (1 - p) + np.power(mu, 2 - p) / (2 - p)))


def gini(y, pred):
    """Normalised Gini: how much of the perfect-ordering lift the predicted ordering achieves (0 random, 1 perfect)."""
    y, pred = np.asarray(y, float), np.asarray(pred, float)
    if np.ptp(pred) < 1e-12 or y.sum() == 0:
        return 0.0
    area = lambda yy: np.sum(np.cumsum(yy) / yy.sum()) / len(yy)
    a_m = area(y[np.argsort(pred, kind="mergesort")]); a_p = area(y[np.argsort(y, kind="mergesort")])
    return float((0.5 - a_m) / (0.5 - a_p))


def decile_ae(y, pred, n=10, weight=None):
    d = pd.DataFrame({"y": y, "p": pred}); d["dec"] = pd.qcut(d.p.rank(method="first"), n, labels=False) + 1
    t = d.groupby("dec").agg(policies=("y", "size"), actual=("y", "sum"), expected=("p", "sum"))
    t["ae"] = t.actual / t.expected
    return t.reset_index()


def calib_slope(y, mu):
    d = pd.DataFrame({"y": np.asarray(y, float), "lm": np.log(np.maximum(np.asarray(mu, float), 1e-12))})
    r = smf.glm("y ~ lm", data=d, family=sm.families.Poisson()).fit()
    return float(r.params["lm"]), float(r.bse["lm"])


def rel_table(res):
    """Relativities exp(coef) with 95% CI for every factor level; reference levels shown as 1."""
    p = res.params; ci = res.conf_int(); se = res.bse
    rows = []
    for k in p.index:
        if k == "Intercept": continue
        if k.startswith("C("):
            var = k.split("(")[1].split(",")[0]; lvl = k.split("[T.")[1].rstrip("]")
        else:
            var, lvl = k, ""
        rows.append((var, lvl, float(np.exp(p[k])), float(np.exp(ci.loc[k, 0])), float(np.exp(ci.loc[k, 1])), float(res.pvalues[k]), float(p[k]), float(se[k])))
    return pd.DataFrame(rows, columns=["variable", "level", "relativity", "ci_low", "ci_high", "p_value", "coef", "se"])
