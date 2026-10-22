"""Scenario engine. Pure functions, no I/O, so Python, the Excel model and the tests all use one definition.

Cell = (segment, channel). One renewal cycle on the 2003 book. SCENARIO RESULTS ARE FORECASTS UNDER SYNTHETIC ASSUMPTIONS,
NOT OBSERVED PERFORMANCE.

Per cell, with intended price change p, realisation q, delay d months, base retention r0, elasticity e:
    p_eff = p * q * (12 - d) / 12
    r     = clip(r0 - e * p_eff, min_ret, max_ret)
    lapse_extra = max(0, r0 - r);  u = adverse_selection * lapse_extra          (claims cost uplift on the retained book)
    Premium = A (1 + p_eff) r
    Claims  = C r (1 + u) level  -  savings_rate * LL r level
    Comm    = c_channel Premium;  Var = v Premium
    Fixed   = f n (r + s (1 - r))           s = stranded share of fixed expense on lapsed policies
    Margin  = Premium - Claims - Comm - Var - Fixed
"""
import numpy as np, pandas as pd


def run_cells(cells: pd.DataFrame, intended: dict, comm: dict, P: dict, scen_name: str = "") -> pd.DataFrame:
    """cells: segment, Channel, n, A, C (development-adjusted expected claims), LL (large-loss part of C).
    intended: segment -> intended price change. comm: channel -> commission rate. P: parameter dict."""
    d = cells.copy()
    p = d.segment.map(intended).fillna(0.0).to_numpy()
    q = P["realisation"]; delay = P.get("delay_months", 0)
    p_eff = p * q * (12 - delay) / 12
    r = np.clip(P["r0"] - P["elasticity"] * p_eff, P["min_ret"], P["max_ret"])
    extra = np.maximum(0.0, P["r0"] - r); u = P["adverse_selection"] * extra
    c = d.Channel.map(comm).to_numpy(); lvl = P.get("level", 1.0)
    d["scenario"] = scen_name; d["p_intended"] = p; d["p_eff"] = p_eff; d["retention"] = r; d["claims_uplift"] = u
    d["premium"] = d.A * (1 + p_eff) * r
    d["claims"] = d.C * r * (1 + u) * lvl
    d["savings"] = P.get("savings_rate", 0.0) * d.LL * r * lvl
    d["commission"] = c * d.premium; d["variable"] = P["var"] * d.premium
    d["fixed"] = P["fixed"] * d.n * (r + P["stranded"] * (1 - r))
    d["margin"] = d.premium - (d.claims - d.savings) - d.commission - d.variable - d.fixed
    d["comm_rate"] = c
    # technical requirement on the retained book at the scenario's commission rate
    d["required"] = ((d.claims - d.savings) + d.fixed) / (1 - d.comm_rate - P["var"] - P["margin"])
    d["policies_retained"] = d.n * r
    return d


def summarise(d: pd.DataFrame) -> dict:
    prem, cl, sv = d.premium.sum(), d.claims.sum(), d.savings.sum()
    net_cl = cl - sv
    return dict(policies_retained=float(d.policies_retained.sum()), retention=float(d.policies_retained.sum() / d.n.sum()), premium=float(prem), claims=float(net_cl),
                commission=float(d.commission.sum()), variable=float(d.variable.sum()), fixed=float(d.fixed.sum()), margin=float(d.margin.sum()),
                margin_pct=float(d.margin.sum() / prem) if prem else float("nan"),
                combined_ratio=float((net_cl + d.commission.sum() + d.variable.sum() + d.fixed.sum()) / prem) if prem else float("nan"),
                loss_ratio=float(net_cl / prem) if prem else float("nan"),
                residual_shortfall_gross=float(np.maximum(0, d.required - d.premium).sum()), residual_surplus_gross=float(np.maximum(0, d.premium - d.required).sum()),
                residual_net=float((d.required - d.premium).sum()))


def bridge(base: pd.DataFrame, scen: pd.DataFrame, P: dict, comm0: dict, comm_s: dict) -> dict:
    """Exact sequential bridge of margin(scenario) - margin(no action): volume, price, adverse selection, commission, claims savings."""
    A, C, n, lvl = scen.A.to_numpy(), scen.C.to_numpy(), scen.n.to_numpy(), P.get("level", 1.0)
    r_s = scen.retention.to_numpy(); r_0 = base.retention.to_numpy()
    c0 = scen.Channel.map(comm0).to_numpy(); cs = scen.Channel.map(comm_s).to_numpy(); v = P["var"]
    fixed = lambda r: P["fixed"] * n * (r + P["stranded"] * (1 - r))
    m0 = base.margin.to_numpy()
    m_vol = A * r_s * (1 - c0 - v) - C * r_s * lvl - fixed(r_s)          # scenario volume, base price, no uplift, base commission
    vol = m_vol - m0
    price = A * r_s * scen.p_eff.to_numpy() * (1 - c0 - v)
    adv = -C * r_s * scen.claims_uplift.to_numpy() * lvl
    com = -A * (1 + scen.p_eff.to_numpy()) * r_s * (cs - c0)
    sav = scen.savings.to_numpy()
    tot = scen.margin.to_numpy() - m0
    out = dict(volume=float(vol.sum()), price=float(price.sum()), adverse_selection=float(adv.sum()), commission=float(com.sum()), claims_savings=float(sav.sum()), total=float(tot.sum()))
    out["residual_check"] = out["total"] - (out["volume"] + out["price"] + out["adverse_selection"] + out["commission"] + out["claims_savings"])
    return out


def params(AS: dict, **over) -> dict:
    pr, rt, sd = AS["pricing"], AS["retention"], AS["scenario_design"]
    P = dict(r0=rt["base_retention"], elasticity=rt["elasticity"]["base"], adverse_selection=rt["adverse_selection"]["base"], max_ret=rt["max_retention"], min_ret=sd["min_retention"],
             var=pr["variable_expense_rate"], margin=pr["target_margin"], fixed=pr["fixed_expense_per_policy"], stranded=sd["fixed_expense_stranded_share"],
             realisation=1.0, delay_months=AS["implementation"]["delay_months_base"], level=1.0, savings_rate=AS["claims_interventions"]["large_loss_saving_rate_base"])
    P.update(over); return P
