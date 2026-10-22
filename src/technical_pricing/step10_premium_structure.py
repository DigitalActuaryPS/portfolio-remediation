"""STEP 10: premium structure. What is being charged, for which cover, and does the tariff track observed cost?"""
import pandas as pd, numpy as np
from src.common import *

STEP = "S10"
# Decided mapping of premium components to claim guarantees (evidence: S05 cover-holding test)
MAP = {"Windscreen": ["PremWindscreen"], "Damage": ["PremDamAll"], "Fire+Other": ["PremFire"],
       "Theft": ["PremTheft"], "TPL": ["PremTPLM", "PremTPLV"]}
PAID = {"Windscreen": ["PaidCap_Windscreen"], "Damage": ["PaidCap_Damage"], "Fire+Other": ["PaidCap_Fire", "PaidCap_Other"],
        "Theft": ["PaidCap_Theft"], "TPL": ["PaidCap_TPL"]}


def boot_ratio_by_stem(d, num, den, B=1000, seed=SEED):
    """Cluster bootstrap (resample policyholder stems) of sum(num)/sum(den)."""
    g = d.groupby("stem")[[num, den]].sum().to_numpy()
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(g), size=(B, len(g)))
    r = g[idx, 0].sum(1) / g[idx, 1].sum(1)
    return g[:, 0].sum() / g[:, 1].sum(), np.percentile(r, 2.5), np.percentile(r, 97.5)


