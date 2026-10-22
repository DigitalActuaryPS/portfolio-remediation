"""STEP 11: conditional technical pricing, segment indications, credibility and sensitivities.

Required premium = (expected claims cost x development + fixed expense per policy) / (1 - commission - variable expense - target margin)
Every loading is a synthetic assumption from config/assumptions.yaml. Output is CONDITIONAL on those assumptions.
"""
import pandas as pd, numpy as np
from sklearn.tree import DecisionTreeRegressor
from src.common import *

STEP = "S11"
TREE_FEATS = ["AgeBand", "BMBand", "VehAgeBand", "VehClassGrp", "VehPowerGrp", "LicenceGrp", "UsageGrp", "AreaGrp", "Garage", "PayFreq", "Region", "Channel", "VehGas"]


def cost_frames(a3, s3, AS):
    """Per-policy development-adjusted claims cost, model-based and observed-based (capped + large-loss load)."""
    dev, LL = AS["pricing"]["claims_development_factor"], get_results()["S09"]["large_loss_load_tpl"]
    n = len(a3)
    fire, oth = a3.PaidCap_Fire.sum() / n, a3.PaidCap_Other.sum() / n
    m = pd.DataFrame(index=a3.index)
    for g in ["TPL", "Windscreen", "Damage", "Theft"]:
        m[g] = s3[f"cost_capped_{g}"].values
    m["TPL_LL"] = s3["cost_capped_TPL"].values * LL
    m["Fire"], m["Other"] = fire, oth
    o = pd.DataFrame(index=a3.index)
    for g in ["TPL", "Windscreen", "Damage", "Theft", "Fire", "Other"]:
        o[g] = a3[f"PaidCap_{g}"].values
    o["TPL_LL"] = a3["PaidCap_TPL"].values * LL
    return m, o, dev, LL


def dev_cost(frame, dev, dev_mult=1.0, level=1.0):
    d = {k: 1 + (v - 1) * dev_mult for k, v in dev.items()}
    tot = sum(frame[g] * d[g] for g in ["TPL", "Windscreen", "Damage", "Theft", "Fire", "Other"]) + frame["TPL_LL"] * d["TPL"]
    return tot * level


def rule_text(tree, X, leaf):
    """Readable segment definition: positive conditions, plus exclusions only for variables with no positive condition."""
    t = tree.tree_; names = X.columns; par = {}
    for i in range(t.node_count):
        for c in (t.children_left[i], t.children_right[i]):
            if c != -1: par[c] = i
    pos, neg, node = {}, {}, leaf
    while node in par:
        p = par[node]; var, lv = names[t.feature[p]].split("=", 1)
        if t.children_left[p] == node: neg.setdefault(var, []).append(lv)
        else: pos.setdefault(var, []).append(lv)
        node = p
    parts = [f"{v}={' / '.join(l)}" for v, l in pos.items()] + [f"{v} not in ({', '.join(l)})" for v, l in neg.items() if v not in pos]
    return " & ".join(parts) if parts else "all"


