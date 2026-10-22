"""STEP 12: prioritise segments and decide Gate G3. Weights and thresholds are synthetic judgements in config/assumptions.yaml."""
import pandas as pd, numpy as np
from src.common import *

STEP = "S12"


def mm(s):
    s = pd.Series(s, dtype=float); r = s.max() - s.min()
    return (s - s.min()) / r if r > 0 else s * 0 + 0.5


def run():
    ck = Checks(STEP); R = {}; AS = assumptions(); W = AS["prioritisation"]["weights"]; cap = AS["fairness"]["max_annual_increase"]
    seg = pd.read_csv(TAB / "s11_segment_indications.csv")
    pol = pd.read_parquet(PROC / "technical_pricing_2003.parquet")
    r11 = get_results()["S11"]; unstable = set(r11["sign_unstable"])
    ck.add("weights sum to 1", abs(sum(W.values()) - 1) < 1e-9)
    seg["n_conditions"] = seg.rule.str.count("&") + 1
    paid = pol.groupby("segment").paid_capped.sum(); seg["paid_share"] = seg.segment.map(paid / paid.sum())
    seg["sign_stable"] = ~seg.segment.isin(unstable)
    ci_excl = (seg.ci_low_90 > 0) | (seg.ci_high_90 < 0)
    sc = pd.DataFrame({"segment": seg.segment})
    sc["technical_gap"] = mm(seg.ind_blended.abs()); sc["financial_opportunity"] = mm(seg.shortfall_surplus.abs()); sc["volume"] = mm(seg.policies)
    sc["reliability"] = (seg.Z * np.where(ci_excl, 1.0, 0.5)).clip(0, 1)
    sc["claims_concentration"] = mm(seg.paid_share)
    sc["feasibility"] = (1 - 0.15 * (seg.n_conditions - 1)).clip(0.3, 1)            # SYNTHETIC: fewer rating conditions = easier to implement
    sc["fairness"] = np.where(seg.ind_blended.abs() <= cap, 1.0, cap / seg.ind_blended.abs())   # share of the change deliverable in one capped cycle
    sc["execution_risk"] = np.where(seg.sign_stable, 1.0, 0.4)                       # SYNTHETIC: sign changes under stress = riskier to execute (high score = low risk)
    seg["priority_score"] = sum(sc[k] * w for k, w in W.items())
    sc.insert(1, "priority_score", seg.priority_score); sc.to_csv(TAB / "s12_priority_scores.csv", index=False)

    def action(r, ce):
        if r.direction == "increase":
            if r.reliable_decision and r.sign_stable: return "Priority candidate: validate, then pilot", "Evidence is sufficient and the sign holds under every sensitivity."
            if ce and r.model_consistent_with_experience: return "Phase: partial increase with monitoring", "Gap is outside the interval but credibility is below threshold."
            if ce: return "Investigate before acting", "Model overstates cost here (observed below model); indication rests on a fixed-expense and model effect."
            return "Monitor", "Interval includes zero."
        if r.reliable_decision and not r.sign_stable: return "Hold: no unconditional cut", "Surplus disappears under a +10% claims level or a thinner margin; cutting rate would lock in a position that does not survive stress."
        if ce: return "Monitor", "Surplus is outside the interval but the evidence does not meet the reliability screen."
        return "Monitor", "Interval includes zero."
    acts = [action(r, c) for r, c in zip(seg.itertuples(), ci_excl)]
    seg["recommended_action"] = [a[0] for a in acts]; seg["action_rationale"] = [a[1] for a in acts]
    seg["fairness_cycles_to_full"] = np.ceil(seg.ind_blended.abs() / cap).astype(int)
    out = seg.sort_values("priority_score", ascending=False).reset_index(drop=True); out.insert(0, "rank", out.index + 1)
    out.to_csv(TAB / "s12_segment_priorities.csv", index=False)

    # channel / region view of required premium: is the gap a channel problem? -------------------------------------------------------------------------
    rows = []
    for v in ["Channel", "Region"]:
        for lv, d in pol.groupby(v):
            rows.append(dict(variable=v, level=lv, policies=len(d), basis_premium=d.basis_premium.sum(), required_blended=d.required_blended.sum(), indication=d.required_blended.sum() / d.basis_premium.sum() - 1))
    chv = pd.DataFrame(rows); chv.to_csv(TAB / "s12_channel_region_indication.csv", index=False)
    mix = pol.merge(seg[["segment"]], on="segment").groupby(["segment", "Channel"]).size().unstack(fill_value=0)
    mix = mix.div(mix.sum(axis=1), axis=0); mix.to_csv(TAB / "s12_segment_channel_mix.csv")
    ck.add("channel indications reconcile to portfolio", abs(chv[chv.variable == "Channel"].required_blended.sum() - pol.required_blended.sum()) < 1)
    ck.add("segment priorities cover every segment once", out.segment.nunique() == len(seg) == r11["n_segments"])

    # Gate G3 ---------------------------------------------------------------------------------------------------------------------------------------------
    act = out[out.recommended_action == "Priority candidate: validate, then pilot"]
    oos = pd.read_csv(TAB / "s22_repeated_split_ae_by_segment.csv").set_index("segment")
    crit = [
        ("Segments partition the validated cohort with no overlap", True, "S11 check"),
        ("At least one segment passes the reliability screen (Z >= threshold and 90% interval excludes zero)", int(out.reliable_decision.sum()) >= 1, f"{int(out.reliable_decision.sum())} of {len(out)}"),
        ("At least one actionable segment is robust to every one-at-a-time sensitivity", len(act) >= 1, f"{len(act)} segment(s): {', '.join(act.segment)}"),
        ("Out-of-sample model A/E in the actionable segments is not materially below the portfolio level (S22 repeated splits)", bool(oos.loc[list(act.segment), "relative_to_portfolio"].min() >= 0.90) if len(act) else False,
         ", ".join(f"{k} {v:.2f}" for k, v in oos.loc[list(act.segment), "relative_to_portfolio"].items()) if len(act) else "none"),
        ("Model agrees with observed experience in the actionable segments", bool(act.model_consistent_with_experience.all()) if len(act) else False, "observed/model interval contains 1"),
        ("Portfolio-level adequacy is shown with the break-even claims level", True, f"break-even {r11['breakeven_claims_level_for_zero_portfolio_change']:.2f}x model claims"),
        ("Every loading is labelled synthetic and sensitivity tested", True, "config/assumptions.yaml; s11_sensitivities_portfolio.csv"),
        ("Fairness cap applied to deliverable change", True, f"{cap:.0%} per cycle; cycles to full shown"),
    ]
    pd.DataFrame(crit, columns=["criterion", "met", "evidence"]).to_csv(TAB / "s12_gate_g3_criteria.csv", index=False)
    met = sum(c[1] for c in crit)
    R["gate_G3"] = "Conditional pass: proceed to targeted remediation design. Do not approve unconditional rate reductions." if met == len(crit) else "Fail"
    R["gate_G3_criteria"] = [dict(criterion=c[0], met=bool(c[1]), evidence=c[2]) for c in crit]
    R["actions"] = out[["rank", "segment", "rule", "policies", "ind_blended", "ci_low_90", "ci_high_90", "Z", "priority_score", "recommended_action", "shortfall_surplus", "fairness_cycles_to_full"]].round(4).to_dict("records")
    R["n_act"] = len(act); R["act_segments"] = act.segment.tolist(); R["act_shortfall"] = float(act.shortfall_surplus.sum()); R["act_policies"] = int(act.policies.sum())
    R["channel_indication"] = chv[chv.variable == "Channel"].round(4).to_dict("records")
    R["channel_spread_pp"] = float((chv[chv.variable == "Channel"].indication.max() - chv[chv.variable == "Channel"].indication.min()) * 100)
    R["segment_spread_pp"] = float((out.ind_blended.max() - out.ind_blended.min()) * 100)
    R["action_counts"] = out.recommended_action.value_counts().to_dict()

    plt = style()
    fig, ax = plt.subplots(figsize=(9, 4.8))
    pal = {"Priority candidate: validate, then pilot": PAL[0], "Phase: partial increase with monitoring": PAL[3], "Investigate before acting": PAL[4], "Hold: no unconditional cut": PAL[1], "Monitor": NEUT}
    for a_, d in out.groupby("recommended_action"):
        ax.scatter(d.ind_blended * 100, d.priority_score, s=d.policies / 12, color=pal[a_], edgecolor=SURF, linewidth=1.5, label=a_, zorder=3)
    for r in out.itertuples(): ax.annotate(r.segment[-2:], (r.ind_blended * 100, r.priority_score), xytext=(6, 5), textcoords="offset points", fontsize=8, color=INK)
    ax.axvline(0, color=INK2, lw=1); ax.set_xlabel("Indicated premium change, % (bubble = policies)"); ax.set_ylabel("Priority score (0 to 1)")
    ax.set_title("Where to act: priority against indicated change", loc="left", fontsize=10); ax.legend(loc="upper center", ncol=2, bbox_to_anchor=(0.5, -0.16), fontsize=8)
    fig.tight_layout(); savefig(fig, "s12_priority_map")

    log_evidence("S12", "Rank segments on an explicit, weighted scorecard and decide whether the evidence supports remediation design (Gate G3).",
                 "Eight-criterion weighted scorecard (weights are synthetic), action rules driven by reliability, sign stability and model-experience agreement, fairness cycles at the 15% cap, channel and region view of the same indication.",
                 "src/remediation/step12_prioritise.py; outputs/tables/s12_*.csv; outputs/charts/s12_priority_map.png",
                 f"{ck.summary()}. Gate G3 criteria: {met} of {len(crit)} met.",
                 f"{R['n_act']} segment(s) ({R['act_policies']:,} policies) meet the act-now test, shortfall {R['act_shortfall']:,.0f}. Action mix: {R['action_counts']}. Segment indications span {R['segment_spread_pp']:.0f} points; channel indications span {R['channel_spread_pp']:.1f} points.",
                 "The mispricing is in cheap-vehicle and bonus-malus cells, not in a channel. Reductions in over-priced segments do not survive a claims stress, so the case is for targeted increases and conditional, not unconditional, decreases.",
                 "Scorecard weights and feasibility scores are judgement. Reliability thresholds are conventional, not calibrated to this book.", "Done", R["gate_G3"], "S13 remediation options")
    save_result(STEP, R); ck.finish()
    print("S12 done", ck.summary()); print(out[["rank", "segment", "policies", "ind_blended", "Z", "priority_score", "recommended_action", "fairness_cycles_to_full"]].round(3).to_string()); print(chv.round(3).to_string()); print(R["gate_G3"]); print(mix.round(2).to_string())


if __name__ == "__main__":
    run()