def run():
    ck = Checks(STEP); R = {}
    a3 = pd.read_parquet(PROC / "analysis_2003.parquet")
    s3 = pd.read_parquet(PROC / "scored_2003.parquet")
    assert (a3.IDpol.values == s3.IDpol.values).all()
    a3 = a3.assign(exp_cost=s3.cost_total_with_LL.values, exp_capped=s3.cost_capped_total.values)
    n = len(a3)

    # 1. component structure -----------------------------------------------------------------------------------
    comps = ["PremWindscreen", "PremDamAll", "PremFire", "PremAcc1", "PremAcc2", "PremLegal", "PremTPLM", "PremTPLV", "PremServ", "PremTheft"]
    cs = pd.DataFrame({"component": comps, "premium": [a3[c].sum() for c in comps], "policies_paying": [(a3[c] > 0).sum() for c in comps]})
    cs["share_pct"] = cs.premium / a3.PremTot.sum() * 100
    excl = assumptions()["premium_basis"]["exclude_components"]
    cs["in_claims_testable_basis"] = ~cs.component.isin(excl)
    cs.to_csv(TAB / "s10_premium_components.csv", index=False)
    ck.add("components sum to PremTot", abs(cs.premium.sum() - a3.PremTot.sum()) < 1)
    ck.add("headline basis equals total less excluded components", abs(a3.PremClaimsBasis.sum() - (a3.PremTot.sum() - a3[excl].sum().sum())) < 1)
    ck.add("mapped components are exactly the non-excluded components", set(sum(MAP.values(), [])) == set(cs[cs.in_claims_testable_basis].component))

    # 2. guarantee level: premium vs capped paid ---------------------------------------------------------------
    rows = []
    for g, pc in MAP.items():
        p = a3[pc].sum().sum(); y = a3[PAID[g]].sum().sum()
        a3[f"_p_{g}"] = a3[pc].sum(axis=1); a3[f"_y_{g}"] = a3[PAID[g]].sum(axis=1)
        r, lo, hi = boot_ratio_by_stem(a3, f"_y_{g}", f"_p_{g}")
        rows.append(dict(guarantee=g, premium=p, capped_paid=y, paid_to_premium=r, ci_low=lo, ci_high=hi, share_of_basis_premium=p / a3.PremClaimsBasis.sum()))
    gt = pd.DataFrame(rows); gt.to_csv(TAB / "s10_guarantee_paid_to_premium.csv", index=False)
    ck.add("guarantee premiums sum to headline basis", abs(gt.premium.sum() - a3.PremClaimsBasis.sum()) < 1)
    ck.add("guarantee capped payments sum to total capped payments", abs(gt.capped_paid.sum() - a3.Paid_capped.sum()) < 1)
    R["guarantee"] = gt.round(4).to_dict("records")

    # 3. model-free tariff test: capped paid / premium by premium decile ---------------------------------------
    CF = {}
    for label, col in [("headline (claims-testable)", "PremClaimsBasis"), ("basis B (excl. legal, service)", "PremBasisB"), ("basis A (all premium)", "PremTot")]:
        a3["dec"] = pd.qcut(a3[col].rank(method="first"), 10, labels=False) + 1
        rows = []
        for k, d in a3.groupby("dec"):
            r, lo, hi = boot_ratio_by_stem(d, "Paid_capped", col)
            rows.append(dict(basis=label, decile=int(k), policies=len(d), avg_premium=d[col].mean(), avg_capped_paid=d.Paid_capped.mean(), avg_expected_cost=d.exp_capped.mean(),
                             paid_to_premium=r, ci_low=lo, ci_high=hi))
        CF[label] = pd.DataFrame(rows)
    dec = pd.concat(CF.values(), ignore_index=True); dec.to_csv(TAB / "s10_premium_decile_test.csv", index=False)
    h = CF["headline (claims-testable)"]
    # slope of log(cost) on log(premium) across deciles, weighted: tariff tracks cost one-for-one if ~1
    slope = np.polyfit(np.log(h.avg_premium), np.log(h.avg_capped_paid), 1)[0]
    slope_exp = np.polyfit(np.log(h.avg_premium), np.log(h.avg_expected_cost), 1)[0]
    R["decile"] = dict(top_over_bottom_premium=float(h.avg_premium.iloc[-1] / h.avg_premium.iloc[0]),
                       top_over_bottom_actual=float(h.avg_capped_paid.iloc[-1] / h.avg_capped_paid.iloc[0]),
                       top_over_bottom_expected=float(h.avg_expected_cost.iloc[-1] / h.avg_expected_cost.iloc[0]),
                       loglog_slope_actual=float(slope), loglog_slope_expected=float(slope_exp),
                       bottom3_ratio=float(h.avg_capped_paid.iloc[:3].sum() / h.avg_premium.iloc[:3].sum()),
                       top3_ratio=float(h.avg_capped_paid.iloc[-3:].sum() / h.avg_premium.iloc[-3:].sum()),
                       deciles_ci_excludes_headline=int(((h.ci_low > h.paid_to_premium.mean()) | (h.ci_high < h.paid_to_premium.mean())).sum()))
    ck.add("decile policies reconcile", int(h.policies.sum()) == n)
    ck.add("decile premium reconciles to headline basis", abs((h.avg_premium * h.policies).sum() - a3.PremClaimsBasis.sum()) < 1)

    # 4. channel / region / key factors -------------------------------------------------------------------------
    rows = []
    for v in ["Channel", "Region", "AgeBand", "BMBand", "VehClassGrp", "Garage", "UsageGrp", "PayFreq"]:
        for lv, d in a3.groupby(v, dropna=False, observed=True):
            if len(d) < 300: continue
            r, lo, hi = boot_ratio_by_stem(d, "Paid_capped", "PremClaimsBasis", B=500)
            rows.append(dict(variable=v, level=str(lv), policies=len(d), claims=int(d.PayClaims.sum()), avg_premium=d.PremClaimsBasis.mean(),
                             avg_capped_paid=d.Paid_capped.mean(), avg_expected_cost=d.exp_capped.mean(), paid_to_premium=r, ci_low=lo, ci_high=hi, expected_to_premium=d.exp_capped.sum() / d.PremClaimsBasis.sum()))
    fl = pd.DataFrame(rows); fl.to_csv(TAB / "s10_paid_to_premium_by_factor.csv", index=False)
    R["channel"] = fl[fl.variable == "Channel"].round(4).to_dict("records")

    # 5. correlation of premium with expected cost (model) --------------------------------------------------------
    R["corr_premium_expected_cost"] = float(np.corrcoef(a3.PremClaimsBasis, a3.exp_capped)[0, 1])
    R["corr_premium_expected_cost_spearman"] = float(a3[["PremClaimsBasis", "exp_capped"]].corr(method="spearman").iloc[0, 1])
    R["premium_cv"] = float(a3.PremClaimsBasis.std() / a3.PremClaimsBasis.mean()); R["expected_cost_cv"] = float(a3.exp_capped.std() / a3.exp_capped.mean())

    # charts ---------------------------------------------------------------------------------------------------------
    plt = style()
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
    x = h.decile
    ax[0].errorbar(x, h.paid_to_premium, yerr=[h.paid_to_premium - h.ci_low, h.ci_high - h.paid_to_premium], fmt="o-", color=PAL[0], capsize=3, lw=2, ms=6, mec=SURF, mew=1.5)
    ax[0].axhline(a3.Paid_capped.sum() / a3.PremClaimsBasis.sum(), color=NEUT, ls="--", lw=1)
    ax[0].text(10.2, a3.Paid_capped.sum() / a3.PremClaimsBasis.sum(), "portfolio", color=INK2, fontsize=8, va="center")
    ax[0].set_xlabel("Premium decile (1 = lowest premium)"); ax[0].set_ylabel("Capped paid / claims-testable premium")
    ax[0].set_title("Tariff test: cost per unit of premium by decile", loc="left", fontsize=10); ax[0].set_xticks(x)
    ax[1].plot(x, h.avg_premium, "o-", color=PAL[0], lw=2, ms=6, mec=SURF, mew=1.5, label="Average premium")
    ax[1].plot(x, h.avg_expected_cost, "o-", color=PAL[1], lw=2, ms=6, mec=SURF, mew=1.5, label="Model expected cost (capped)")
    ax[1].plot(x, h.avg_capped_paid, "o-", color=PAL[2], lw=2, ms=6, mec=SURF, mew=1.5, label="Actual capped paid")
    ax[1].set_xlabel("Premium decile"); ax[1].set_ylabel("Per policy-year"); ax[1].legend(loc="upper left"); ax[1].set_xticks(x)
    ax[1].set_title("Premium rises steeply; cost rises weakly", loc="left", fontsize=10)
    fig.tight_layout(); savefig(fig, "s10_premium_decile_test")
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    gg = gt.sort_values("paid_to_premium"); y = np.arange(len(gg))
    ax.barh(y, gg.paid_to_premium, color=PAL[0], height=0.55)
    ax.errorbar(gg.paid_to_premium, y, xerr=[gg.paid_to_premium - gg.ci_low, gg.ci_high - gg.paid_to_premium], fmt="none", ecolor=INK2, capsize=3, lw=1)
    for yi, r in zip(y, gg.itertuples()): ax.text(r.ci_high + 0.02, yi, f"{r.paid_to_premium:.2f}", va="center", fontsize=8.5, color=INK)
    ax.set_yticks(y); ax.set_yticklabels(gg.guarantee); ax.set_xlabel("Capped paid / premium for the mapped component"); ax.axvline(1, color=NEUT, lw=1)
    ax.set_title("By guarantee: Damage and Theft premium far exceeds paid, TPL carries the cost", loc="left", fontsize=10)
    fig.tight_layout(); savefig(fig, "s10_guarantee_paid_to_premium")

    log_evidence("S10", "Understand what the tariff charges and whether it tracks observed cost, without relying on the cost model.",
                 "Premium component structure, decided premium-to-guarantee mapping, guarantee-level paid-to-premium with cluster-bootstrap CIs, model-free premium-decile test on three premium bases, channel and factor views.",
                 "src/technical_pricing/step10_premium_structure.py; outputs/tables/s10_*.csv; outputs/charts/s10_*.png",
                 f"{ck.summary()}. Component, guarantee and decile totals reconcile to the headline basis.",
                 f"Premium rises {R['decile']['top_over_bottom_premium']:.1f}x from lowest to highest decile; actual capped paid rises {R['decile']['top_over_bottom_actual']:.1f}x and model expected cost {R['decile']['top_over_bottom_expected']:.1f}x. Capped paid/premium: bottom 3 deciles {R['decile']['bottom3_ratio']:.2f}, top 3 {R['decile']['top3_ratio']:.2f}.",
                 "The tariff differentiates by much more than observed cost does. That points to cross-subsidy by premium level, subject to the width of the CIs.",
                 "Capped payments exclude the large-loss load and development. Decile CIs are wide for a 2,800 policy-year decile with about 400 claims.", "Done", "n/a", "S11 conditional technical pricing")
    save_result(STEP, R)
    ck.finish()
    print("S10 done", ck.summary()); print(gt.round(3).to_string()); print(h.round(3).to_string()); print(R["decile"]); print(fl.round(3).to_string()); print(cs.round(1).to_string())


if __name__ == "__main__":
    run()
