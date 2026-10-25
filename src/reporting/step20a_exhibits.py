"""Actuarial exhibits for the seven-slide main deck. Every plotted value is read from project outputs; nothing is typed."""
import json
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, matplotlib.ticker, matplotlib.patches
from matplotlib import rcParams
from src.common import ROOT, TAB, CHT, SEG05_LABEL

PANEL = "#EEF0F3"  # grey chart panel, as in the reference pages
NAVY, BLUE, SKY, GREY, LGREY, AMB, RED, INK = "#003781", "#0066CC", "#00A3E0", "#5B6B82", "#E9EDF2", "#E8A100", "#C0392B", "#14233B"
rcParams.update({"font.family": ["Liberation Sans", "DejaVu Sans"], "font.size": 10, "axes.edgecolor": "#9AA7B8", "axes.linewidth": 0.8, "axes.spines.top": False, "axes.spines.right": False,
                 "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlecolor": INK, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK, "figure.facecolor": PANEL, "axes.facecolor": PANEL, "axes.grid": True, "grid.color": "white", "grid.linewidth": 1.1, "axes.axisbelow": True, "axes.spines.left": False, "axes.spines.bottom": False, "legend.facecolor": PANEL})
OUT = CHT


def save(fig, name):
    fig.savefig(OUT / f"{name}.png", dpi=220, bbox_inches="tight", pad_inches=0.18, facecolor=PANEL); plt.close(fig)
    from PIL import Image
    im = Image.open(OUT / f"{name}.png"); return dict(w=im.size[0], h=im.size[1])


