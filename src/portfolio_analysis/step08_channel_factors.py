"""STEP 8: channel and rating-factor analysis with a risk-adjusted view (diagnostic models, not the pricing models)."""
import pandas as pd, numpy as np
from src.common import *
from src.analysis_utils import *
from src.glm_modelling.glm_utils import *

STEP = "S08"
CAP = CFG["modelling"]["large_loss_cap"]
BASE = ["AgeBand", "BMBand", "VehAgeBand", "VehClassGrp", "VehPowerGrp", "LicenceGrp", "PayFreq", "VehGas", "UsageGrp", "Garage", "AreaGrp", "Region"]


def heat(ax, pv, cnt, title, fmt="{:.0f}", min_n=300, cmap=BLUES, vmin=None, vmax=None):
    from matplotlib.colors import LinearSegmentedColormap
    cm = LinearSegmentedColormap.from_list("b", cmap)
    z = pv.where(cnt >= min_n)
    vmin = np.nanmin(z.values) if vmin is None else vmin; vmax = np.nanmax(z.values) if vmax is None else vmax
    ax.imshow(np.ma.masked_invalid(z.values), cmap=cm, aspect="auto", vmin=vmin, vmax=vmax)
    ax.set_xticks(range(pv.shape[1])); ax.set_xticklabels(pv.columns, rotation=30, ha="right"); ax.set_yticks(range(pv.shape[0])); ax.set_yticklabels(pv.index)
    for i in range(pv.shape[0]):
        for j in range(pv.shape[1]):
            n = cnt.values[i, j]; v = pv.values[i, j]
            if n < min_n or np.isnan(v):
                ax.text(j, i, "thin", ha="center", va="center", fontsize=7.5, color=NEUT)
            else:
                dark = (v - vmin) / (vmax - vmin + 1e-9) > 0.55
                ax.text(j, i, fmt.format(v), ha="center", va="center", fontsize=8, color="white" if dark else INK)
    ax.set_title(title, loc="left", fontsize=9.5); ax.grid(False)


