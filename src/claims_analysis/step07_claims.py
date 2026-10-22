"""STEP 7: claims-cost diagnosis by guarantee, large-loss sensitivity, frequency versus severity, like-for-like change."""
import pandas as pd, numpy as np
from scipy import stats
from src.common import *
from src.analysis_utils import *

STEP = "S07"
CAP = CFG["modelling"]["large_loss_cap"]


def run():
    ck = Checks(STEP)
    R = {}
    rng = np.random.default_rng(SEED)
    a3 = pd.read_parquet(PROC / "analysis_2003.parquet"); a4 = pd.read_parquet(PROC / "analysis_2004_matched.parquet")
    claims = pd.read_parquet(PROC / "claims.parquet")
    cl3 = claims[(claims.Year == 2003) & claims.IDpol.isin(a3.IDpol)]
    allc = claims

    # 1. guarantee profile ---------------------------------------------------------------------------------------------------
    def prof(c, label):
        g = c.groupby("Guarantee").Payment
        t = pd.DataFrame({"claims": g.size(), "paid": g.sum(), "mean": g.mean(), "median": g.median(), "p75": g.quantile(.75), "p90": g.quantile(.9),
                          "p95": g.quantile(.95), "p99": g.quantile(.99), "max": g.max(), "zero_pay": g.apply(lambda x: (x == 0).sum())})
        t["pct_claims"] = t.claims / t.claims.sum() * 100; t["pct_paid"] = t.paid / t.paid.sum() * 100
        t["severity_index"] = t.pct_paid / t.pct_claims
        t["set"] = label
        return t.sort_values("paid", ascending=False)
    p3, pa = prof(cl3, "2003 validated cohort"), prof(allc, "all claims 2003-2004")
    pd.concat([p3, pa]).to_csv(TAB / "s07_guarantee_profile.csv")
    ck.add("guarantee profile (cohort) reconciles to cohort paid", abs(p3.paid.sum() - a3.Paid.sum()) < 0.5)
    ck.add("guarantee profile (all) reconciles to source payments", abs(pa.paid.sum() - allc.Payment.sum()) < 0.5 and pa.claims.sum() == 9246)
    R["tpl_median"] = float(p3.loc["TPL", "median"]); R["tpl_p99"] = float(p3.loc["TPL", "p99"]); R["tpl_mean"] = float(p3.loc["TPL", "mean"])
    R["windscreen_mean"] = float(p3.loc["Windscreen", "mean"])
    R["tpl_severity_index"] = float(p3.loc["TPL", "severity_index"]); R["windscreen_severity_index"] = float(p3.loc["Windscreen", "severity_index"])

    # 2. large-loss sensitivity -----------------------------------------------------------------------------------------------
    pay = cl3.Payment.sort_values(ascending=False).values; N = len(pay)
    ll = []
    for pct in (1, 5):
        k = int(round(N * pct / 100)); ll.append((f"top {pct}% of claims removed", k, pay[k:].sum() / a3.Paid.sum() * 100 - 100, pay[:k].sum() / pay.sum() * 100))
    ll.append(("largest single claim removed", 1, pay[1:].sum() / a3.Paid.sum() * 100 - 100, pay[0] / pay.sum() * 100))
    pd.DataFrame(ll, columns=["scenario", "claims_removed", "change_in_total_paid_pct", "share_of_paid_removed_pct"]).to_csv(TAB / "s07_large_loss_removal.csv", index=False)
    R["remove_top1pct_paid_change"] = float(ll[0][2]); R["remove_top5pct_paid_change"] = float(ll[1][2]); R["remove_largest_paid_change"] = float(ll[2][2])
    caps = []
    for c in CFG["modelling"]["cap_sensitivities"]:
        for scope, d in (("cohort 2003", cl3), ("all claims", allc)):
            exc = (d.Payment - d.Payment.clip(upper=c)); caps.append((c, scope, int((d.Payment > c).sum()), exc.sum(), exc.sum() / d.Payment.sum() * 100,
                                                                     exc.sum() / d.Payment.clip(upper=c).sum() * 100, int(((d.Payment > c) & (d.Guarantee != "TPL")).sum())))
    capdf = pd.DataFrame(caps, columns=["cap", "scope", "claims_above_cap", "excess_paid", "excess_pct_of_paid", "excess_load_on_capped_pct", "non_tpl_claims_above_cap"])
    capdf.to_csv(TAB / "s07_cap_sensitivity.csv", index=False)
    base = capdf[(capdf.cap == CAP) & (capdf.scope == "all claims")].iloc[0]
    R["cap"] = CAP; R["claims_above_cap_all"] = int(base.claims_above_cap); R["excess_pct_of_paid_all"] = float(base.excess_pct_of_paid)
    R["excess_load_on_capped_pct_all"] = float(base.excess_load_on_capped_pct); R["non_tpl_above_cap"] = int(base.non_tpl_claims_above_cap)
    ck.add(f"only TPL claims exceed the {CAP:,} cap (load applies to TPL only)", base.non_tpl_claims_above_cap == 0, f"{base.non_tpl_claims_above_cap} non-TPL claims above cap")

    # 3. frequency versus severity decomposition across levels -----------------------------------------------------------------
    rows = []
    for v in FACTORS:
        d = oneway(a3, v); d = d[(d.policies >= 300) & (d.claims > 0)].copy()
        w = d.policies / d.policies.sum()
        lf, ls = np.log(d.freq), np.log(d.paid_capped / d.claims); lp = lf + ls
        wm = lambda x: (w * x).sum()
        cov = lambda x, y: (w * (x - wm(x)) * (y - wm(y))).sum()
        vp = cov(lp, lp)
        rows.append((v, len(d), vp, cov(lf, lf) / vp * 100, cov(ls, ls) / vp * 100, 2 * cov(lf, ls) / vp * 100))
    dec = pd.DataFrame(rows, columns=["variable", "levels", "var_log_capped_cost_per_policy", "pct_from_frequency", "pct_from_severity", "pct_from_covariance"])
    dec.to_csv(TAB / "s07_freq_vs_sev_decomposition.csv", index=False)
    sp = []
    for v in FACTORS:
        d = oneway(a3, v); d = d[(d.policies >= 300) & (d.claims >= 30)]
        if len(d) < 2: continue
        f_, s_ = d.freq, d.paid_capped / d.claims
        sp.append((v, len(d), f_.max() / f_.min(), s_.max() / s_.min(), (d.paid_capped / d.policies).max() / (d.paid_capped / d.policies).min()))
    spd = pd.DataFrame(sp, columns=["variable", "levels_used", "frequency_max_over_min", "capped_severity_max_over_min", "capped_cost_per_policy_max_over_min"])
    spd["driver"] = np.where(np.log(spd.frequency_max_over_min) > np.log(spd.capped_severity_max_over_min), "frequency", "severity")
    spd.to_csv(TAB / "s07_freq_vs_sev_spread.csv", index=False)
    R["factors_freq_dominant"] = int((spd.driver == "frequency").sum()); R["factors_tested_spread"] = int(len(spd))
    R["decomp_median_pct_freq"] = float(dec.pct_from_frequency.median()); R["decomp_median_pct_sev"] = float(dec.pct_from_severity.median())
    ck.add("decomposition shares add to 100", bool(np.allclose(dec[["pct_from_frequency", "pct_from_severity", "pct_from_covariance"]].sum(axis=1), 100)))

    # 4. do payment distributions differ by risk group? ---------------------------------------------------------------------------
    m = cl3[cl3.Payment > 0].merge(a3[["IDpol"] + FACTORS], on="IDpol")
    kw = []
    for scope, d in (("all guarantees", m), ("TPL", m[m.Guarantee == "TPL"]), ("Windscreen", m[m.Guarantee == "Windscreen"])):
        for v in FACTORS:
            grp = [x.Payment.values for _, x in d.groupby(v) if len(x) >= 20]
            if len(grp) < 2: continue
            H, pv = stats.kruskal(*grp); n_ = sum(len(x) for x in grp); k_ = len(grp)
            kw.append((scope, v, n_, k_, H, pv, max(0.0, (H - k_ + 1) / (n_ - k_))))
    kwdf = pd.DataFrame(kw, columns=["scope", "variable", "claims", "levels", "H", "p_value", "epsilon_squared"])
    kwdf.to_csv(TAB / "s07_payment_distribution_tests.csv", index=False)
    top = kwdf[kwdf.scope == "TPL"].sort_values("epsilon_squared", ascending=False).head(3)
    R["tpl_payment_differences_top"] = top[["variable", "epsilon_squared", "p_value"]].round(4).to_dict("records")
    R["max_epsilon_sq_all"] = float(kwdf[kwdf.scope == "all guarantees"].epsilon_squared.max())

    # 5. is the TPL / large-claim concentration structural across groups? -----------------------------------------------------------
    tp = []
    for v in ["AgeBand", "BMBand", "VehClassGrp", "Region", "Channel", "Garage"]:
        d = cl3.merge(a3[["IDpol", v]], on="IDpol").groupby([v, "Guarantee"]).Payment.sum().unstack(fill_value=0)
        sh = d.TPL / d.sum(axis=1) * 100
        for lv, val in sh.items(): tp.append((v, lv, val, int(d.loc[lv].sum())))
    tpdf = pd.DataFrame(tp, columns=["variable", "level", "tpl_pct_of_paid", "paid"]); tpdf.to_csv(TAB / "s07_tpl_share_of_paid_by_group.csv", index=False)
    R["tpl_share_min"] = float(tpdf.tpl_pct_of_paid.min()); R["tpl_share_max"] = float(tpdf.tpl_pct_of_paid.max())

    # 6. like-for-like 2003 -> 2004 by guarantee with a cluster bootstrap by stem -------------------------------------------------------------
    both = sorted(set(a3.IDpol) & set(a4.IDpol))
    x3 = a3.set_index("IDpol").loc[both]; x4 = a4.set_index("IDpol").loc[both]
    stems = x3.stem.values
    cols = ["n"] + [f"c03_{g}" for g in G] + [f"c04_{g}" for g in G] + [f"p03_{g}" for g in G] + [f"p04_{g}" for g in G]
    M = pd.DataFrame({"n": 1.0}, index=x3.index)
    for g in G:
        M[f"c03_{g}"] = x3[g].values; M[f"c04_{g}"] = x4[g].values; M[f"p03_{g}"] = x3[f"PaidCap_{g}"].values; M[f"p04_{g}"] = x4[f"PaidCap_{g}"].values
    M["stem"] = stems; S = M.groupby("stem").sum(); S_arr = S.values; ns = len(S)
    idx = {c: i for i, c in enumerate(S.columns)}
    B = 2000; draws = rng.multinomial(ns, np.ones(ns) / ns, size=B).astype(float)
    tot = draws @ S_arr
    def ratio(num, den): return num / den - 1
    np.seterr(divide='ignore', invalid='ignore')
    out = []
    groups = {g: ([f"c03_{g}"], [f"c04_{g}"], [f"p03_{g}"], [f"p04_{g}"]) for g in G}
    groups["All guarantees"] = ([f"c03_{g}" for g in G], [f"c04_{g}" for g in G], [f"p03_{g}" for g in G], [f"p04_{g}" for g in G])
    for name, (c3, c4, p3_, p4_) in groups.items():
        col = lambda cs, T: sum(T[..., idx[c]] for c in cs)
        pt = {k: col(v, S_arr.sum(axis=0)[None, :])[0] for k, v in dict(c3=c3, c4=c4, p3=p3_, p4=p4_).items()}
        bt = {k: col(v, tot) for k, v in dict(c3=c3, c4=c4, p3=p3_, p4=p4_).items()}
        for metric, f_ in (("claims count", lambda t: t["c4"] / t["c3"] - 1), ("capped payments", lambda t: t["p4"] / t["p3"] - 1),
                           ("capped payment per claim", lambda t: (t["p4"] / t["c4"]) / (t["p3"] / t["c3"]) - 1)):
            est = f_(pt); bs = f_(bt)
            out.append((name, metric, est * 100, np.nanpercentile(bs, 2.5) * 100, np.nanpercentile(bs, 97.5) * 100, int(pt["c3"]), int(pt["c4"])))
    lfl = pd.DataFrame(out, columns=["guarantee", "metric", "change_pct", "ci95_low", "ci95_high", "claims_2003", "claims_2004"])
    lfl.to_csv(TAB / "s07_like_for_like_by_guarantee.csv", index=False)
    allr = lfl[lfl.guarantee == "All guarantees"].set_index("metric")
    R["lfl_capped_pay_change"] = float(allr.loc["capped payments", "change_pct"]); R["lfl_capped_pay_ci"] = [float(allr.loc["capped payments", "ci95_low"]), float(allr.loc["capped payments", "ci95_high"])]
    R["lfl_claims_change"] = float(allr.loc["claims count", "change_pct"]); R["lfl_claims_ci"] = [float(allr.loc["claims count", "ci95_low"]), float(allr.loc["claims count", "ci95_high"])]
    R["lfl_capped_sev_change"] = float(allr.loc["capped payment per claim", "change_pct"]); R["lfl_capped_sev_ci"] = [float(allr.loc["capped payment per claim", "ci95_low"]), float(allr.loc["capped payment per claim", "ci95_high"])]
    drv = lfl[(lfl.metric == "capped payments") & (lfl.guarantee != "All guarantees")].sort_values("change_pct", ascending=False)
    R["lfl_by_guarantee_capped"] = drv[["guarantee", "change_pct", "ci95_low", "ci95_high"]].round(1).to_dict("records")
    # sanity: point estimate vs direct calc
    direct = (x4.Paid_capped.sum() / x3.Paid_capped.sum() - 1) * 100
    ck.add("like-for-like capped payment change matches direct calculation", abs(direct - R["lfl_capped_pay_change"]) < 1e-6, f"{direct:.3f}")

    # 7. hypotheses and investigations ---------------------------------------------------------------------------------------------------------
    hyp = pd.DataFrame([
        ("H1", "Third-party liability large losses drive the claims cost", f"TPL is {R['tpl_pct_claims'] if 'tpl_pct_claims' in R else p3.loc['TPL','pct_claims']:.0f}% of claims and {p3.loc['TPL','pct_paid']:.0f}% of 2003 payments; top 1% of claims carry {pay[:int(round(N*.01))].sum()/pay.sum()*100:.0f}% of payments; largest claim is {pay[0]/pay.sum()*100:.1f}%.",
         "High that cost is concentrated here; Low on why", "Claim cause, injury vs material split, litigation flag, reserves, reinsurance recoveries", "Claims"),
        ("H2", "Windscreen is a high-frequency, low-cost line with possible repair-versus-replace and supplier leakage", f"Windscreen is {p3.loc['Windscreen','pct_claims']:.0f}% of claims but {p3.loc['Windscreen','pct_paid']:.0f}% of payments; mean {p3.loc['Windscreen','mean']:,.0f}.",
         "Medium", "Repair/replace flag, supplier, glass type, excess applied", "Claims"),
        ("H3", "Capped payments per policy rose between 2003 and 2004", f"Same policies: capped payments {R['lfl_capped_pay_change']:+.1f}% (95% CI {R['lfl_capped_pay_ci'][0]:+.1f} to {R['lfl_capped_pay_ci'][1]:+.1f}), claims count {R['lfl_claims_change']:+.1f}%. Rise sits in Damage, Theft, Fire and Other; TPL and Windscreen are flat.",
         "Low to Medium: surviving policies only, 2004 payment maturity unknown, own-damage records inconsistent with cover in 2004", "Payment dates, valuation date, claim open/closed status, claims inflation indices", "Reserving"),
        ("H4", "Zero-payment claims reflect closed-without-payment or still-open claims", f"{R_zero if (R_zero:=int((cl3.Payment==0).sum())) else 0} of {len(cl3)} 2003 claims ({(cl3.Payment==0).mean()*100:.1f}%) have zero payment.", "Low", "Claim status and reserve at extraction", "Claims"),
        ("H5", "Fraud, litigation cost, claims-handling inefficiency or supplier prices cause part of the cost", "Not testable. The data has no cause, handler, supplier, litigation or fraud field.", "Cannot be assessed", "Claim file attributes, SIU referrals, supplier invoices, handling times", "Claims"),
        ("H7", "2004 own-damage claim records are less consistent with the cover held than 2003 records", "Claims on a guarantee with zero mapped premium: about 1% of own-damage claims in 2003, about 10% in 2004 (S03). Fire claims for the same policies went from 9 to 72.", "Medium that the 2004 data differ; cause unknown", "Policy cover history, claim coding rules and any 2004 change, data extraction notes", "BI/Data"),
        ("H6", "Cost differences between risk groups are real and not just mix", "Tested with models in S09 and risk-adjusted channel view in S08.", "Pending S09", "None", "Pricing"),
    ], columns=["id", "hypothesis", "evidence_in_data", "confidence", "additional_data_required", "owner"])
    hyp.to_csv(TAB / "s07_hypotheses_and_investigations.csv", index=False)

    # charts ---------------------------------------------------------------------------------------------------------------------------------------
    plt = style()
    fig, ax = plt.subplots(figsize=(8.2, 3.6))
    d = pa.sort_values("median"); y = np.arange(len(d))
    for col, c, lab in (("median", PAL[0], "median"), ("p90", PAL[1], "90th percentile"), ("p99", PAL[2], "99th percentile")):
        ax.scatter(d[col].clip(lower=1), y, color=c, s=46, label=lab, zorder=3)
    for yy, (_, r) in zip(y, d.iterrows()): ax.plot([max(r["median"], 1), r["p99"]], [yy, yy], color=GRID, lw=2, zorder=1)
    ax.set_xscale("log"); ax.set_yticks(y); ax.set_yticklabels(d.index); ax.set_xlabel("payment per claim (log scale)"); ax.legend(loc="lower right"); ax.grid(axis="y", visible=False)
    ax.set_title("Payment per claim by guarantee, all 9,246 claims", loc="left"); fig.tight_layout(); savefig(fig, "s07_payment_percentiles_by_guarantee")

    fig, ax = plt.subplots(figsize=(6.4, 3.2))
    d = capdf[capdf.scope == "all claims"]
    ax.bar([f"{int(c/1000)}k" for c in d.cap], d.excess_pct_of_paid, color=PAL[0], width=0.5)
    for i, v in enumerate(d.excess_pct_of_paid): ax.text(i, v + 0.3, f"{v:.1f}%", ha="center", fontsize=8.5, color=INK2)
    ax.set_xlabel("per-claim cap"); ax.set_ylabel("% of all payments above cap"); ax.grid(axis="x", visible=False)
    ax.set_title("Share of payments sitting above the cap", loc="left"); fig.tight_layout(); savefig(fig, "s07_cap_sensitivity")

    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    d = lfl[(lfl.metric == "capped payments")].sort_values("change_pct"); y = np.arange(len(d))
    ax.hlines(y, d.ci95_low, d.ci95_high, color=PAL[0], lw=2); ax.scatter(d.change_pct, y, color=PAL[0], s=40, zorder=3)
    ax.axvline(0, color=INK2, lw=1); ax.set_yticks(y); ax.set_yticklabels(d.guarantee); ax.set_xlabel("2004 vs 2003 change in capped payments, same policies, % (bootstrap 95% interval)"); ax.grid(axis="y", visible=False)
    ax.set_title("Like-for-like change in capped payments by guarantee", loc="left"); fig.tight_layout(); savefig(fig, "s07_like_for_like_by_guarantee")

    save_result("S07", R); ck.finish()
    log_evidence("S07", "Locate where claims cost sits and what drives it, without asserting causes the data cannot show.",
                 "Guarantee profiles; large-loss removal and cap sensitivity; frequency-versus-severity variance split; payment-distribution tests by risk group; like-for-like 2003 to 2004 change by guarantee with a stem-clustered bootstrap; hypotheses register.",
                 "src/claims_analysis/step07_claims.py; outputs/tables/s07_*.csv",
                 f"{ck.summary()}. Only TPL exceeds the {CAP:,} cap; bootstrap point estimate equals the direct calculation.",
                 f"TPL median {R['tpl_median']:,.0f}, 99th percentile {R['tpl_p99']:,.0f}, severity index {R['tpl_severity_index']:.2f}. Above the {CAP:,} cap sits {R['excess_pct_of_paid_all']:.1f}% of all payments ({R['claims_above_cap_all']} claims, all TPL). Same policies: capped payments {R['lfl_capped_pay_change']:+.1f}% (CI {R['lfl_capped_pay_ci'][0]:+.1f} to {R['lfl_capped_pay_ci'][1]:+.1f}), claims count {R['lfl_claims_change']:+.1f}%.",
                 "A cost concentration in TPL and a few large claims is structural to the product, so segment pricing must use a capped severity and a portfolio-level large-loss load. A possible 2004 severity rise is a monitoring flag for Reserving, not a measured trend.",
                 "No cause, handler, supplier, litigation, status or valuation fields. Fraud and claims-handling inefficiency cannot be tested.", "Done", "n/a", "S08 channel and rating factors")
    print("S07 done", ck.summary()); print(p3[["claims", "paid", "mean", "median", "p99", "pct_claims", "pct_paid"]].round(1).to_string()); print(capdf.round(2).to_string()); print(lfl.round(1).to_string()); print(dec.round(1).to_string()); print({k: R[k] for k in R if "decomp" in k or "tpl_share" in k or 'epsilon' in k})


if __name__ == "__main__":
    run()