def run():
    R = json.load(open(ROOT / "outputs/reports/key_results.json")); S = {}
    # ---- Exhibit 1: claims by coverage (share of claims vs share of paid) + concentration curve -------------------------------
    g = pd.read_csv(TAB / "s06_by_guarantee_2003.csv"); c = pd.read_parquet(ROOT / "data/processed/claims.parquet"); c = c[c.Year == 2003].copy()
    pay = np.sort(c.Payment.values.astype(float))[::-1]; cum = np.cumsum(pay) / pay.sum(); n = len(pay)
    fig, ax = plt.subplots(1, 2, figsize=(9.6, 2.7), gridspec_kw=dict(width_ratios=[1.5, 1], wspace=0.22))
    a = ax[0]; x = np.arange(len(g)); w = 0.38
    a.bar(x - w / 2, g.pct_claims, w, color=SKY, label="Share of claim count"); a.bar(x + w / 2, g.pct_paid, w, color=NAVY, label="Share of paid amount")
    for i, r in g.iterrows():
        a.text(i - w / 2, r.pct_claims + 1, f"{r.pct_claims:.0f}%", ha="center", fontsize=8.5, color=INK); a.text(i + w / 2, r.pct_paid + 1, f"{r.pct_paid:.0f}%", ha="center", fontsize=8.5, color=NAVY, fontweight="bold")
    a.set_xticks(x); a.set_xticklabels([f"{r.Guarantee}\nn={int(r.claims):,}\navg {r['mean']:,.0f}" for _, r in g.iterrows()], fontsize=7); a.set_ylim(0, 85); a.set_ylabel("% of 2003 total"); a.legend(frameon=False, fontsize=8.5, loc="upper right")
    a.set_title("Claim count and paid amount by coverage", loc="left", fontsize=10)
    b = ax[1]; px = np.arange(1, n + 1) / n * 100
    b.plot(px, cum * 100, color=NAVY, lw=2); b.plot([0, 100], [0, 100], color="#9AA7B8", lw=1, ls="--")
    for q in (1, 5, 10, 20):
        k = int(round(n * q / 100)); b.scatter([q], [cum[k - 1] * 100], color=AMB, zorder=5, s=24); b.annotate(f"top {q}%: {cum[k-1]*100:.0f}%", (q, cum[k - 1] * 100), xytext=(q + 6, cum[k - 1] * 100 - 9 if q > 1 else cum[k - 1] * 100 - 4), fontsize=8.5, color=INK)
    b.set_xlabel("Claims ranked largest first (% of claim count)"); b.set_ylabel("Cumulative % of paid amount"); b.set_xlim(0, 100); b.set_ylim(0, 100); b.set_title(f"Cumulative paid amount by claim size rank ({n:,} claims)", loc="left", fontsize=10)
    S["claims"] = save(fig, "s20_claims_exhibit")
    S["claims_n"] = int(n); S["top1"] = float(cum[int(round(n * .01)) - 1] * 100)
    # ---- Exhibit 2: model cost versus actual by predicted-cost decile (held-out policyholders) ----------------------------------
    d = pd.read_csv(TAB / "s09_test_decile_ae_cost.csv"); tot_ae = d.actual.sum() / d.expected.sum()
    fig, ax = plt.subplots(figsize=(5.2, 3.3)); x = d.dec.values
    ax.bar(x - 0.2, d.expected / d.policies, 0.4, color=SKY, label="Expected (model)"); ax.bar(x + 0.2, d.actual / d.policies, 0.4, color=NAVY, label="Actual capped paid")
    ax.set_xticks(x); ax.set_xlabel("Held-out policies ranked by predicted cost (decile 1 = lowest)"); ax.set_ylabel("Cost per policy record"); ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    a2 = ax.twinx(); a2.grid(False); a2.spines["right"].set_visible(True); a2.errorbar(x, d.ae, yerr=[d.ae - d.ae_lo, d.ae_hi - d.ae], fmt="o-", color=AMB, ms=4, lw=1.3, capsize=2, label="A/E with 90% interval")
    a2.axhline(1, color="#9AA7B8", lw=0.8, ls="--"); a2.set_ylim(0, 1.8); a2.set_ylabel("Actual / expected"); a2.legend(frameon=False, fontsize=8.5, loc="upper center", bbox_to_anchor=(0.62, 1.0))
    ax.set_title("Held-out actual vs expected cost by predicted-cost decile", loc="left", fontsize=10)
    S["decile"] = save(fig, "s20_decile_ae"); S["test_ae"] = float(tot_ae)
    # ---- Exhibit 3: segment rate indications with 90% intervals, claim counts, SEG05 highlighted ---------------------------------
    sg = pd.read_csv(TAB / "s11_segment_indications.csv").sort_values("ind_blended"); sg["ok"] = sg.reliable_decision
    fig, ax = plt.subplots(figsize=(6.0, 3.8)); y = np.arange(len(sg))
    cols = [NAVY if s == "SEG05" else (BLUE if ok else "#8E9BB0") for s, ok in zip(sg.segment, sg.ok)]
    ax.barh(y, sg.ind_blended * 100, color=cols, height=0.62)
    ax.errorbar(sg.ind_blended * 100, y, xerr=[(sg.ind_blended - sg.ci_low_90) * 100, (sg.ci_high_90 - sg.ind_blended) * 100], fmt="none", ecolor=INK, elinewidth=0.9, capsize=2)
    ax.axvline(0, color=INK, lw=0.8)
    ax.set_yticks(y); ax.set_yticklabels([f"{s}  ({int(c_)} claims, {int(p_):,} pol.)" for s, c_, p_ in zip(sg.segment, sg.claims, sg.policies)], fontsize=8.3)
    for yi, (v, z) in enumerate(zip(sg.ind_blended * 100, sg.Z)): ax.text(max(sg.ci_high_90.iloc[yi] * 100, 0) + 4, yi, f"{v:+.0f}%  Z={z:.2f}", va="center", fontsize=8, color=INK, fontweight="bold" if sg.segment.iloc[yi] == "SEG05" else None)
    ax.set_xlim(-60, 190); ax.set_xlabel("Blended rate indication, % of current premium (bars: 90% interval)")
    ax.set_title("Blended rate indication by segment, with 90% interval", loc="left", fontsize=9.5)
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=NAVY, label="SEG05"), Patch(color=BLUE, label="Passes reliability screen"), Patch(color="#8E9BB0", label="Does not pass")], frameon=False, fontsize=8, loc="lower right")
    S["segments"] = save(fig, "s20_segment_indications")
    # ---- Exhibit 4: strategy comparison ---------------------------------------------------------------------------------------
    sm = pd.read_csv(TAB / "s14_scenario_summary.csv").set_index("scenario"); base = sm.loc["1 No action", "margin"]
    st = [("Full technical", "2 Full technical repricing"), ("Targeted", "3 Targeted repricing"), ("Blended", "4 Blended remediation")]
    vals = [(sm.loc[k, "margin"] - base) / 1000 for _, k in st]
    fig, ax = plt.subplots(figsize=(4.6, 3.3)); bars = ax.bar([s for s, _ in st], vals, color=[RED, NAVY, "#9FB6D6"], width=0.55)
    for b_, v in zip(bars, vals): ax.text(b_.get_x() + b_.get_width() / 2, v + (8 if v > 0 else -22), f"{v:+.1f}k", ha="center", fontsize=11, fontweight="bold", color=INK)
    ax.axhline(0, color=INK, lw=0.8); ax.set_ylim(-320, 170); ax.set_ylabel("Margin change vs no action (thousand)"); ax.set_title("Incremental margin vs no action, by strategy", loc="left", fontsize=10)
    S["strategy"] = save(fig, "s20_strategy"); S["strategy_vals"] = vals
    # ---- Exhibit 5: margin bridge (waterfall) for SEG05 Targeted -----------------------------------------------------------------
    bdg = R["S24"]["decomposition"]["bridge"]; steps = [("Higher price,\nretained policies", bdg["price"]), ("Volume change\n(fewer loss-making\npolicies)", bdg["volume"]), ("Adverse\nselection", bdg["adverse_selection"])]
    fig, ax = plt.subplots(figsize=(4.9, 3.3)); cum_ = 0; xs = []
    for i, (lab, v) in enumerate(steps):
        ax.bar(i, v / 1000, bottom=cum_ / 1000, color=BLUE if v >= 0 else RED, width=0.55); ax.text(i, (cum_ + v) / 1000 + (2.5 if v >= 0 else -6.5), f"{v/1000:+.1f}k", ha="center", fontsize=10.5, fontweight="bold", color=INK); cum_ += v
    ax.bar(len(steps), cum_ / 1000, color=NAVY, width=0.55); ax.text(len(steps), cum_ / 1000 + 2.5, f"{cum_/1000:+.1f}k", ha="center", fontsize=10.5, fontweight="bold", color=INK)
    ax.set_xticks(range(len(steps) + 1)); ax.set_xticklabels([l for l, _ in steps] + ["Incremental\nmargin"], fontsize=8.5); ax.axhline(0, color=INK, lw=0.8); ax.set_ylim(0, 62)
    ax.set_ylabel("Thousand"); ax.set_title("SEG05 Targeted: incremental margin bridge", loc="left", fontsize=10)
    S["bridge"] = save(fig, "s20_bridge"); S["bridge_total"] = float(cum_)
    # ---- Exhibit 6: held-out actual vs expected claim frequency by crucial rating factor (4 panels, like the reference factor pages) ----
    an = pd.read_parquet(ROOT / "data/processed/analysis_2003.parquet"); tt = pd.read_parquet(ROOT / "data/processed/s09_test_predictions.parquet").merge(an, on="IDpol")
    tt["exp"] = tt[["expN_TPL", "expN_Windscreen", "expN_Damage", "expN_Theft"]].sum(axis=1); tt["act"] = tt[["actN_TPL", "actN_Windscreen", "actN_Damage", "actN_Theft"]].sum(axis=1)
    facs = [("Driver age band", "AgeBand", ["18-24", "25-29", "30-39", "40-49", "50-59", "60+"]), ("Bonus-malus band", "BMBand", ["50", "51-59", "60-69", "70-79", "80-99", "100+"]),
            ("Vehicle price class", "VehClassGrp", ["Cheapest", "Cheaper", "Cheap", "Medium low", "Medium", "Medium high+"]), ("Vehicle age band (years)", "VehAgeBand", ["0-2", "3-5", "6-9", "10-14", "15+"])]
    fig, axs = plt.subplots(2, 2, figsize=(6.6, 4.7), gridspec_kw=dict(hspace=0.7, wspace=0.42)); fac_ae = {}
    for axx, (ttl, col, order) in zip(axs.ravel(), facs):
        g = tt.groupby(col, observed=True).agg(n=("IDpol", "size"), exp=("exp", "sum"), act=("act", "sum")).reindex(order); g["fe"] = g.exp / g.n; g["fa"] = g.act / g.n; xx = np.arange(len(g))
        axx.bar(xx, g.n, color=SKY, width=0.62, alpha=0.55); axx.set_ylim(0, g.n.max() * 1.55); axx.set_xticks(xx); axx.set_xticklabels(order, fontsize=6.3, rotation=(28 if col == "VehClassGrp" else 0), ha=("right" if col == "VehClassGrp" else "center")); axx.tick_params(axis="y", labelsize=6.5); axx.set_ylabel("Policy records", fontsize=6.8)
        a2_ = axx.twinx(); a2_.grid(False); a2_.spines["right"].set_visible(True); a2_.spines["right"].set_color("#9AA7B8")
        a2_.plot(xx, g.fe, color=NAVY, marker="o", ms=3, lw=1.4, label="Expected (model)"); a2_.plot(xx, g.fa, color=AMB, marker="o", ms=3, lw=1.4, label="Actual")
        a2_.set_ylim(0, max(g.fe.max(), g.fa.max()) * 1.45); a2_.tick_params(axis="y", labelsize=6.5); a2_.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
        for xi, (e_, a_) in enumerate(zip(g.exp, g.act)): a2_.text(xi, max(g.fe.max(), g.fa.max()) * 1.32, f"{a_/e_:.2f}", ha="center", fontsize=6.2, color=INK)
        axx.set_title(ttl, loc="left", fontsize=8); fac_ae[col] = {str(k_): float(v_) for k_, v_ in (g.act / g.exp).items()}
    h_, l_ = a2_.get_legend_handles_labels(); fig.legend(h_ + [matplotlib.patches.Patch(color=SKY)], l_ + ["Policy records (A/E printed above each band)"], loc="upper center", ncol=3, frameon=False, fontsize=7.5, bbox_to_anchor=(0.5, 1.02))
    S["factors"] = save(fig, "s20_rating_factors"); S["factor_ae"] = fac_ae
    gg = pd.read_csv(TAB / "s06_by_guarantee_2003.csv"); pc = pd.read_csv(TAB / "s10_premium_components.csv").set_index("component").premium
    covp = {"TPL": float(pc["PremTPLM"] + pc["PremTPLV"]), "Damage": float(pc["PremDamAll"]), "Windscreen": float(pc["PremWindscreen"]), "Theft": float(pc["PremTheft"]), "Fire": float(pc["PremFire"])}
    mat = []; ptot = sum(covp.values()); paid_tot = float(gg.paid.sum()); paid_cov = float(gg[gg.Guarantee.isin(covp)].paid.sum())
    for r_ in gg.itertuples():
        pr_ = covp.get(r_.Guarantee); mat.append([r_.Guarantee, int(r_.claims), float(r_.paid), float(r_.mean), float(r_.pct_paid), pr_, (float(r_.paid) / pr_ if pr_ else None)])
    S["matrix"] = mat; S["matrix_total"] = [int(gg.claims.sum()), paid_tot, paid_tot / gg.claims.sum(), 100.0, ptot, paid_cov / ptot]
    json.dump(S, open(ROOT / "outputs" / "reports" / "exhibits.json", "w"), indent=1); print("exhibits", list(S))


if __name__ == "__main__":
    run()