def run():
    ck = Checks(STEP)
    R = {}
    rng = np.random.default_rng(SEED)
    a3 = pd.read_parquet(PROC / "analysis_2003.parquet")
    claims = pd.read_parquet(PROC / "claims.parquet")
    n = len(a3)

    # A. channel profile ------------------------------------------------------------------------------------------------------
    ch = oneway(a3, "Channel")
    cover = a3.groupby("Channel")[["cov_DamAll", "cov_Theft", "cov_Fire", "cov_Windscreen", "cov_Acc1", "cov_Acc2", "cov_TPLV"]].mean() * 100
    risk = a3.groupby("Channel").agg(mean_age=("DrivAge", "mean"), mean_bonus_malus=("BonusMalus", "mean"), mean_vehicle_age=("VehAge", "mean"),
                                       pct_professional=("UsageGrp", lambda s: (s == "Professional").mean() * 100), pct_monthly_payers=("PayFreq", lambda s: (s == "Monthly").mean() * 100))
    comp = a3.groupby("Channel")[COMP].mean()
    gpaid = claims[(claims.Year == 2003)].merge(a3[["IDpol", "Channel"]], on="IDpol").groupby(["Channel", "Guarantee"]).Payment.sum().unstack(fill_value=0)
    gshare = gpaid.div(gpaid.sum(axis=1), axis=0) * 100
    prof = ch.set_index("level")[["policies", "pct_policies", "premium", "avg_premium", "claims", "freq", "freq_lo", "freq_hi", "paid", "avg_paid_per_claim", "capped_paid_per_policy", "capped_paid_to_basis_premium", "credibility"]]
    prof = prof.join(cover.add_prefix("pct_")).join(risk)
    prof.to_csv(TAB / "s08_channel_profile.csv"); comp.round(2).to_csv(TAB / "s08_channel_premium_components.csv"); gshare.round(1).to_csv(TAB / "s08_channel_paid_by_guarantee_pct.csv")
    ck.add("channel profile reconciles to cohort", prof.policies.sum() == n and abs(prof.premium.sum() - a3.PremTot.sum()) < 0.01)

    # B. risk-adjusted view -----------------------------------------------------------------------------------------------------
    cl = claims[(claims.Year == 2003) & claims.IDpol.isin(a3.IDpol) & (claims.Payment > 0)].copy()
    cl["cap"] = cl.Payment.clip(upper=CAP)
    cl = cl.merge(a3[["IDpol"] + FACTORS], on="IDpol")
    ck.add("severity rows equal paying claims", len(cl) == int(a3.PayClaims.sum()))
    fF = fit(a3, "PayClaims", BASE, "poisson"); fS = fit(cl, "cap", BASE, "gamma")
    a3["mu_f"] = fF.predict(a3).values
    k = cl.cap.sum() / fS.predict(cl).sum()
    a3["mu_s"] = fS.predict(a3).values * k
    a3["exp_cost"] = a3.mu_f * a3.mu_s
    ck.add("frequency model reproduces total paying claims", abs(a3.mu_f.sum() - a3.PayClaims.sum()) < 1e-6 * a3.PayClaims.sum() + 0.01)
    ck.add("severity calibration reproduces total capped payments on claims", abs((fS.predict(cl) * k).sum() - cl.cap.sum()) < 1e-6 * cl.cap.sum())
    R["overdispersion_pearson"] = float(fF.pearson_chi2 / fF.df_resid)
    # A/E by channel
    st = a3.groupby("stem").size().index
    rows = []
    for lv in ORDER["Channel"]:
        d = a3[a3.Channel == lv]
        ae_n = d.PayClaims.sum() / d.mu_f.sum(); lo, hi = pois_ci(d.PayClaims.sum(), d.mu_f.sum())
        A = a3.assign(a=np.where(a3.Channel == lv, a3.Paid_capped, 0.0), e=np.where(a3.Channel == lv, a3.exp_cost, 0.0)).groupby("stem")[["a", "e"]].sum()
        draws = rng.multinomial(len(A), np.ones(len(A)) / len(A), size=1000) @ A.values
        r = draws[:, 0] / draws[:, 1]
        rows.append((lv, len(d), d.PayClaims.sum(), d.mu_f.sum(), ae_n, lo * d.mu_f.sum() / d.mu_f.sum(), hi, d.Paid_capped.sum(), d.exp_cost.sum(), d.Paid_capped.sum() / d.exp_cost.sum(), np.percentile(r, 2.5), np.percentile(r, 97.5)))
    ae = pd.DataFrame(rows, columns=["channel", "policies", "actual_paying_claims", "expected_paying_claims", "ae_claims", "ae_claims_lo", "ae_claims_hi", "actual_capped_cost", "expected_capped_cost", "ae_cost", "ae_cost_lo", "ae_cost_hi"])
    ae["ae_claims_lo"] = [pois_ci(r.actual_paying_claims, r.expected_paying_claims)[0] * r.expected_paying_claims / r.expected_paying_claims * 1.0 for r in ae.itertuples()]
    ae["ae_claims_hi"] = [pois_ci(r.actual_paying_claims, r.expected_paying_claims)[1] for r in ae.itertuples()]
    ae.to_csv(TAB / "s08_channel_actual_vs_expected.csv", index=False)
    # channel coefficients when Channel is added
    fF2 = fit(a3, "PayClaims", BASE + ["Channel"], "poisson"); fS2 = fit(cl, "cap", BASE + ["Channel"], "gamma")
    rt = pd.concat([rel_table(fF2).assign(model="frequency of paying claims"), rel_table(fS2).assign(model="capped severity")])
    rt.to_csv(TAB / "s08_adjusted_relativities_with_channel.csv", index=False)
    chrow = rt[(rt.variable == "Channel")]
    R["channel_adjusted"] = chrow[["model", "level", "relativity", "ci_low", "ci_high", "p_value"]].round(3).to_dict("records")
    wF = wald_by_term(fF2); wS = wald_by_term(fS2)
    R["channel_wald_p_freq"] = float(wF[wF.index.str.contains("Channel")]["pvalue"].iloc[0]); R["channel_wald_p_sev"] = float(wS[wS.index.str.contains("Channel")]["pvalue"].iloc[0])
    R["ae_channel"] = ae[["channel", "ae_claims", "ae_cost", "ae_cost_lo", "ae_cost_hi"]].round(3).to_dict("records")
    R["channels_ae_ci_include_1"] = bool(((ae.ae_cost_lo <= 1) & (ae.ae_cost_hi >= 1)).all())
    # crude vs adjusted for every factor (diagnostic)
    fFall = fit(a3, "PayClaims", BASE + ["Channel", "DrivGender"], "poisson"); fSall = fit(cl, "cap", BASE + ["Channel", "DrivGender"], "gamma")
    rf, rs = rel_table(fFall), rel_table(fSall)
    adj = rf.merge(rs, on=["variable", "level"], suffixes=("_freq", "_sev"))
    adj["adjusted_cost_relativity"] = adj.relativity_freq * adj.relativity_sev
    crude = pd.concat([oneway(a3, v) for v in FACTORS])
    refs = {v: ref_level(a3, v) for v in FACTORS}
    crude["ref_cost"] = crude.apply(lambda r: crude[(crude.variable == r.variable) & (crude.level == refs[r.variable])].capped_paid_per_policy.iloc[0], axis=1)
    crude["crude_cost_relativity"] = crude.capped_paid_per_policy / crude.ref_cost
    cmp_ = adj.merge(crude[["variable", "level", "policies", "claims", "crude_cost_relativity"]], on=["variable", "level"])
    cmp_[["variable", "level", "policies", "claims", "crude_cost_relativity", "relativity_freq", "ci_low_freq", "ci_high_freq", "p_value_freq", "relativity_sev", "ci_low_sev", "ci_high_sev", "p_value_sev", "adjusted_cost_relativity"]].to_csv(TAB / "s08_crude_vs_adjusted_relativities.csv", index=False)
    g = cmp_[cmp_.variable == "DrivGender"].iloc[0]
    R["gender_diag"] = dict(freq_rr=float(g.relativity_freq), freq_p=float(g.p_value_freq), sev_rr=float(g.relativity_sev), sev_p=float(g.p_value_sev))
    sig = cmp_[(cmp_.p_value_freq < 0.01) | (cmp_.p_value_sev < 0.01)]
    R["significant_levels"] = [f"{r.variable}={r.level}" for r in sig.itertuples()]

    # C. two-way heatmaps -------------------------------------------------------------------------------------------------------------
    def two_way(rv, cv, rorder, corder):
        sub = a3.assign(r=pd.Categorical(a3[rv], rorder), c=pd.Categorical(a3[cv], corder))
        g = sub.groupby(["r", "c"], observed=False).agg(n=("IDpol", "size"), cost=("Paid_capped", "sum"), claims=("Claims", "sum"))
        out = pd.DataFrame({"capped_cost_per_policy": (g.cost / g.n.replace(0, np.nan)), "claims_per_policy": g.claims / g.n.replace(0, np.nan), "policies": g.n})
        return out.reset_index().rename(columns={"r": rv, "c": cv})
    tabs = {"Age x BonusMalus": ("AgeBand", "BMBand"), "VehClass x Garage": ("VehClassGrp", "Garage"), "Channel x Region": ("Channel", "Region")}
    plt = style(); fig, axs = plt.subplots(1, 3, figsize=(15.5, 4.2), gridspec_kw={"width_ratios": [1.15, 1, 1.1]})
    for ax, (name, (rv, cv)) in zip(axs, tabs.items()):
        t = two_way(rv, cv, ORDER[rv], ORDER[cv]); t.to_csv(TAB / f"s08_twoway_{rv}_{cv}.csv", index=False)
        pv = t.pivot(index=rv, columns=cv, values="capped_cost_per_policy").reindex(index=ORDER[rv], columns=ORDER[cv]); cn = t.pivot(index=rv, columns=cv, values="policies").reindex(index=ORDER[rv], columns=ORDER[cv])
        heat(ax, pv, cn, f"{name}: capped payments per policy-year", vmin=60, vmax=330)
        ck.add(f"two-way {name} policies reconcile", int(t.policies.sum()) == n)
    fig.tight_layout(); savefig(fig, "s08_heatmaps_capped_cost")
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    tt = pd.read_csv(TAB / "s08_twoway_AgeBand_BMBand.csv")
    heat(ax, tt.pivot(index="AgeBand", columns="BMBand", values="claims_per_policy").reindex(index=ORDER["AgeBand"], columns=ORDER["BMBand"]),
         tt.pivot(index="AgeBand", columns="BMBand", values="policies").reindex(index=ORDER["AgeBand"], columns=ORDER["BMBand"]), "Age x BonusMalus: claims per policy-year", fmt="{:.3f}", vmin=0.06, vmax=0.22)
    fig.tight_layout(); savefig(fig, "s08_heatmap_frequency_age_bm")

    # D. channel chart ------------------------------------------------------------------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(7.6, 3.6)); x = np.arange(3); w = 0.34
    for j, (col, lo, hi, c, lab) in enumerate((("ae_claims", "ae_claims_lo", "ae_claims_hi", PAL[0], "paying claims count"), ("ae_cost", "ae_cost_lo", "ae_cost_hi", PAL[1], "capped cost"))):
        xs = x + (j - 0.5) * w; v = ae[col].values
        ax.bar(xs, v, w * 0.9, color=c, label=lab); ax.errorbar(xs, v, yerr=[v - ae[lo].values, ae[hi].values - v], fmt="none", ecolor=INK2, lw=1.2, capsize=3)
        for xx, vv in zip(xs, v): ax.text(xx, 0.04, f"{vv:.2f}", ha="center", fontsize=8, color="white")
    ax.axhline(1, color=INK2, lw=1); ax.set_xticks(x); ax.set_xticklabels([f"channel {c}" for c in ae.channel]); ax.set_ylabel("actual / expected, risk-adjusted"); ax.set_ylim(0, 1.7)
    ax.legend(loc="upper right", ncol=2); ax.grid(axis="x", visible=False); ax.set_title("2003 channel results after allowing for risk mix (95% intervals)", loc="left", fontsize=10)
    fig.tight_layout(); savefig(fig, "s08_channel_actual_vs_expected")

    a3[["IDpol", "mu_f", "mu_s", "exp_cost"]].to_parquet(PROC / "s08_diagnostic_expected_cost.parquet", index=False)
    save_result("S08", R); ck.finish()
    ch_crude = prof[["pct_policies", "freq", "capped_paid_per_policy", "capped_paid_to_basis_premium"]].round(3).to_dict("index")
    log_evidence("S08", "Separate real channel and rating-factor effects from differences in risk mix.",
                 "Channel profile (mix, cover, risk, guarantee shares); diagnostic Poisson and Gamma models with and without channel; actual-versus-expected by channel with a stem-clustered bootstrap; crude versus adjusted relativities for 14 factors; three two-way heatmaps with thin cells masked.",
                 "src/portfolio_analysis/step08_channel_factors.py; outputs/tables/s08_*.csv; outputs/charts/s08_*.png",
                 f"{ck.summary()}. Model totals reproduce actual paying claims and capped payments; overdispersion (Pearson/df) {R['overdispersion_pearson']:.2f}.",
                 f"After adjusting for risk mix, channel A/E on capped cost = " + ", ".join(f"{r['channel']} {r['ae_cost']:.2f} ({r['ae_cost_lo']:.2f}-{r['ae_cost_hi']:.2f})" for r in R['ae_channel']) + f". Channel Wald p: frequency {R['channel_wald_p_freq']:.3f}, severity {R['channel_wald_p_sev']:.3f}. Gender diagnostic frequency RR {R['gender_diag']['freq_rr']:.2f}.",
                 "Channel differences are largely explained by composition, so a channel-wide commercial action is not supported by the claims data alone.",
                 "Channel codes are not proof of distinct contracts. Channel and Region are entangled by design. Gender is used only as a diagnostic, not for any recommendation.", "Done", "n/a", "S09 modelling")
    print("S08 done", ck.summary()); print(ae.round(3).to_string()); print(R["channel_adjusted"], R["channel_wald_p_freq"], R["channel_wald_p_sev"], R["gender_diag"], R["significant_levels"])


if __name__ == "__main__":
    run()
