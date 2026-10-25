"""STEP 3: data-quality investigation and exception register. No record is dropped here; treatments are documented and applied in S04."""
import pandas as pd, numpy as np
from src.common import *

STEP = "S03"


def rr_ci(e1, n1, e0, n0):
    rr = (e1 / n1) / (e0 / n0)
    se = np.sqrt(1 / max(e1, 1) + 1 / max(e0, 1))
    return rr, rr * np.exp(-1.96 * se), rr * np.exp(1.96 * se)


def run():
    ck = Checks(STEP)
    p, f, s = load_raw()
    ex = []  # exception register rows
    tot_prem = p.PremTot.sum()
    s["OccurDt"] = pd.to_datetime(s.OccurDate, errors="coerce")
    s["OccurYear"] = s.OccurDt.dt.year
    R = {}

    # 1. rating-factor validity ------------------------------------------------------------
    rng = pd.DataFrame([
        ("DrivAge", "< 18", int((p.DrivAge < 18).sum())), ("DrivAge", "> 90", int((p.DrivAge > 90).sum())),
        ("BonusMalus", "outside 50-350", int(((p.BonusMalus < 50) | (p.BonusMalus > 350)).sum())),
        ("LicenceNb", "< 1", int((p.LicenceNb < 1).sum())), ("VehAge", "> 30 years", int((p.VehAge > 30).sum())),
        ("VehAge", "negative", int((p.VehAge < 0).sum())), ("PremTot", "<= 0", int((p.PremTot <= 0).sum())),
    ], columns=["variable", "rule", "records"])
    rng.to_csv(TAB / "s03_range_checks.csv", index=False)
    ck.add("no driver younger than 18", (p.DrivAge >= 18).all())
    ck.add("bonus-malus inside documented 50-350 range", rng.loc[2, "records"] == 0)
    ck.add("licence count at least 1", rng.loc[3, "records"] == 0)
    ck.add("premium strictly positive", rng.loc[6, "records"] == 0)
    R["vehage_over_30"] = int((p.VehAge > 30).sum()); R["age_over_90"] = int((p.DrivAge > 90).sum())
    ex.append(("EX-01", "prem", "Implausible vehicle ages (over 30 years, maximum %d)" % p.VehAge.max(), R["vehage_over_30"],
               round(p[p.VehAge > 30].PremTot.sum() / tot_prem * 100, 3), 0, "Keep. Banded as 15+ in models so extremes cannot drive coefficients.", "Immaterial share of premium; banding removes leverage.", "Low"))

    # 2. categorical consistency -----------------------------------------------------------
    cats = ["DrivGender", "MaritalStatus", "PayFreq", "JobCode", "VehClass", "VehPower", "VehGas", "VehUsage", "Garage", "Area", "Region", "Channel", "Marketing"]
    rows = []
    for c in cats:
        vc = p[c].value_counts(dropna=False)
        for k, v in vc.items():
            rows.append((c, "NaN" if pd.isna(k) else k, int(v), round(v / len(p) * 100, 2), (not pd.isna(k)) and (str(k) != str(k).strip())))
    catdf = pd.DataFrame(rows, columns=["variable", "level", "records", "pct", "has_whitespace"])
    catdf.to_csv(TAB / "s03_category_levels.csv", index=False)
    ck.add("no category label has stray whitespace", not catdf.has_whitespace.any())
    thin = catdf[(catdf.pct < 0.2) & (catdf.level != "NaN")]
    R["thin_levels"] = thin[["variable", "level", "records"]].to_dict("records")
    ex.append(("EX-02", "prem", "Thin category levels below 0.2% of records: " + ", ".join(f"{r.variable}={r.level}" for r in thin.itertuples()),
               int(thin.records.sum()), None, None, "Merge into neighbouring levels for modelling (Area A10/A12 into A9, VehPower P2-P5 together and P16+ together, Retailer into Other).",
               "Single-level coefficients on a handful of records are noise.", "Low"))

    # 3. duplicated premium policy-year keys -----------------------------------------------
    dk = p[p.duplicated(["IDpol", "Year"], keep=False)].sort_values(["IDpol", "Year"]).copy()
    dk["rec"] = dk.groupby(["IDpol", "Year"]).cumcount()
    a, b = dk[dk.rec == 0].set_index(["IDpol", "Year"]), dk[dk.rec == 1].set_index(["IDpol", "Year"])
    ratio = (b.PremTot / a.PremTot).round(4)
    diffcols = [c for c in p.columns if c not in ("IDpol", "Year") and not c.startswith("Prem")]
    changed = {k: [c for c in diffcols if str(a.loc[k, c]) != str(b.loc[k, c])] for k in a.index}
    dupdet = pd.DataFrame({"PremTot_first": a.PremTot, "PremTot_second": b.PremTot, "ratio_second_to_first": ratio,
                           "attributes_that_differ": pd.Series({k: ",".join(v) or "none" for k, v in changed.items()})})
    dupdet.to_csv(TAB / "s03_duplicate_premium_keys.csv")
    dup_idpol = sorted(set(dk.IDpol))
    R["dup_keys"] = int(len(a)); R["dup_ratio_min"] = float(ratio.min()); R["dup_ratio_max"] = float(ratio.max())
    R["dup_premium_share_pct"] = round(dk.PremTot.sum() / tot_prem * 100, 4)
    ck.add("duplicate premium keys located (6 policy-year keys, 12 rows)", len(a) == 6 and len(dk) == 12, f"{len(a)} keys")
    ex.append(("EX-03", "prem", f"Policy-year keys with two premium rows ({len(a)} keys, {len(dk)} rows, {len(set(dk.IDpol))} policies). Second row carries {ratio.min():.3f}-{ratio.max():.3f} times the first row's premium; some rating attributes also differ.",
               len(dk), R["dup_premium_share_pct"], int(f.merge(dk[["IDpol", "Year"]].drop_duplicates(), on=["IDpol", "Year"])[G].sum().sum()),
               "Exclude the affected policy-years from the validated cohort and report them as an exception cohort. Raw totals still include them.",
               "Grain is ambiguous (re-rating, endorsement, or data duplication cannot be told apart). Effect on totals is tiny, shown in S04 sensitivity.", "Low"))

    # 4. claim-record integrity ------------------------------------------------------------
    full_dup = int(s.duplicated(["IDpol", "OccurDate", "Payment", "IDclaim", "Guarantee"]).sum())
    near_dup = int(s.duplicated(["IDpol", "OccurDate", "Payment", "Guarantee"]).sum())
    shared = s[s.IDclaim.duplicated(keep=False)]
    sg = shared.groupby("IDclaim").agg(n=("IDpol", "size"), pols=("IDpol", "nunique"), pays=("Payment", "nunique"), gars=("Guarantee", "nunique"), dates=("OccurDate", "nunique"))
    R.update(full_dup_claims=full_dup, near_dup_claims=near_dup, shared_idclaim_ids=int(len(sg)), shared_idclaim_rows=int(len(shared)),
             shared_all_same_payment=bool((sg.pays == 1).all()), shared_all_same_guarantee=bool((sg.gars == 1).all()),
             shared_all_different_policies=bool((sg.pols == sg.n).all()))
    ck.add("no fully duplicated claim rows", full_dup == 0)
    ex.append(("EX-04", "sev", f"IDclaim is shared by {len(sg)} groups ({len(shared)} rows). In every group the payment and guarantee agree "
               f"({R['shared_all_same_payment']}, {R['shared_all_same_guarantee']}) while the policies differ ({R['shared_all_different_policies']}), so these are different claims on different policies.",
               len(shared), None, len(shared), "Keep all rows. Never use IDclaim as a unique key. Reconcile on IDpol+Year+Guarantee.",
               "Reconciliation to freq counts (S04) proves each row is a separate claim.", "Low"))
    if near_dup:
        nd = s[s.duplicated(["IDpol", "OccurDate", "Payment", "Guarantee"], keep=False)]
        ex.append(("EX-05", "sev", f"{near_dup} pair(s) of claims identical on policy, date, payment and guarantee but with different IDclaim", len(nd), None, len(nd),
                   "Keep. Freq counts include both claims.", "Cannot tell a true duplicate from two similar claims; immaterial to totals.", "Low"))

    # 5. claim payments --------------------------------------------------------------------
    zero = s[s.Payment == 0]
    zg = s.groupby("Guarantee").apply(lambda d: pd.Series({"claims": len(d), "zero_payment": int((d.Payment == 0).sum())}), include_groups=False)
    zg["zero_pct"] = (zg.zero_payment / zg.claims * 100).round(2)
    zg.to_csv(TAB / "s03_zero_payments_by_guarantee.csv")
    R["zero_payment_claims"] = int(len(zero)); R["zero_payment_pct"] = round(len(zero) / len(s) * 100, 2)
    ck.add("no negative payments", (s.Payment >= 0).all())
    ex.append(("EX-06", "sev", f"{len(zero)} claims ({R['zero_payment_pct']}%) with zero payment (no-payment closures or recoveries cannot be told apart)", len(zero), None, len(zero),
               "Keep in claim counts. Severity models use paid amounts above zero; frequency counts every recorded claim. Sensitivity in S09.",
               "A zero may be a closed-without-payment claim or an unpaid open claim; the source does not say.", "Medium"))
    top = s.sort_values("Payment", ascending=False).head(10)
    R["top_payment"] = int(top.Payment.iloc[0]); R["top_payment_share_pct"] = round(top.Payment.iloc[0] / s.Payment.sum() * 100, 2)
    R["top10_share_pct"] = round(top.Payment.sum() / s.Payment.sum() * 100, 2)
    ex.append(("EX-07", "sev", f"Extreme payments: largest claim {R['top_payment']:,} is {R['top_payment_share_pct']}% of all payments; top 10 are {R['top10_share_pct']}%", 10, None, 10,
               "Keep. Cap in severity models and load the excess at portfolio level (S09, S11).", "Uncapped means are unstable and cannot support segment-level pricing.", "High"))
    top.to_csv(TAB / "s03_top10_claims.csv", index=False)

    # 6. dates -----------------------------------------------------------------------------
    R["unparseable_dates"] = int(s.OccurDt.isna().sum()); R["date_min"] = str(s.OccurDt.min().date()); R["date_max"] = str(s.OccurDt.max().date())
    ck.add("all claim dates parse", s.OccurDt.isna().sum() == 0)
    ck.add("claim dates fall in 2003-2004", s.OccurYear.isin([2003, 2004]).all())
    ex.append(("EX-08", "sev", "Only one date per claim: occurrence. No reporting, payment or valuation date.", len(s), None, len(s),
               "Claim development, IBNR and valuation maturity cannot be assessed. Payments are treated as paid-to-date, not ultimate.", "See limitations.", "High"))

    # 7. premium reconciliation ------------------------------------------------------------
    diff = (p[COMP].sum(axis=1) - p.PremTot).abs()
    R["premium_component_max_abs_diff"] = float(diff.max())
    ck.add("premium components sum to PremTot on every row", diff.max() < 0.05, f"max abs diff {diff.max():.4f}")
    q1, q3 = p.PremTot.quantile([.25, .75]); fence = q3 + 3 * (q3 - q1)
    out = p[p.PremTot > fence]
    R["premium_extreme_n"] = int(len(out)); R["premium_extreme_max"] = float(p.PremTot.max()); R["premium_extreme_share_pct"] = round(out.PremTot.sum() / tot_prem * 100, 2)
    ex.append(("EX-09", "prem", f"Premium above the 3xIQR fence ({fence:,.0f}): {len(out)} policy-years, maximum {p.PremTot.max():,.0f}", len(out), R["premium_extreme_share_pct"], None,
               "Keep. Plausible for high-value vehicles; segment totals use sums not means.", "Could include mis-keyed premiums; none provable.", "Low"))

    # 8. structure: multi-vehicle, marketing, channel-region ---------------------------------
    p["stem"] = stem(p.IDpol)
    veh = p.groupby("stem").IDpol.nunique()
    multi = veh[veh > 1].index
    R["stems"] = int(len(veh)); R["multi_vehicle_stems"] = int(len(multi)); R["multi_vehicle_stem_pct"] = round(len(multi) / len(veh) * 100, 1)
    R["policy_ids_in_multi_stems_pct"] = round(p.drop_duplicates("IDpol").stem.isin(multi).mean() * 100, 1)
    R["premium_in_multi_stems_pct"] = round(p[p.stem.isin(multi)].PremTot.sum() / tot_prem * 100, 1)
    ex.append(("EX-10", "prem/freq/sev", f"{R['multi_vehicle_stems']:,} of {R['stems']:,} policy stems ({R['multi_vehicle_stem_pct']}%) hold several IDpol (different vehicle or driver attributes). {R['policy_ids_in_multi_stems_pct']}% of IDpol sit in a multi-record stem.",
               int(p.stem.isin(multi).sum()), R["premium_in_multi_stems_pct"], None,
               "Keep. All train/test splits and cross-validation group by stem (stricter than grouping by IDpol).", "Records of one household are correlated; standard errors from GLMs are slightly optimistic.", "Medium"))
    mk = pd.crosstab(p.Marketing, p.Garage)
    R["marketing_equals_garage"] = bool(((mk > 0).sum(axis=1) == 1).all() and ((mk > 0).sum(axis=0) == 1).all())
    ck.add("Marketing code maps one-to-one to Garage", R["marketing_equals_garage"])
    ex.append(("EX-11", "prem", "Marketing (M1-M4) is a one-to-one relabelling of Garage (Closed zbox, Closed collective, Opened collective, Street).", len(p), None, None,
               "Drop Marketing from all models and segment views; keep Garage.", "Carries no independent information. Avoids a perfectly collinear pair.", "Low"))
    cr = pd.crosstab(p.Channel, p.Region)
    R["channel_B_only_hq"] = bool(cr.loc["B", ["Center", "Paris area", "South West"]].sum() == 0)
    R["channel_L_no_hq"] = bool(cr.loc["L", "Headquarters"] == 0)
    cr.to_csv(TAB / "s03_channel_by_region.csv")
    ex.append(("EX-12", "prem", "Channel and Region are entangled: channel B appears only in Headquarters, channel L never in Headquarters.", len(p), None, None,
               "Compare channels within region and with both factors in the model. Raw channel comparisons are not reported as channel effects.", "Channel B effect is identifiable only against channel A inside Headquarters.", "Medium"))

    # 9. missingness -----------------------------------------------------------------------
    p["miss"] = p.MaritalStatus.isna()
    R["marital_missing_pct"] = round(p.miss.mean() * 100, 2)
    R["marital_job_joint"] = bool((p.MaritalStatus.isna() == p.JobCode.isna()).all())
    miss_tab = pd.concat({"Year": p.groupby("Year").miss.mean(), "Channel": p.groupby("Channel").miss.mean(),
                          "Region": p.groupby("Region").miss.mean(), "Garage": p.groupby("Garage").miss.mean(),
                          "PayFreq": p.groupby("PayFreq").miss.mean()}).mul(100).round(1).rename("pct_missing").reset_index()
    miss_tab.columns = ["variable", "level", "pct_missing"]
    miss_tab.to_csv(TAB / "s03_missingness_marital_job.csv", index=False)
    ck.add("MaritalStatus and JobCode are missing on exactly the same records", R["marital_job_joint"])
    # is missingness informative for claims? 2003, unique keys, within region
    dkeys = p[p.duplicated(["IDpol", "Year"], keep=False)][["IDpol", "Year"]].drop_duplicates()
    pu = p.merge(dkeys, how="left", indicator=True, on=["IDpol", "Year"]); pu = pu[pu._merge == "left_only"].drop(columns="_merge")
    pf = pu.merge(f, on=["IDpol", "Year"], how="inner"); pf["claims"] = pf[G].sum(axis=1)
    pf = pf[pf.Year == 2003]
    rrs = []
    for reg, d in pf.groupby("Region"):
        a_, b_ = d[d.miss], d[~d.miss]
        if len(a_) > 200 and len(b_) > 200:
            rr, lo, hi = rr_ci(a_.claims.sum(), len(a_), b_.claims.sum(), len(b_))
            rrs.append((reg, len(a_), len(b_), a_.claims.mean(), b_.claims.mean(), rr, lo, hi))
    rrdf = pd.DataFrame(rrs, columns=["region", "n_missing", "n_recorded", "freq_missing", "freq_recorded", "rate_ratio", "ci_low", "ci_high"])
    rrdf.to_csv(TAB / "s03_missingness_informativeness.csv", index=False)
    R["missingness_rr"] = rrdf.round(3).to_dict("records")
    ex.append(("EX-13", "prem", f"MaritalStatus and JobCode missing on {R['marital_missing_pct']}% of records, always together, and structured by region (South West almost fully missing) and channel (B 95%). Same in both years.",
               int(p.miss.sum()), round(p[p.miss].PremTot.sum() / tot_prem * 100, 1), None,
               "Do not drop. Do not impute. Exclude both variables from the base tariff model and run a sensitivity on the recorded subset (S09).",
               "Missingness follows how the data were collected by region, not random chance. Dropping rows would delete South West and channel B.", "Medium"))

    # 10. coverage mismatches ---------------------------------------------------------------
    cov = pu.merge(f, on=["IDpol", "Year"])
    mp = {"Damage": ["PremDamAll", "PremAcc1", "PremAcc2"], "Fire": ["PremFire"], "Theft": ["PremTheft"], "Windscreen": ["PremWindscreen"], "TPL": ["PremTPLM", "PremTPLV"], "Other": ["PremLegal", "PremServ"]}
    rows = []
    for y in (2003, 2004):
        cy = cov[cov.Year == y]
        for g, cols in mp.items():
            hold = cy[cols].sum(axis=1) > 0
            rows.append((y, g, "+".join(cols), int(cy[g].sum()), int(cy.loc[~hold, g].sum()), round(cy.loc[~hold, g].sum() / max(cy[g].sum(), 1) * 100, 2)))
    mm = pd.DataFrame(rows, columns=["year", "guarantee", "premium_components_tested", "claims", "claims_on_zero_premium_cover", "pct"])
    mm.to_csv(TAB / "s03_claims_on_zero_premium_cover.csv", index=False)
    own = mm[mm.guarantee.isin(["Damage", "Fire", "Theft", "Windscreen"])]
    R["zero_cover_claims_2003"] = int(own[own.year == 2003].claims_on_zero_premium_cover.sum())
    R["zero_cover_claims_2004"] = int(own[own.year == 2004].claims_on_zero_premium_cover.sum())
    R["zero_cover_pct_2003"] = round(own[own.year == 2003].claims_on_zero_premium_cover.sum() / own[own.year == 2003].claims.sum() * 100, 2)
    R["zero_cover_pct_2004"] = round(own[own.year == 2004].claims_on_zero_premium_cover.sum() / own[own.year == 2004].claims.sum() * 100, 2)
    ex.append(("EX-14", "prem+freq", f"Claims on a guarantee whose mapped premium component is zero: {R['zero_cover_claims_2003']} in 2003 ({R['zero_cover_pct_2003']}% of own-damage claims) but {R['zero_cover_claims_2004']} in 2004 ({R['zero_cover_pct_2004']}%).",
               R["zero_cover_claims_2003"] + R["zero_cover_claims_2004"], None, R["zero_cover_claims_2003"] + R["zero_cover_claims_2004"],
               "Keep all claims. Models carry a cover-held flag. Treat the 2004 matched cohort as exploratory because cover and claim records disagree about ten times more often than in 2003.",
               "A mid-year change of cover or renewal date would produce this pattern; the source gives no policy inception, expiry or cover-change dates to test it (claim occurrence dates do exist).", "Medium"))
    # same IDpol in both years: median recorded premium change (descriptive only, not a tariff change)
    a3 = pu[pu.Year == 2003].set_index("IDpol"); b4 = pu[pu.Year == 2004].set_index("IDpol"); both = a3.index.intersection(b4.index)
    chg = (b4.loc[both, "PremTot"] / a3.loc[both, "PremTot"])
    R["continuing_policies"] = int(len(both)); R["median_premium_ratio_2004_to_2003"] = round(float(chg.median()), 4)
    R["p25_premium_ratio"] = round(float(chg.quantile(.25)), 4); R["p75_premium_ratio"] = round(float(chg.quantile(.75)), 4)

    # 11. year-policy population note ------------------------------------------------------
    ex.append(("EX-15", "prem vs freq", "2004 premium exists for only part of the policy population (see S04).", None, None, None,
               "Handled by cohort design in S04, not by dropping or imputing.", "See S04.", "High"))

    exdf = pd.DataFrame(ex, columns=["exception_id", "dataset", "issue", "records_affected", "premium_share_pct", "claims_affected", "treatment", "rationale", "residual_risk"])
    exdf.to_csv(TAB / "s03_exception_register.csv", index=False)

    # chart: missingness by region and channel
    plt = style()
    fig, axs = plt.subplots(1, 2, figsize=(9, 3.4), gridspec_kw={"width_ratios": [4, 3]})
    for ax, var in zip(axs, ["Region", "Channel"]):
        d = miss_tab[miss_tab.variable == var].sort_values("pct_missing")
        ax.barh(d.level, d.pct_missing, color=PAL[0], height=0.55)
        for y, v in enumerate(d.pct_missing):
            ax.text(v + 1.5, y, f"{v:.0f}%", va="center", fontsize=8.5, color=INK2)
        ax.set_xlim(0, 112); ax.set_title(f"Marital status and occupation not recorded, by {var.lower()}", loc="left", fontsize=9.5)
        ax.set_xlabel("% of policy-year records")
        ax.grid(axis="y", visible=False)
    fig.tight_layout(); savefig(fig, "s03_missingness")

    save_result("S03", R)
    ck.finish()
    log_evidence("S03", "Find every data problem that could distort a pricing conclusion, and decide treatment before modelling.",
                 "Range, category, duplicate, claim-integrity, date, premium-reconciliation, structure, missingness and cover-mismatch checks; exception register with treatments.",
                 "src/data_validation/step03_quality.py; outputs/tables/s03_*.csv",
                 f"{ck.summary()}. Premium components reconcile on every row (max diff {R['premium_component_max_abs_diff']:.4f}).",
                 f"{len(exdf)} exceptions logged. Key: 6 duplicate premium keys; IDclaim shared across different policies; Marketing equals Garage; Channel and Region entangled; {R['marital_missing_pct']}% marital/job missing by region; largest claim is {R['top_payment_share_pct']}% of all payments.",
                 "Nothing in the data forces a record deletion. The real risks are the tail, the 2004 premium gap and structured missingness.",
                 "Causes of duplicates and missingness are not documented by the source and are not guessed.", "Done", "n/a", "S04 reconciliation")
    print("S03 done", ck.summary(), len(exdf), "exceptions")


if __name__ == "__main__":
    run()
