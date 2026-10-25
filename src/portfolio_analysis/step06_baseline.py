"""STEP 6: baseline portfolio assessment (2003 validated cohort) and controlled 2004 review."""
import pandas as pd, numpy as np
from src.common import *
from src.analysis_utils import *

STEP = "S06"


def run():
    ck = Checks(STEP)
    R = {}
    a3 = pd.read_parquet(PROC / "analysis_2003.parquet")
    a4 = pd.read_parquet(PROC / "analysis_2004_matched.parquet")
    claims = pd.read_parquet(PROC / "claims.parquet")
    n, P, C, PD = len(a3), a3.PremTot.sum(), int(a3.Claims.sum()), a3.Paid.sum()

    # one-way composition and cost tables ------------------------------------------------------------------
    ow = pd.concat([oneway(a3, v) for v in FACTORS], ignore_index=True)
    ow.to_csv(TAB / "s06_oneway_2003.csv", index=False)
    for v in FACTORS:
        d = ow[ow.variable == v]
        ck.add(f"one-way {v}: policies, premium, claims and payments reconcile to cohort",
               d.policies.sum() == n and abs(d.premium.sum() - P) < 0.01 and d.claims.sum() == C and abs(d.paid.sum() - PD) < 0.5)

    # claims count distribution and premium distribution ---------------------------------------------------------
    cc = a3.Claims.clip(upper=3).astype(int).value_counts().sort_index()
    cdist = pd.DataFrame({"claims_in_year": ["0", "1", "2", "3+"], "policy_years": cc.values, "pct": (cc / n * 100).round(2).values})
    cdist.to_csv(TAB / "s06_claim_count_distribution.csv", index=False)
    q = a3.PremTot.quantile([.01, .05, .25, .5, .75, .95, .99]).round(1)
    q.to_csv(TAB / "s06_premium_quantiles.csv")
    R["pct_policy_years_with_claim"] = round(float((a3.Claims > 0).mean() * 100), 2)
    R["premium_quantiles"] = {str(k): float(v) for k, v in q.items()}
    ck.add("claim-count distribution sums to cohort", int(cdist.policy_years.sum()) == n)

    # payments by guarantee ------------------------------------------------------------------------------------------
    cl3 = claims[(claims.Year == 2003) & claims.IDpol.isin(a3.IDpol)]
    ck.add("2003 claim rows in cohort equal cohort claims", len(cl3) == C)
    bg = cl3.groupby("Guarantee").agg(claims=("Payment", "size"), paid=("Payment", "sum"), mean=("Payment", "mean"), median=("Payment", "median"))
    bg["pct_claims"] = bg.claims / bg.claims.sum() * 100; bg["pct_paid"] = bg.paid / bg.paid.sum() * 100
    bg = bg.sort_values("paid", ascending=False); bg.to_csv(TAB / "s06_by_guarantee_2003.csv")
    ck.add("guarantee table reconciles to cohort payments", abs(bg.paid.sum() - PD) < 0.5)
    R["tpl_pct_claims"] = float(bg.loc["TPL", "pct_claims"]); R["tpl_pct_paid"] = float(bg.loc["TPL", "pct_paid"])
    R["windscreen_pct_claims"] = float(bg.loc["Windscreen", "pct_claims"]); R["windscreen_pct_paid"] = float(bg.loc["Windscreen", "pct_paid"])

    # concentration ----------------------------------------------------------------------------------------------------
    pay = cl3.Payment.sort_values(ascending=False).values
    cum = np.cumsum(pay) / pay.sum()
    for pct in (1, 5, 10, 20):
        k = max(1, int(round(len(pay) * pct / 100))); R[f"top{pct}pct_claims_share_paid"] = round(float(cum[k - 1] * 100), 1)
    R["largest_claim_share_of_2003_paid"] = round(float(pay[0] / pay.sum() * 100), 1)
    R["paid_ex_largest_claim"] = float(pay.sum() - pay[0])
    # policy-level concentration: share of payments from the policy-years with a claim, and top policy-years
    pp = a3.Paid.sort_values(ascending=False).values
    R["top1pct_policyyears_share_paid"] = round(float(pp[: int(n * .01)].sum() / pp.sum() * 100), 1)

    # 2004 controlled review: same policies both years ------------------------------------------------------------------
    both = set(a3.IDpol) & set(a4.IDpol)
    x3 = a3[a3.IDpol.isin(both)].set_index("IDpol"); x4 = a4[a4.IDpol.isin(both)].set_index("IDpol").loc[x3.index]
    lfl = pd.DataFrame({
        "metric": ["policies", "premium per policy-year", "claims per policy-year", "paid per policy-year", "capped paid per policy-year", "avg paid per claim"],
        "2003": [len(x3), x3.PremTot.mean(), x3.Claims.mean(), x3.Paid.mean(), x3.Paid_capped.mean(), x3.Paid.sum() / x3.Claims.sum()],
        "2004": [len(x4), x4.PremTot.mean(), x4.Claims.mean(), x4.Paid.mean(), x4.Paid_capped.mean(), x4.Paid.sum() / x4.Claims.sum()]})
    lfl["change_pct"] = (lfl["2004"] / lfl["2003"] - 1) * 100
    lfl.to_csv(TAB / "s06_like_for_like_2003_2004.csv", index=False)
    R["lfl"] = {r.metric: dict(y2003=float(r._2), y2004=float(r._3), change_pct=float(r.change_pct)) for r in lfl.itertuples()}
    ck.add("like-for-like panel has identical policy sets", list(x3.index) == list(x4.index) and len(x3) == len(both))
    # 2004 matched composition vs 2003 composition (shares)
    comp = []
    for v in ["Channel", "Region", "AgeBand", "VehClassGrp", "Garage"]:
        s3 = a3[v].value_counts(normalize=True); s4 = a4[v].value_counts(normalize=True)
        for lv in s3.index: comp.append((v, lv, s3[lv] * 100, s4.get(lv, 0) * 100))
    pd.DataFrame(comp, columns=["variable", "level", "pct_2003", "pct_2004_matched"]).to_csv(TAB / "s06_mix_2003_vs_2004matched.csv", index=False)
    R["a4"] = dict(policies=int(len(a4)), premium=float(a4.PremTot.sum()), claims=int(a4.Claims.sum()), paid=float(a4.Paid.sum()),
                   freq=float(a4.Claims.mean()), paid_per_py=float(a4.Paid.mean()), avg_premium=float(a4.PremTot.mean()))
    ck.add("2004 matched cohort totals equal S04 partition", abs(a4.PremTot.sum() - 8721415.2) < 0.5 and int(a4.Claims.sum()) == 3398)

    # ---- charts ------------------------------------------------------------------------------------------------------------------
    plt = style()
    fig, ax = plt.subplots(figsize=(8.4, 3.8))
    d = bg.sort_values("pct_paid"); y = np.arange(len(d)); h = 0.36
    ax.barh(y + h / 2, d.pct_claims, h, color=PAL[0], label="% of claims")
    ax.barh(y - h / 2, d.pct_paid, h, color=PAL[1], label="% of payments")
    for yy, a_, b_ in zip(y, d.pct_claims, d.pct_paid):
        ax.text(a_ + 0.8, yy + h / 2, f"{a_:.0f}%", va="center", fontsize=8, color=INK2); ax.text(b_ + 0.8, yy - h / 2, f"{b_:.0f}%", va="center", fontsize=8, color=INK2)
    ax.set_yticks(y); ax.set_yticklabels(d.index); ax.set_xlim(0, 75); ax.legend(loc="lower right"); ax.grid(axis="y", visible=False)
    ax.set_title("2003: third-party liability is under half the claims but most of the money", loc="left", fontsize=10)
    fig.tight_layout(); savefig(fig, "s06_claims_vs_payments_by_guarantee")

    fig, ax = plt.subplots(figsize=(5.6, 4.4))
    xs = np.arange(1, len(pay) + 1) / len(pay) * 100
    ax.plot(np.r_[0, xs], np.r_[0, cum * 100], color=PAL[0], lw=2)
    ax.plot([0, 100], [0, 100], color=GRID, lw=1.2, ls="--")
    for pct in (1, 5, 10):
        ax.scatter([pct], [R[f"top{pct}pct_claims_share_paid"]], color=PAL[1], s=30, zorder=3)
        ax.annotate(f"largest {pct}% of claims:\n{R[f'top{pct}pct_claims_share_paid']:.0f}% of payments", (pct, R[f"top{pct}pct_claims_share_paid"]), xytext=(pct + 8, R[f"top{pct}pct_claims_share_paid"] - 12 - pct), fontsize=8, color=INK2)
    ax.set_xlabel("% of claims, largest first"); ax.set_ylabel("% of payments"); ax.set_xlim(0, 100); ax.set_ylim(0, 102)
    ax.set_title("2003 payment concentration", loc="left"); fig.tight_layout(); savefig(fig, "s06_concentration_curve")

    fig, ax = plt.subplots(figsize=(7.2, 3.4))
    ax.hist(a3.PremTot.clip(upper=1200), bins=60, color=PAL[0], edgecolor=SURF, lw=0.4)
    for k, v in q.items():
        if k in (.05, .5, .95):
            ax.axvline(v, color=PAL[1], lw=1.3); ax.text(v + 8, ax.get_ylim()[1] * (0.93 if k == .5 else 0.8), f"{int(k*100)}th: {v:,.0f}", fontsize=8, color=INK2)
    ax.set_xlabel("annual-basis premium per policy-year (capped at 1,200 for display)"); ax.set_ylabel("policy-years"); ax.grid(axis="x", visible=False)
    ax.set_title("2003 premium distribution", loc="left"); fig.tight_layout(); savefig(fig, "s06_premium_distribution")

    fig, ax = plt.subplots(figsize=(7.4, 3.4))
    cm = pd.crosstab(a3.Channel, a3.Region, normalize="index").reindex(columns=ORDER["Region"]) * 100
    left = np.zeros(len(cm))
    for i, c in enumerate(cm.columns):
        ax.barh(cm.index, cm[c], left=left, color=PAL[i], height=0.55, edgecolor=SURF, lw=1.5, label=c)
        for j, v in enumerate(cm[c]):
            if v > 6: ax.text(left[j] + v / 2, j, f"{v:.0f}%", ha="center", va="center", fontsize=8, color="white" if i in (0, 3) else INK)
        left += cm[c].values
    ax.set_xlim(0, 100); ax.set_xlabel("% of channel's policy-years"); ax.legend(ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.22)); ax.grid(visible=False)
    ax.set_title("2003 region mix by channel: B sits wholly in Headquarters", loc="left", fontsize=10); fig.tight_layout(); savefig(fig, "s06_channel_region_mix")

    fig, ax = plt.subplots(figsize=(6.8, 3.4))
    d = lfl[lfl.metric.isin(["premium per policy-year", "claims per policy-year", "paid per policy-year"])]
    idx = 100 + d.change_pct.values; ax.bar(range(3), idx, color=[PAL[0], PAL[1], PAL[2]], width=0.5)
    ax.axhline(100, color=INK2, lw=1); ax.set_ylim(80, 125)
    for i, v in enumerate(idx): ax.text(i, v + 0.8, f"{v:.1f}", ha="center", fontsize=9, color=INK)
    ax.set_xticks(range(3)); ax.set_xticklabels(["premium", "claims count", "payments"]); ax.set_ylabel("2004 index, same policies, 2003 = 100"); ax.grid(axis="x", visible=False)
    ax.set_title(f"Like-for-like, {len(both):,} policies present in both years", loc="left", fontsize=10); fig.tight_layout(); savefig(fig, "s06_like_for_like")

    save_result("S06", R)
    ck.finish()
    log_evidence("S06", "Describe the portfolio as it is, before asking whether it is mispriced.",
                 "One-way composition and cost tables for 14 factors; claim-count, premium and payment distributions; payments by guarantee; concentration; like-for-like 2003 to 2004 review of continuing policies.",
                 "src/portfolio_analysis/step06_baseline.py; outputs/tables/s06_*.csv; outputs/charts/s06_*.png",
                 f"{ck.summary()}. Every table and chart total reconciles to the validated 2003 cohort.",
                 f"{R['pct_policy_years_with_claim']}% of policy-years claim. TPL is {R['tpl_pct_claims']:.0f}% of claims and {R['tpl_pct_paid']:.0f}% of payments. Largest 1% of claims = {R['top1pct_claims_share_paid']}% of payments; one claim = {R['largest_claim_share_of_2003_paid']}% of 2003 payments. Same policies 2003 to 2004: claims per policy {R['lfl']['claims per policy-year']['change_pct']:+.1f}%, premium {R['lfl']['premium per policy-year']['change_pct']:+.1f}%.",
                 "Cost is concentrated in TPL and in a handful of large claims. High cost in a group is not yet evidence of underpricing.",
                 "Payments are paid-to-date. The 2004 like-for-like view covers surviving policies only and cannot show portfolio deterioration.", "Done", "n/a", "S07 claims diagnosis")
    print("S06 done", ck.summary()); print({k: v for k, v in R.items() if k.startswith(("top", "pct", "tpl", "largest"))}); print(lfl.round(3).to_string())


if __name__ == "__main__":
    run()
