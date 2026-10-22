"""STEP 5: metric definitions, analytical dataset with banded rating factors, cover-holding test."""
import pandas as pd, numpy as np
from src.common import *

STEP = "S05"
CAP = CFG["modelling"]["large_loss_cap"]
VEHCLASS_ORDER = ["Cheapest", "Cheaper", "Cheap", "Medium low", "Medium", "Medium high", "Expensive", "More expensive", "Most expensive"]


def band(series, bins, labels):
    return pd.cut(series, bins=bins, labels=labels, right=False).astype(str)


def add_features(d: pd.DataFrame) -> pd.DataFrame:
    d = d.copy()
    d["AgeBand"] = band(d.DrivAge, [0, 25, 30, 40, 50, 60, 200], ["18-24", "25-29", "30-39", "40-49", "50-59", "60+"])
    d["BMBand"] = band(d.BonusMalus, [0, 51, 60, 70, 80, 100, 1000], ["50", "51-59", "60-69", "70-79", "80-99", "100+"])
    d["VehAgeBand"] = band(d.VehAge, [-1, 3, 6, 10, 15, 200], ["0-2", "3-5", "6-9", "10-14", "15+"])
    d["VehClassGrp"] = d.VehClass.where(d.VehClass.isin(VEHCLASS_ORDER[:5]), "Medium high+")
    pw = d.VehPower.str[1:].astype(int)
    d["VehPowerGrp"] = band(pw, [0, 9, 11, 13, 15, 99], ["P8 or less", "P9-P10", "P11-P12", "P13-P14", "P15+"])
    d["LicenceGrp"] = np.where(d.LicenceNb >= 3, "3+", d.LicenceNb.astype(int).astype(str))
    d["UsageGrp"] = np.where(d.VehUsage == "Private+trip to office", "Private", "Professional")
    d["AreaGrp"] = d.Area.where(~d.Area.isin(["A9", "A10", "A12"]), "A9+")
    excl = assumptions()["premium_basis"]["exclude_components"]
    d["PremClaimsBasis"] = d.PremTot - d[excl].sum(axis=1)
    d["PremBasisB"] = d.PremTot - d.PremLegal - d.PremServ
    for c in COMP:
        d["cov_" + c[4:]] = (d[c] > 0).astype(int)
    return d


