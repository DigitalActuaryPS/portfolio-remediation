"""STEP 4: reconcile premium, frequency and severity; build cohorts; Gate G1."""
import pandas as pd, numpy as np
from scipy import stats
from src.common import *

STEP = "S04"


def smd(a, b):
    sp = np.sqrt((a.var() + b.var()) / 2)
    return float((a.mean() - b.mean()) / sp) if sp > 0 else 0.0


def run():
    ck = Checks(STEP)
    p, f, s = load_raw()
    R = {}
    s = s.copy()
    s["Year"] = pd.to_datetime(s.OccurDate).dt.year
    s["Month"] = pd.to_datetime(s.OccurDate).dt.month
    raw_prem_total, raw_claims, raw_pay = p.PremTot.sum(), len(s), float(s.Payment.sum())

    # ---- claims: freq vs sev by IDpol+Year+Guarantee -------------------------------------------
    fl = f.melt(id_vars=["IDpol", "Year"], value_vars=G, var_name="Guarantee", value_name="n_freq")
    fl = fl[fl.n_freq > 0]
    sk = s.groupby(["IDpol", "Year", "Guarantee"]).agg(n_sev=("Payment", "size"), paid=("Payment", "sum")).reset_index()
    rec = fl.merge(sk, on=["IDpol", "Year", "Guarantee"], how="outer", indicator=True)
    rec[["n_freq", "n_sev"]] = rec[["n_freq", "n_sev"]].fillna(0)
    mism = rec[rec.n_freq != rec.n_sev]
    R["claim_cells"] = int(len(rec)); R["claim_cell_mismatches"] = int(len(mism))
    R["claims_freq"] = int(f[G].sum().sum()); R["claims_sev"] = int(len(s))
    byg = pd.DataFrame({"freq_count": f[G].sum(), "sev_count": s.groupby("Guarantee").size()}).astype(int)
    byg["difference"] = byg.freq_count - byg.sev_count
    byg.to_csv(TAB / "s04_claim_reconciliation_by_guarantee.csv")
    byy = pd.DataFrame({"freq_count": f.groupby("Year")[G].sum().sum(axis=1), "sev_count": s.groupby("Year").size()}).astype(int)
    byy["difference"] = byy.freq_count - byy.sev_count
    byy.to_csv(TAB / "s04_claim_reconciliation_by_year.csv")
    ck.add("claim counts equal by guarantee", (byg.difference == 0).all())
    ck.add("claim counts equal by year", (byy.difference == 0).all())
    ck.add("claim counts equal on every IDpol+Year+Guarantee cell", len(mism) == 0, f"{len(rec)} cells")
    ck.add("every claim cell sits on a policy-year present in freq", (rec._merge != "right_only").all())

    # ---- policy-year grid and cohort assignment ----------------------------------------------------
    dupkeys = p[p.duplicated(["IDpol", "Year"], keep=False)][["IDpol", "Year"]].drop_duplicates().assign(dup=True)
    pu = p.merge(dupkeys, on=["IDpol", "Year"], how="left"); pu["dup"] = pu.dup.fillna(False).astype(bool)
    pu_clean = pu[~pu.dup].drop(columns="dup")
    assert not pu_clean.duplicated(["IDpol", "Year"]).any()
    grid = f.copy()
    grid = grid.merge(pu_clean, on=["IDpol", "Year"], how="left", validate="one_to_one", indicator="_prem")
    grid["has_prem"] = grid._prem == "both"; grid = grid.drop(columns="_prem")
    grid = grid.merge(dupkeys, on=["IDpol", "Year"], how="left"); grid["dup"] = grid.dup.fillna(False).astype(bool)
    grid["cohort"] = np.select(
        [grid.dup, (grid.Year == 2003) & grid.has_prem, (grid.Year == 2004) & grid.has_prem, (grid.Year == 2003) & ~grid.has_prem, (grid.Year == 2004) & ~grid.has_prem],
        ["X_dup_premium_key", "C1_validated_2003", "C2_matched_2004", "X_no_premium_2003", "C3_unmatched_2004"], "unassigned")
    assert (grid.cohort != "unassigned").all()
    # payments to policy-year (aggregate first so the join cannot multiply rows)
    pay = s.pivot_table(index=["IDpol", "Year"], columns="Guarantee", values="Payment", aggfunc="sum", fill_value=0)
    pay.columns = [f"Paid_{c}" for c in pay.columns]; pay = pay.reset_index()
    grid = grid.merge(pay, on=["IDpol", "Year"], how="left", validate="one_to_one")
    for g in G:
        grid[f"Paid_{g}"] = grid[f"Paid_{g}"].fillna(0.0)
    grid["Claims"] = grid[G].sum(axis=1); grid["Paid"] = grid[[f"Paid_{g}" for g in G]].sum(axis=1)
    grid["stem"] = stem(grid.IDpol)

    # ---- controls: nothing lost, nothing multiplied --------------------------------------------------
    ck.add("grid rows equal freq rows (no multiplication)", len(grid) == len(f), f"{len(grid)}")
    ck.add("claims in grid equal source claims", int(grid.Claims.sum()) == raw_claims)
    ck.add("payments in grid equal source payments", abs(grid.Paid.sum() - raw_pay) < 0.5, f"{grid.Paid.sum():,.0f}")
    vp = grid[grid.has_prem & ~grid.dup].PremTot.sum() + dupkeys.merge(p, on=["IDpol", "Year"]).PremTot.sum()
    ck.add("premium in grid plus duplicate-key premium equals source premium", abs(vp - raw_prem_total) < 0.5, f"{vp:,.1f} vs {raw_prem_total:,.1f}")
    ck.add("premium rows with no freq record", len(pu_clean.merge(f[["IDpol", "Year"]], on=["IDpol", "Year"], how="left", indicator=True).query("_merge=='left_only'")) == 0)

    part = grid.groupby("cohort").agg(policy_years=("IDpol", "size"), premium=("PremTot", "sum"), claims=("Claims", "sum"), paid=("Paid", "sum"))
    part.loc["X_dup_premium_key", "premium"] = dupkeys.merge(p, on=["IDpol", "Year"]).PremTot.sum()
    part["claim_freq_per_policy_year"] = part.claims / part.policy_years
    part["paid_per_policy_year"] = part.paid / part.policy_years
    part.loc["TOTAL"] = [part.policy_years.sum(), part.premium.sum(), part.claims.sum(), part.paid.sum(), np.nan, np.nan]
    part.to_csv(TAB / "s04_cohort_partition.csv")
    ck.add("cohorts partition the freq grid exactly", int(part.loc["TOTAL", "policy_years"]) == len(f))
    ck.add("cohort claims add to source claims", int(part.loc["TOTAL", "claims"]) == raw_claims)
    ck.add("cohort premium adds to source premium", abs(part.loc["TOTAL", "premium"] - raw_prem_total) < 0.5)
    R["cohorts"] = {k: {c: (None if pd.isna(v) else float(v)) for c, v in r.items()} for k, r in part.iterrows()}

    # ---- the 2004 population mismatch -------------------------------------------------------------------
    g4 = grid[grid.Year == 2004]
    g3 = grid[grid.Year == 2003]
    um = g4[g4.cohort == "C3_unmatched_2004"]; mt = g4[g4.cohort == "C2_matched_2004"]
    R["unmatched_2004_n"] = int(len(um)); R["unmatched_2004_pct_of_grid"] = round(len(um) / len(g4) * 100, 1)
    R["unmatched_2004_claims"] = int(um.Claims.sum()); R["unmatched_2004_claim_share_pct"] = round(um.Claims.sum() / g4.Claims.sum() * 100, 1)
    R["unmatched_2004_paid"] = float(um.Paid.sum()); R["unmatched_2004_paid_share_pct"] = round(um.Paid.sum() / g4.Paid.sum() * 100, 1)
    ids_um = set(um.IDpol)
    prev = g3[g3.IDpol.isin(ids_um)]
    R["unmatched_2004_all_have_2003_premium"] = bool(prev.has_prem.all())
    # 2003 attributes: later-continuing vs not (both groups have 2003 premium)
    g3p = g3[g3.cohort == "C1_validated_2003"].copy()
    g3p["continues"] = g3p.IDpol.isin(set(mt.IDpol))
    num = ["DrivAge", "BonusMalus", "VehAge", "LicenceNb", "PremTot"]
    sm = {c: smd(g3p[g3p.continues][c], g3p[~g3p.continues][c]) for c in num}
    sm["claims_2003_per_policy"] = smd(g3p[g3p.continues].Claims, g3p[~g3p.continues].Claims)
    cat = ["DrivGender", "PayFreq", "VehClass", "VehGas", "VehUsage", "Garage", "Area", "Region", "Channel"]
    cv = {}
    for c in cat:
        ct = pd.crosstab(g3p[c], g3p.continues); chi2, pv, _, _ = stats.chi2_contingency(ct)
        cv[c] = dict(chi2=float(chi2), p=float(pv), cramers_v=float(np.sqrt(chi2 / (ct.values.sum() * (min(ct.shape) - 1)))))
    R["continuation_rate_pct"] = round(g3p.continues.mean() * 100, 1)
    R["smd_2003_attrs"] = {k: round(v, 3) for k, v in sm.items()}
    R["cramers_v_2003_attrs"] = {k: round(v["cramers_v"], 3) for k, v in cv.items()}
    sel = pd.DataFrame({"standardised_diff_continuing_minus_not": pd.Series(sm)}).round(3)
    sel.to_csv(TAB / "s04_selectivity_numeric.csv"); pd.DataFrame(cv).T.round(4).to_csv(TAB / "s04_selectivity_categorical.csv")
    by_ch = g3p.groupby("Channel").continues.agg(["mean", "size"]).round(3); by_ch.to_csv(TAB / "s04_continuation_by_channel.csv")
    # claim frequency of the two groups in both years
    fr = pd.DataFrame({
        "2003_claims_per_policy": [g3p[g3p.continues].Claims.mean(), g3p[~g3p.continues].Claims.mean()],
        "2004_claims_per_policy": [g4[g4.IDpol.isin(set(mt.IDpol))].Claims.mean(), g4[g4.IDpol.isin(set(um.IDpol))].Claims.mean()]},
        index=["has 2004 premium", "no 2004 premium"]).round(4)
    fr.to_csv(TAB / "s04_claim_freq_by_continuation.csv")
    R["freq_2003_continuing"] = float(fr.iloc[0, 0]); R["freq_2003_not"] = float(fr.iloc[1, 0]); R["freq_2004_matched"] = float(fr.iloc[0, 1]); R["freq_2004_unmatched"] = float(fr.iloc[1, 1])
    # timing of 2004 claims: partial-year exposure signal (shares of each group's own claims, not exposure-adjusted)
    s4 = s[s.Year == 2004].copy()
    s4["grp"] = np.where(s4.IDpol.isin(ids_um), "no 2004 premium", np.where(s4.IDpol.isin(set(mt.IDpol)), "has 2004 premium", "other"))
    mon = pd.crosstab(s4.Month, s4.grp, normalize="columns").drop(columns="other", errors="ignore")
    mon.round(4).to_csv(TAB / "s04_2004_claim_month_share.csv")
    h1 = s4.assign(h1=s4.Month <= 6).groupby("grp").h1.mean()
    R["h1_share_no_prem_2004"] = round(float(h1.get("no 2004 premium", np.nan)) * 100, 1); R["h1_share_has_prem_2004"] = round(float(h1.get("has 2004 premium", np.nan)) * 100, 1)
    # severity comparison
    R["mean_paid_per_claim_2004_matched"] = float(s4[s4.grp == "has 2004 premium"].Payment.mean()); R["mean_paid_per_claim_2004_unmatched"] = float(s4[s4.grp == "no 2004 premium"].Payment.mean())
    # coverage of exclusions on validated 2003
    r03 = grid[grid.Year == 2003]
    R["validated_2003_pct_of_2003_policy_years"] = round((r03.cohort == "C1_validated_2003").mean() * 100, 3)
    raw03_prem = p[p.Year == 2003].PremTot.sum(); R["raw_2003_premium"] = float(raw03_prem)
    R["validated_2003_premium"] = float(part.loc["C1_validated_2003", "premium"]); R["validated_2003_premium_pct_of_raw"] = round(R["validated_2003_premium"] / raw03_prem * 100, 3)
    R["validated_2003_claims_pct_of_2003"] = round(r03[r03.cohort == "C1_validated_2003"].Claims.sum() / r03.Claims.sum() * 100, 3)
    R["validated_2003_paid_pct_of_2003"] = round(r03[r03.cohort == "C1_validated_2003"].Paid.sum() / r03.Paid.sum() * 100, 3)
    R["matched_2004_premium_pct_of_raw_2004"] = round(float(part.loc["C2_matched_2004", "premium"]) / p[p.Year == 2004].PremTot.sum() * 100, 2)
    R["unmatched_2004_claims_pct_of_total_claims"] = round(um.Claims.sum() / raw_claims * 100, 1)
    # dup-key sensitivity: 2003 premium if the duplicate rows were kept (first / second)
    d3 = dupkeys[dupkeys.Year == 2003].merge(p, on=["IDpol", "Year"])
    R["dup_sens_2003_premium_delta_pct"] = round(d3.PremTot.sum() / raw03_prem * 100, 4)

    # ---- save processed tables -----------------------------------------------------------------------------------
    grid.to_parquet(PROC / "policy_year_all.parquet", index=False)
    s.to_parquet(PROC / "claims.parquet", index=False)
    grid[grid.cohort == "C1_validated_2003"].to_parquet(PROC / "cohort_C1_validated_2003.parquet", index=False)
    grid[grid.cohort == "C2_matched_2004"].to_parquet(PROC / "cohort_C2_matched_2004.parquet", index=False)
    grid[grid.cohort == "C3_unmatched_2004"].drop(columns=[c for c in p.columns if c not in ("IDpol", "Year")], errors="ignore").to_parquet(PROC / "cohort_C3_unmatched_2004.parquet", index=False)
    grid[grid.cohort.isin(["X_dup_premium_key", "X_no_premium_2003"])].to_parquet(PROC / "exceptions_dup_or_no_premium.parquet", index=False)

    # ---- gate G1 -----------------------------------------------------------------------------------------------------------
    g1 = ("CONDITIONAL PASS. Portfolio-level technical pricing conclusions are authorised on the validated 2003 cohort only. "
          "The matched 2004 cohort is exploratory (selective, and cover records disagree with claims). The 2004 policy years without premium are excluded from every premium-versus-claims metric.")
    R["gate_G1"] = g1
    ck.add("validated 2003 cohort covers at least 99.9% of 2003 premium", R["validated_2003_premium_pct_of_raw"] > 99.9, str(R["validated_2003_premium_pct_of_raw"]))

    # ---- charts -----------------------------------------------------------------------------------------------------------------
    plt = style()
    fig, ax = plt.subplots(figsize=(8.6, 3.6))
    order = ["C1_validated_2003", "X_no_premium_2003", "C2_matched_2004", "C3_unmatched_2004", "X_dup_premium_key"]
    lab = ["2003 validated", "2003 no premium", "2004 matched", "2004 no premium", "Duplicate premium key"]
    vals = [part.loc[k, "policy_years"] for k in order]
    ax.barh(lab[::-1], vals[::-1], color=[PAL[0], NEUT, PAL[1], PAL[3], NEUT][::-1], height=0.55)
    for y, v in enumerate(vals[::-1]):
        ax.text(v + 400, y, f"{v:,.0f}", va="center", fontsize=8.5, color=INK2)
    ax.set_xlim(0, 38000); ax.set_xlabel("policy-year records"); ax.set_title("Where the 64,234 policy-year records sit", loc="left"); ax.grid(axis="y", visible=False)
    fig.tight_layout(); savefig(fig, "s04_cohort_partition")
    fig, ax = plt.subplots(figsize=(8.6, 3.4))
    m = mon.reindex(range(1, 13)).fillna(0)
    for c in m.columns:
        ax.plot(m.index, m[c] * 100, color=PAL[0] if c == "has 2004 premium" else PAL[1], lw=2, marker="o", ms=4)
        ax.text(12.15, m[c].iloc[-1] * 100, c, va="center", fontsize=8.5, color=INK2)
    ax.set_xlim(1, 15.2); ax.set_xticks(range(1, 13)); ax.set_xlabel("claim occurrence month, 2004"); ax.set_ylabel("% of the group's 2004 claims")
    ax.set_title("2004 claim timing by premium-record status (shares of each group, not exposure-adjusted)", loc="left", fontsize=9.5)
    fig.tight_layout(); savefig(fig, "s04_2004_claim_timing")

    save_result("S04", R)
    n = ck.finish()
    log_evidence("S04", "Prove premiums, claim counts and payments reconcile across files, and fix the populations that conclusions may rest on.",
                 "Reconciled freq to sev on every policy-year-guarantee cell; built a one-to-one policy-year grid; partitioned it into validated 2003, matched 2004, unmatched 2004 and exception cohorts; tested whether the cohorts differ.",
                 "src/data_preparation/step04_reconcile.py; data/processed/*.parquet; outputs/tables/s04_*.csv",
                 f"{ck.summary()}. Zero mismatches on {R['claim_cells']:,} claim cells; premium, claims and payments reconcile to source after every join.",
                 f"Validated 2003 cohort = {part.loc['C1_validated_2003','policy_years']:,.0f} policy-years, {R['validated_2003_premium_pct_of_raw']}% of 2003 premium. {R['unmatched_2004_n']:,} 2004 policy-years ({R['unmatched_2004_pct_of_grid']}%) have no premium but carry {R['unmatched_2004_claims']:,} claims ({R['unmatched_2004_claim_share_pct']}% of 2004 claims). Policies without a 2004 premium row had lower claim frequency in both years ({R['freq_2003_not']:.3f} vs {R['freq_2003_continuing']:.3f} in 2003).",
                 "2003 is the defensible base. The 2004 premium gap is selective on claim experience, so 2004 cannot be treated as a representative sample or as retention evidence.",
                 "The source does not explain why 2004 premium rows are missing. Lapse, sampling and mid-year cover changes cannot be separated.",
                 "Done", "G1: conditional pass (2003 validated cohort only)", "S05 metric definitions")
    print("S04 done", ck.summary()); print(part.round(2).to_string())
    print({k: R[k] for k in ['continuation_rate_pct','freq_2003_continuing','freq_2003_not','freq_2004_matched','freq_2004_unmatched','h1_share_no_prem_2004','h1_share_has_prem_2004','unmatched_2004_claim_share_pct','unmatched_2004_paid_share_pct','smd_2003_attrs']})


if __name__ == "__main__":
    run()