def run():
    ck = Checks(STEP); R = {}
    AS = assumptions(); P = AS["pricing"]
    a3 = pd.read_parquet(PROC / "analysis_2003.parquet"); s3 = pd.read_parquet(PROC / "scored_2003.parquet")
    assert (a3.IDpol.values == s3.IDpol.values).all()
    n = len(a3); Lload = P["commission_rate"] + P["variable_expense_rate"] + P["target_margin"]
    fixed = P["fixed_expense_per_policy"]; Z_full = CFG["modelling"]["full_credibility_claims"]
    m, o, dev, LL = cost_frames(a3, s3, AS)
    A = a3.PremClaimsBasis.values

    def tech(cost, fixed_=fixed, L=Lload): return (cost + fixed_) / (1 - L)
    cm, co = dev_cost(m, dev), dev_cost(o, dev)
    Tm, To = tech(cm), tech(co)
    ck.add("model capped cost reconciles to S09 scoring", abs((m[["TPL", "Windscreen", "Damage", "Theft"]].sum(axis=1) + m.Fire + m.Other).sum() - s3.cost_capped_total.sum()) < 1)
    ck.add("observed capped cost reconciles to cohort capped payments", abs(o[["TPL", "Windscreen", "Damage", "Theft", "Fire", "Other"]].sum().sum() - a3.Paid_capped.sum()) < 1)
    ck.add("loadings leave a positive denominator", 1 - Lload > 0)

    # portfolio ----------------------------------------------------------------------------------------------------------
    port = dict(policies=n, basis_premium=float(A.sum()), model_claims_dev=float(cm.sum()), observed_claims_dev=float(co.sum()),
                fixed_expense=float(fixed * n), required_model=float(Tm.sum()), required_observed=float(To.sum()),
                indication_model=float(Tm.sum() / A.sum() - 1), indication_observed=float(To.sum() / A.sum() - 1),
                expected_combined_ratio_model=float((cm.sum() + fixed * n + (P["commission_rate"] + P["variable_expense_rate"]) * A.sum()) / A.sum()),
                claims_ratio_model=float(cm.sum() / A.sum()), expense_ratio_fixed=float(fixed * n / A.sum()),
                actual_uncapped_paid_ratio=float(a3.Paid.sum() / A.sum()))
    R["portfolio"] = port
    ck.add("portfolio combined ratio identity", abs(port["expected_combined_ratio_model"] - (port["claims_ratio_model"] + port["expense_ratio_fixed"] + 0.30)) < 1e-9)

    # per-policy ratio and segment tree -----------------------------------------------------------------------------------------
    ratio = Tm / A
    X = pd.get_dummies(a3[TREE_FEATS].astype(str), prefix_sep="=").astype(float)
    tc = CFG["segmentation"]
    tree = DecisionTreeRegressor(max_leaf_nodes=tc["tree_max_leaves"], min_samples_leaf=tc["tree_min_leaf_policies"], random_state=SEED)
    tree.fit(X, ratio, sample_weight=A)
    leaf = tree.apply(X)
    ck.add("every policy is in exactly one segment", len(leaf) == n and pd.Series(leaf).notna().all())
    seg_map = {l: f"SEG{k+1:02d}" for k, l in enumerate(pd.Series(leaf).value_counts().index)}
    a3["segment"] = pd.Series(leaf).map(seg_map).values
    rules = {seg_map[l]: rule_text(tree, X, l) for l in seg_map}

    def seg_table(dev_mult=1.0, level=1.0, fixed_=fixed, L=Lload, boot=0):
        cm_ = dev_cost(m, dev, dev_mult, level); co_ = dev_cost(o, dev, dev_mult, level)
        T_m, T_o = tech(cm_, fixed_, L), tech(co_, fixed_, L)
        rows = []
        for s, ix in a3.groupby("segment").groups.items():
            ix = np.asarray(ix); cl = a3.PayClaims.values[ix].sum(); Z = min(1.0, np.sqrt(cl / Z_full))
            Tm_s, To_s, A_s = T_m[ix].sum(), T_o[ix].sum(), A[ix].sum()
            blend = Z * To_s + (1 - Z) * Tm_s
            rows.append(dict(segment=s, ix=ix, policies=len(ix), claims=int(cl), Z=Z, basis_premium=A_s, ind_model=Tm_s / A_s - 1, ind_observed=To_s / A_s - 1, ind_blended=blend / A_s - 1))
        return pd.DataFrame(rows)

    seg = seg_table()
    # cluster bootstrap of the observed component (resample stems) ------------------------------------------------------------------
    stems = a3.stem.values; us, inv = np.unique(stems, return_inverse=True)
    B = 1000; rng = np.random.default_rng(SEED)
    # per-stem aggregates for each segment
    ci = {}
    for r in seg.itertuples():
        ix = r.ix
        st = pd.DataFrame({"s": inv[ix], "To": To[ix], "Tm": Tm[ix], "A": A[ix]}).groupby("s").sum().to_numpy()
        draws = rng.integers(0, len(st), size=(B, len(st)))
        To_b, Tm_b, A_b = st[draws, 0].sum(1), st[draws, 1].sum(1), st[draws, 2].sum(1)
        blend_b = (r.Z * To_b + (1 - r.Z) * Tm_b) / A_b - 1
        ci[r.segment] = (np.percentile(blend_b, 5), np.percentile(blend_b, 95))
    seg["ci_low_90"] = seg.segment.map(lambda s: ci[s][0]); seg["ci_high_90"] = seg.segment.map(lambda s: ci[s][1])
    seg["rule"] = seg.segment.map(rules)
    seg["avg_premium"] = seg.basis_premium / seg.policies
    seg["required_blended"] = [(r.Z * To[r.ix].sum() + (1 - r.Z) * Tm[r.ix].sum()) for r in seg.itertuples()]
    seg["avg_required"] = seg.required_blended / seg.policies
    seg["shortfall_surplus"] = seg.required_blended - seg.basis_premium
    seg["reliable_decision"] = (seg.Z >= AS["prioritisation"]["min_credibility"]) & ((seg.ci_low_90 > 0) | (seg.ci_high_90 < 0))
    seg["direction"] = np.where(seg.ind_blended > 0, "increase", "decrease")
    ck.add("segment policies sum to cohort", seg.policies.sum() == n)
    ck.add("segment basis premium sums to cohort", abs(seg.basis_premium.sum() - A.sum()) < 1)
    ck.add("segment model required premium sums to portfolio", abs(sum(Tm[ix].sum() for ix in seg.ix) - Tm.sum()) < 1)
    ck.add("min leaf size respected", seg.policies.min() >= tc["tree_min_leaf_policies"])
    ck.add("credibility in [0,1]", bool(((seg.Z >= 0) & (seg.Z <= 1)).all()))
    ck.add("CI brackets the blended point estimate (most segments)", int(((seg.ci_low_90 <= seg.ind_blended) & (seg.ind_blended <= seg.ci_high_90)).sum()) >= len(seg) - 1)
    seg["surplus_pct_of_total_abs"] = seg.shortfall_surplus.abs() / seg.shortfall_surplus.abs().sum()
    # model-observed check by segment ----------------------------------------------------------------------------------------------
    chk = []
    for r in seg.itertuples():
        ix = r.ix; g = pd.DataFrame({"s": inv[ix], "o": co[ix], "m": cm[ix]}).groupby("s").sum()
        d = g.to_numpy(); dr = rng.integers(0, len(d), size=(500, len(d))); ae = d[dr, 0].sum(1) / d[dr, 1].sum(1)
        chk.append((co[ix].sum() / cm[ix].sum(), np.percentile(ae, 2.5), np.percentile(ae, 97.5)))
    seg["obs_over_model"] = [c[0] for c in chk]; seg["obs_over_model_lo"] = [c[1] for c in chk]; seg["obs_over_model_hi"] = [c[2] for c in chk]
    seg["model_consistent_with_experience"] = (seg.obs_over_model_lo <= 1) & (seg.obs_over_model_hi >= 1)
    out = seg.drop(columns=["ix"]).sort_values("ind_blended", ascending=False)
    out.to_csv(TAB / "s11_segment_indications.csv", index=False)

    # policy-level output for downstream steps -----------------------------------------------------------------------------------------
    bl = seg.set_index("segment")
    pol = pd.DataFrame({"IDpol": a3.IDpol, "stem": a3.stem, "segment": a3.segment, "Channel": a3.Channel, "Region": a3.Region, "basis_premium": A, "total_premium": a3.PremTot,
                        "claims_dev_model": cm.values, "claims_dev_observed": co.values, "required_model": Tm.values, "required_observed": To.values,
                        "paid_capped": a3.Paid_capped, "pay_claims": a3.PayClaims})
    pol["ll_dev_model"] = (m.TPL_LL * dev["TPL"]).values; pol["ll_dev_observed"] = (o.TPL_LL * dev["TPL"]).values
    pol["Z"] = pol.segment.map(bl.Z)
    pol["claims_blended"] = pol.Z * pol.claims_dev_observed + (1 - pol.Z) * pol.claims_dev_model
    pol["ll_blended"] = pol.Z * pol.ll_dev_observed + (1 - pol.Z) * pol.ll_dev_model
    pol["required_blended"] = pol.Z * pol.required_observed + (1 - pol.Z) * pol.required_model
    pol["seg_indication"] = pol.segment.map(bl.ind_blended)
    ck.add("blended claims plus fixed expense, grossed up, equals blended required premium", abs(((pol.claims_blended + fixed) / (1 - Lload)).sum() - pol.required_blended.sum()) < 1)
    ck.add("policy-level blended required sums to segment table", abs(pol.required_blended.sum() - seg.required_blended.sum()) < 1)
    pol.to_parquet(PROC / "technical_pricing_2003.parquet", index=False)
    R["segments"] = out.round(4).to_dict("records")
    R["n_segments"] = len(out); R["n_reliable"] = int(out.reliable_decision.sum())
    R["n_increase_reliable"] = int((out.reliable_decision & (out.direction == "increase")).sum()); R["n_decrease_reliable"] = int((out.reliable_decision & (out.direction == "decrease")).sum())
    R["shortfall_reliable_increase"] = float(out[out.reliable_decision & (out.direction == "increase")].shortfall_surplus.sum())
    R["surplus_reliable_decrease"] = float(-out[out.reliable_decision & (out.direction == "decrease")].shortfall_surplus.sum())
    R["gross_dispersion"] = float(out.shortfall_surplus.abs().sum() / A.sum())
    R["net_blended_indication"] = float(out.required_blended.sum() / A.sum() - 1)
    R["spread_indication"] = [float(out.ind_blended.min()), float(out.ind_blended.max())]

    # sensitivities ---------------------------------------------------------------------------------------------------------------------------
    scen = [("Base", {}), ("Development: none", dict(dev_mult=0.0)), ("Development: 2x tail", dict(dev_mult=2.0)),
            ("Claims level -10%", dict(level=0.90)), ("Claims level +10%", dict(level=1.10)), ("Claims level +35% (2004 matched A/E stress)", dict(level=1.35)),
            ("Fixed expense 15", dict(fixed_=15.0)), ("Fixed expense 35", dict(fixed_=35.0)),
            ("Target margin 0%", dict(L=Lload - P["target_margin"])), ("Target margin 10%", dict(L=Lload + P["target_margin"])),
            ("Commission 15%", dict(L=Lload - 0.05)), ("Commission 25%", dict(L=Lload + 0.05))]
    srows, sg = [], {}
    for name, kw in scen:
        t = seg_table(**kw); sg[name] = t.set_index("segment").ind_blended
        req = (t.ind_blended + 1) * t.basis_premium
        srows.append(dict(scenario=name, portfolio_indication=float(req.sum() / A.sum() - 1), segments_needing_increase=int((t.ind_blended > 0).sum()), segments_needing_decrease=int((t.ind_blended < 0).sum())))
    sens = pd.DataFrame(srows); sens.to_csv(TAB / "s11_sensitivities_portfolio.csv", index=False)
    sgm = pd.DataFrame(sg); sgm.to_csv(TAB / "s11_sensitivities_by_segment.csv")
    sign_stable = (np.sign(sgm).nunique(axis=1) == 1)
    R["sensitivities"] = sens.round(4).to_dict("records"); R["sign_stable_segments"] = int(sign_stable.sum()); R["sign_unstable"] = sorted(sgm.index[~sign_stable].tolist())
    # exact break-even: claims multiplier k such that sum((k*cm+fixed)/(1-L)) = sum(A)
    k = (A.sum() * (1 - Lload) - fixed * n) / cm.sum()
    R["breakeven_claims_level_for_zero_portfolio_change"] = float(k)
    ck.add("break-even claims multiplier reproduces portfolio adequacy", abs(((k * cm.values + fixed) / (1 - Lload)).sum() - A.sum()) < 1)
    ck.add("base scenario in sensitivity table equals base indication", abs(sens.portfolio_indication.iloc[0] - R["net_blended_indication"]) < 1e-9)

    # charts -------------------------------------------------------------------------------------------------------------------------------------
    plt = style()
    o2 = out.sort_values("ind_blended")
    fig, ax = plt.subplots(figsize=(9.5, 5.0)); y = np.arange(len(o2))
    cols = [PAL[0] if r else NEUT for r in o2.reliable_decision]
    ax.barh(y, o2.ind_blended * 100, color=cols, height=0.55)
    ax.errorbar(o2.ind_blended * 100, y, xerr=[(o2.ind_blended - o2.ci_low_90) * 100, (o2.ci_high_90 - o2.ind_blended) * 100], fmt="none", ecolor=INK2, capsize=3, lw=1)
    for yi, r in zip(y, o2.itertuples()):
        ax.text(max(r.ci_high_90, 0) * 100 + 1.5, yi, f"{r.ind_blended*100:+.0f}%  ({r.policies:,} pol.)", va="center", fontsize=8, color=INK)
    ax.set_yticks(y); ax.set_yticklabels(o2.segment); ax.axvline(0, color=INK2, lw=1)
    ax.set_xlabel("Indicated premium change on claims-testable premium, % (90% interval). Blue = reliable, grey = not reliable")
    ax.set_title("Segment indications under illustrative loadings", loc="left", fontsize=10); fig.tight_layout(); savefig(fig, "s11_segment_indications")
    fig, ax = plt.subplots(figsize=(8, 4.2)); s_ = sens.iloc[::-1]; y = np.arange(len(s_))
    ax.barh(y, s_.portfolio_indication * 100, color=[PAL[0] if v >= 0 else PAL[1] for v in s_.portfolio_indication], height=0.55)
    for yi, v in zip(y, s_.portfolio_indication): ax.text(v * 100 + (0.4 if v >= 0 else -0.4), yi, f"{v*100:+.1f}%", va="center", ha="left" if v >= 0 else "right", fontsize=8.5)
    ax.set_yticks(y); ax.set_yticklabels(s_.scenario, fontsize=8); ax.axvline(0, color=INK2, lw=1)
    ax.set_xlabel("Portfolio indicated premium change, %"); ax.set_title("Is the average adequate? Depends on claims level and loadings", loc="left", fontsize=10)
    fig.tight_layout(); savefig(fig, "s11_sensitivity_portfolio")

    log_evidence("S11", "Convert expected cost into a conditional required premium and show where, and how reliably, premium diverges from it.",
                 "Development-adjusted model cost with large-loss load; required premium under synthetic loadings; 12-leaf premium-weighted tree on the required/actual ratio; credibility blend of model and observed cost per segment; stem-cluster bootstrap 90% intervals; one-at-a-time sensitivities.",
                 "src/technical_pricing/step11_technical_pricing.py; outputs/tables/s11_*.csv; outputs/charts/s11_*.png; data/processed/technical_pricing_2003.parquet",
                 f"{ck.summary()}. Segments partition the cohort exactly; premium and required premium reconcile to portfolio totals.",
                 f"Portfolio indication {port['indication_model']*100:+.1f}% (model) and {port['indication_observed']*100:+.1f}% (observed cost). Segment spread {R['spread_indication'][0]*100:+.0f}% to {R['spread_indication'][1]*100:+.0f}%. {R['n_reliable']} of {R['n_segments']} segments pass the reliability screen. Break-even claims level {k:.2f}x model.",
                 "Conditional on synthetic loadings: the book is roughly adequate on average, so the issue is dispersion between segments, not a blanket rate need.",
                 "Commission, expenses, margin and development factors are illustrative. Model-parameter uncertainty is not in the intervals, only claims-experience noise.", "Done", "G3 (after S12)", "S12 prioritisation")
    save_result(STEP, R); ck.finish()
    print("S11 done", ck.summary()); print(port); print(out.drop(columns=["rule", "surplus_pct_of_total_abs"]).round(3).to_string()); print(sens.round(3).to_string()); print({k_: R[k_] for k_ in ["n_reliable", "n_increase_reliable", "n_decrease_reliable", "shortfall_reliable_increase", "surplus_reliable_decrease", "gross_dispersion", "net_blended_indication", "sign_unstable", "breakeven_claims_level_for_zero_portfolio_change"]})
    for s, r in rules.items(): print(s, r)


if __name__ == "__main__":
    run()