def run():
    ck = Checks(STEP)
    R = {}
    c1 = pd.read_parquet(PROC / "cohort_C1_validated_2003.parquet")
    c2 = pd.read_parquet(PROC / "cohort_C2_matched_2004.parquet")
    claims = pd.read_parquet(PROC / "claims.parquet")
    claims["Paid_capped"] = claims.Payment.clip(upper=CAP)
    cap = claims.groupby(["IDpol", "Year"]).agg(Paid_capped=("Paid_capped", "sum")).reset_index()
    capg = claims.pivot_table(index=["IDpol", "Year"], columns="Guarantee", values="Paid_capped", aggfunc="sum", fill_value=0)
    capg.columns = [f"PaidCap_{c}" for c in capg.columns]
    capg = capg.reset_index()
    pn = claims[claims.Payment > 0].pivot_table(index=["IDpol", "Year"], columns="Guarantee", values="Payment", aggfunc="size", fill_value=0)
    pn.columns = [f"PayN_{c}" for c in pn.columns]; pn = pn.reset_index()

    out = {}
    for name, d in [("analysis_2003", c1), ("analysis_2004_matched", c2)]:
        d = d.merge(cap, on=["IDpol", "Year"], how="left", validate="one_to_one").merge(capg, on=["IDpol", "Year"], how="left", validate="one_to_one").merge(pn, on=["IDpol", "Year"], how="left", validate="one_to_one")
        for c in ["Paid_capped"] + [f"PaidCap_{g}" for g in G] + [f"PayN_{g}" for g in G]:
            d[c] = d[c].fillna(0.0)
        d["PayClaims"] = d[[f"PayN_{g}" for g in G]].sum(axis=1)
        ck.add(f"{name}: paying-claim counts never exceed claim counts", bool((d.PayClaims <= d.Claims).all()))
        d = add_features(d)
        ck.add(f"{name}: capped payments never exceed uncapped", bool((d.Paid_capped <= d.Paid + 1e-9).all()))
        ck.add(f"{name}: rows preserved through feature build", len(d) == len(c1 if name == "analysis_2003" else c2))
        ck.add(f"{name}: no missing banded factor", bool(d[["AgeBand", "BMBand", "VehAgeBand", "VehClassGrp", "VehPowerGrp", "LicenceGrp", "UsageGrp", "AreaGrp"]].replace("nan", np.nan).notna().all().all()))
        d.to_parquet(PROC / f"{name}.parquet", index=False); out[name] = d
    a3 = out["analysis_2003"]
    ck.add("analysis_2003 premium equals cohort premium", abs(a3.PremTot.sum() - c1.PremTot.sum()) < 0.01)
    ck.add("analysis_2003 claims equal cohort claims", a3.Claims.sum() == c1.Claims.sum())
    ck.add("no non-positive premium denominator", bool((a3.PremTot > 0).all() and (a3.PremClaimsBasis > 0).all()))

    # ---- portfolio metric values (validated 2003 cohort) -------------------------------------------------
    n = len(a3)
    m = dict(policy_years=n, premium_total=a3.PremTot.sum(), premium_per_policy_year=a3.PremTot.mean(), claims=int(a3.Claims.sum()),
             claims_per_policy_year=a3.Claims.mean(), observed_paid=a3.Paid.sum(), avg_paid_per_claim=a3.Paid.sum() / a3.Claims.sum(),
             median_paid_per_claim=float(claims[(claims.Year == 2003) & claims.IDpol.isin(a3.IDpol)].Payment.median()),
             paid_per_policy_year=a3.Paid.mean(), paid_to_premium=a3.Paid.sum() / a3.PremTot.sum(),
             premium_claims_basis=a3.PremClaimsBasis.sum(), paid_to_premium_claims_basis=a3.Paid.sum() / a3.PremClaimsBasis.sum(),
             legal_service_share_of_premium=(a3.PremLegal.sum() + a3.PremServ.sum()) / a3.PremTot.sum(), acc_share_of_premium=(a3.PremAcc1.sum() + a3.PremAcc2.sum()) / a3.PremTot.sum(),
             capped_paid=a3.Paid_capped.sum(), excess_over_cap=a3.Paid.sum() - a3.Paid_capped.sum(), cap=CAP,
             zero_pay_claims=int(((claims.Year == 2003) & claims.IDpol.isin(a3.IDpol) & (claims.Payment == 0)).sum()))
    R["portfolio_2003"] = {k: float(v) for k, v in m.items()}
    pd.DataFrame([m]).T.rename(columns={0: "value"}).to_csv(TAB / "s05_portfolio_metrics_2003.csv")

    # ---- cover-holding test: which premium component corresponds to which claim guarantee ------------------
    rows = []
    for g in G:
        for c in COMP:
            h = a3[c] > 0
            if h.all():
                rows.append((g, c, int(h.sum()), 0, np.nan, np.nan, 100.0)); continue
            fh, fn = a3.loc[h, g].sum() / h.sum(), a3.loc[~h, g].sum() / (~h).sum()
            rows.append((g, c, int(h.sum()), int((~h).sum()), fh, fn, a3.loc[h, g].sum() / max(a3[g].sum(), 1) * 100))
    cm = pd.DataFrame(rows, columns=["guarantee", "component", "holders", "non_holders", "freq_holders", "freq_non_holders", "pct_of_guarantee_claims_on_holders"])
    cm["lift"] = cm.freq_holders / cm.freq_non_holders.replace(0, np.nan)
    cm.to_csv(TAB / "s05_cover_holding_test.csv", index=False)
    # decision: components that are demonstrably the cover for a guarantee
    decided = {"Damage": ["PremDamAll"], "Fire": ["PremFire"], "Theft": ["PremTheft"], "Windscreen": ["PremWindscreen"], "TPL": ["PremTPLM", "PremTPLV"], "Other": []}
    R["decided_mapping"] = decided
    for g_, c_ in [("Damage", "PremDamAll"), ("Theft", "PremTheft"), ("Windscreen", "PremWindscreen"), ("Fire", "PremFire")]:
        lv = cm.query("guarantee==@g_ and component==@c_").lift.iloc[0]
        R.setdefault("mapping_lifts", {})[f"{g_}<-{c_}"] = float(lv)
        if g_ != "Fire":  # only 12 Fire claims in 2003: lift recorded but too thin to test
            ck.add(f"{g_} frequency is at least 5x higher for {c_} holders", lv >= 5, f"lift {lv:.1f}")
    ck.add("Damage claims concentrate on PremDamAll holders (>=90%)", cm.query("guarantee=='Damage' and component=='PremDamAll'").pct_of_guarantee_claims_on_holders.iloc[0] >= 90,
           str(round(cm.query("guarantee=='Damage' and component=='PremDamAll'").pct_of_guarantee_claims_on_holders.iloc[0], 1)))
    acc_lift = cm.query("guarantee=='Damage' and component in ['PremAcc1','PremAcc2']").lift.max()
    R["damage_lift_acc_components_max"] = float(acc_lift)
    dam_all = cm.query("guarantee=='Damage' and component=='PremDamAll'")
    R["damage_lift_damall"] = float(dam_all.lift.iloc[0])
    ck.add("PremAcc1/PremAcc2 do not behave as damage cover (lift below DamAll)", acc_lift < dam_all.lift.iloc[0])
    acc_max = cm[cm.component.isin(["PremAcc1", "PremAcc2"])].lift.max(); R["acc_components_max_lift_any_guarantee"] = float(acc_max)
    ck.add("PremAcc1/PremAcc2 show no strong claim linkage to any guarantee (max lift below 2)", acc_max < 2, f"max lift {acc_max:.2f}")

    # ---- metric dictionary markdown ---------------------------------------------------------------------------------
    md = f"""# Metric dictionary and accounting-basis limitations

Approved definitions. Anything not listed here is not reported as a result. Values are for the validated 2003 cohort (C1), {n:,} policy-year records.

| Metric | Definition | 2003 value | Basis and limits |
|---|---|---:|---|
| Recorded annual premium | `PremTot`, annual-basis premium per policy-year record | {m['premium_per_policy_year']:,.1f} avg | Not earned premium. Exposure duration unknown. Currency not stated in source. |
| Claims count per recorded policy-year | Sum of the six guarantee counts per policy-year record | {m['claims_per_policy_year']:.4f} | A frequency proxy. Not an annualised exposure-based frequency. |
| Observed claim payments | Sum of `Payment` for claims occurring in the year | {m['observed_paid']:,.0f} | Paid to an unknown date. Not ultimate. No reserves, no IBNR. |
| Average observed payment | Observed payments / claims | {m['avg_paid_per_claim']:,.0f} (median {m['median_paid_per_claim']:,.0f}) | Includes {m['zero_pay_claims']} zero payments. |
| Claims payment per recorded policy-year | Observed payments / policy-year records | {m['paid_per_policy_year']:,.1f} | Annual-policy-year proxy. |
| Premium per recorded policy-year | `PremTot` / records | {m['premium_per_policy_year']:,.1f} | As above. |
| Indicative payment-to-premium ratio | Observed payments / `PremTot` | {m['paid_to_premium']*100:.1f}% | NOT a loss ratio. Numerator is paid-to-date, denominator is annual-basis written. Used only to rank and sense-check. |
| Claims-testable premium (headline basis) | `PremTot` minus `PremLegal`, `PremServ`, `PremAcc1`, `PremAcc2` | {m['premium_claims_basis']:,.0f} total ({m['premium_claims_basis']/m['premium_total']*100:.1f}% of premium) | Legal and service ({m['legal_service_share_of_premium']*100:.1f}% of premium) have no claim guarantee. Acc1 and Acc2 show no claim linkage in the cover-holding test below. Premium whose claims cannot be observed is removed so it cannot flatter the adequacy test. Two wider bases are shown as sensitivities in S10. |
| Capped observed payment | `Payment` capped per claim at {CAP:,} | {m['capped_paid']:,.0f} | Excess over the cap ({m['excess_over_cap']:,.0f}) is handled by a portfolio load, not segment by segment. |
| Technical expected loss cost | Model prediction of annual claims cost per policy-year (S09) | n/a until S09 | Model output, conditional on the data. |
| Conditional technical premium | (Expected cost x development factor + fixed expense) / (1 - commission - variable expense - target margin) (S11) | n/a until S11 | Synthetic loadings. Conditional on paid-to-date data. |
| Conditional technical rate adequacy | Conditional technical premium / claims-covered premium minus 1 | n/a until S11 | Positive means a premium shortfall under the stated assumptions. |
| Scenario underwriting margin | 1 - (claims + commission + expenses) / premium in a forward scenario (S14) | n/a until S14 | A scenario result with synthetic assumptions, not a historical result. |

## Rules that follow from the limits

1. Annual premium is never called earned premium.
2. Observed payments over annual premium is called an indicative payment-to-premium ratio, never a loss ratio.
3. Frequency is "claims per recorded policy-year". A Poisson model with no exposure offset is reported as a model of that proxy.
4. IBNR is not estimated. A development factor is an explicit synthetic assumption (config/assumptions.yaml).
5. Multi-vehicle policies: {R.get('x', '')}one policy stem can hold several IDpol. Each IDpol is treated as one risk, and splits group by stem.

## Cover-holding test (which premium component belongs to which guarantee)

Claim frequency among holders of each premium component versus non-holders, 2003 validated cohort. The table is `outputs/tables/s05_cover_holding_test.csv`.

{md_table(cm[cm.guarantee.isin(['Damage','Theft','Windscreen','Fire']) & cm.component.isin(['PremDamAll','PremAcc1','PremAcc2','PremTheft','PremFire','PremWindscreen'])][['guarantee','component','holders','freq_holders','freq_non_holders','lift','pct_of_guarantee_claims_on_holders']], ',.3f')}

Reading: Damage claims sit on `PremDamAll` holders (lift {R['damage_lift_damall']:.1f}); `PremAcc1` and `PremAcc2` holders show a lift of at most {acc_lift:.1f} for Damage, so those two components are not treated as damage cover and are not mapped to a guarantee. Legal and service components have no matching claim guarantee. The premium-to-guarantee mapping is concluded in S10.
"""
    (DOCS / "metric_dictionary.md").write_text(md.replace("{R.get('x', '')}", ""))
    save_result("S05", R)
    ck.finish()
    log_evidence("S05", "Fix the meaning of every number before any profitability statement.",
                 "Defined metrics and their allowed use; built banded analytical datasets for the 2003 validated and 2004 matched cohorts; tested which premium components behave as cover for which guarantee.",
                 "src/data_preparation/step05_metrics.py; docs/metric_dictionary.md; data/processed/analysis_*.parquet",
                 f"{ck.summary()}. Capped payments never exceed uncapped; premium and claims unchanged through the feature build.",
                 f"2003: {n:,} policy-years, avg premium {m['premium_per_policy_year']:,.1f}, {m['claims_per_policy_year']:.4f} claims per policy-year, {m['observed_paid']:,.0f} paid, indicative payment-to-premium {m['paid_to_premium']*100:.1f}%. Damage claims follow PremDamAll (lift {R['damage_lift_damall']:.1f}); Acc1/Acc2 do not behave as damage cover.",
                 "Gives a labelled vocabulary, so no later table can pass a paid ratio off as a loss ratio.",
                 "Payments are paid-to-date with no valuation date; premium is annual-basis, not earned.", "Done", "n/a", "S06 baseline")
    print("S05 done", ck.summary()); print(pd.Series(R["portfolio_2003"]).round(3).to_string()); print(R["mapping_lifts"], R["damage_lift_damall"], acc_lift)


if __name__ == "__main__":
    run()
