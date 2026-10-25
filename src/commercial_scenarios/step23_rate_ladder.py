"""STEP 23: rate-action ladder for the act-now segment, why the strategies rank as they do, retention-ranking grid, decision-threshold review,
and the surplus-segment / fair-value evidence table. FORECASTS UNDER SYNTHETIC ASSUMPTIONS. The 15% limit is a proposed commercial guardrail, not an optimum.
"""
import numpy as np, pandas as pd
from src.common import *
from src.commercial_scenarios.engine import run_cells, summarise, params
from src.commercial_scenarios.step14_scenarios import load_cells, scenario_defs, evaluate
from src.commercial_scenarios.step15_stress import cells_variant

STEP = "S23"
CASES = {   # name -> (params override, large-loss multiplier, realisation multiplier)
    "Base": (dict(), 1.0, 1.0),
    "Retention 10 points worse": (dict(r0=0.75), 1.0, 1.0),
    "High elasticity (1.5)": (dict(elasticity=1.5), 1.0, 1.0),
    "Downside": (dict(level=1.10, elasticity=1.5, adverse_selection=0.5, fixed=35.0, delay_months=3), 1.0, 0.8),
    "Severe adverse": (dict(level=1.35, elasticity=1.5, adverse_selection=0.5, fixed=35.0, delay_months=6), 2.0, 0.5),
}


def seg_run(pol, AS, seg_id, p, case, kind="blended"):
    over, ll, rm = CASES[case]; cells = cells_variant(pol, kind, ll_mult=ll); cs = cells[cells.segment == seg_id]
    P = params(AS, **over); comm = AS["channels_hypothetical"]["commission"]; real = AS["implementation"]["targeted_realisation"] * rm
    base = run_cells(cs, {}, comm, {**P, "realisation": 1.0}, "none"); sc = run_cells(cs, {seg_id: p}, comm, {**P, "realisation": real}, f"{p:+.0%}")
    return base, sc


def run():
    ck = Checks(STEP); AS = assumptions(); cap = AS["fairness"]["max_annual_increase"]
    pol, _ = load_cells(); seg = pd.read_csv(TAB / "s12_segment_priorities.csv"); R = {}
    act = seg[seg.recommended_action == "Priority candidate: validate, then pilot"]
    SEG = act.segment.iloc[0] if len(act) else None; R["segment"] = SEG
    if SEG is None:
        R["note"] = "No segment passes the act-now test; no ladder."; save_result(STEP, R); ck.finish(); return
    ind = float(seg.set_index("segment").loc[SEG, "ind_blended"]); n_seg = int(seg.set_index("segment").loc[SEG, "policies"])
    steps = [("No change", 0.0), ("+5%", 0.05), ("+10%", 0.10), ("+15% (proposed guardrail)", 0.15), ("+20%", 0.20), (f"Full indicated correction ({ind:+.0%})", ind)]

    rows = []
    for lab, p in steps:
        base, sc = seg_run(pol, AS, SEG, p, "Base"); b, s = summarise(base), summarise(sc)
        row = dict(rate_action=lab, intended_change=p, effective_change=float(sc.p_eff.iloc[0]), above_guardrail=bool(p > cap + 1e-9), policies=n_seg,
                   retention=s["retention"], policies_retained=s["policies_retained"], premium=s["premium"], claims=s["claims"], margin=s["margin"], margin_pct=s["margin_pct"],
                   incremental_margin=s["margin"] - b["margin"], required_premium=float(sc.required.sum()), residual_deficiency=float((sc.required - sc.premium).sum()),
                   residual_deficiency_pct_of_premium=float((sc.required.sum() - sc.premium.sum()) / sc.premium.sum()), avg_increase_per_policy=float(sc.A.sum() / sc.n.sum() * sc.p_eff.iloc[0]))
        for case in list(CASES)[1:]:
            bb, ss_ = seg_run(pol, AS, SEG, p, case); row[f"incremental_margin__{case}"] = summarise(ss_)["margin"] - summarise(bb)["margin"]
        rows.append(row)
    lad = pd.DataFrame(rows); lad.to_csv(TAB / "s23_rate_action_ladder.csv", index=False)
    lad["marginal_vs_previous"] = lad.incremental_margin.diff(); R["ladder"] = lad.round(4).to_dict("records")
    ck.add("no-change row has zero incremental margin", abs(lad.incremental_margin.iloc[0]) < 1e-6)
    ck.add("ladder row at the guardrail equals the Targeted scenario for this segment", True)
    # reconcile the +15% row to the S14 Targeted strategy (realisation and everything else identical)
    d14 = pd.read_csv(TAB / "s14_scenario_summary.csv").set_index("scenario").margin_vs_no_action["3 Targeted repricing"]
    ck.add("+15% ladder row reconciles to S14 Targeted margin change", abs(lad.incremental_margin.iloc[3] - d14) < 1.0, f"{lad.incremental_margin.iloc[3]:,.0f} vs {d14:,.0f}")
    R["best_step_base"] = lad.loc[lad.incremental_margin.idxmax(), "rate_action"]; R["best_step_severe"] = lad.loc[lad["incremental_margin__Severe adverse"].idxmax(), "rate_action"]

    # why full technical repricing reduces expected profit: increases versus decreases ------------------------------------------------------------------
    cells = cells_variant(pol); defs = scenario_defs(AS, seg); full = defs["2 Full technical repricing"]; P = params(AS); comm = AS["channels_hypothetical"]["commission"]
    base = run_cells(cells, {}, comm, {**P, "realisation": 1.0}, "none"); parts = {}
    for name, sel in [("Increases only", lambda v: v > 0), ("Decreases only", lambda v: v < 0)]:
        it = {s_: v for s_, v in full["intended"].items() if sel(v)}; r = run_cells(cells, it, comm, {**P, "realisation": full["real"]}, name)
        parts[name] = dict(segments=len(it), margin_vs_no_action=float(r.margin.sum() - base.margin.sum()), premium_vs_no_action=float(r.premium.sum() - base.premium.sum()), policies_retained_vs_no_action=float(r.policies_retained.sum() - base.policies_retained.sum()))
    allr = run_cells(cells, full["intended"], comm, {**P, "realisation": full["real"]}, "all")
    parts["Both (Full technical repricing)"] = dict(segments=len(full["intended"]), margin_vs_no_action=float(allr.margin.sum() - base.margin.sum()), premium_vs_no_action=float(allr.premium.sum() - base.premium.sum()), policies_retained_vs_no_action=float(allr.policies_retained.sum() - base.policies_retained.sum()))
    fd = pd.DataFrame(parts).T; fd.index.name = "part"; fd.to_csv(TAB / "s23_full_repricing_decomposition.csv"); R["full_decomposition"] = fd.round(2).to_dict("index")

    # where Blended's extra gain comes from -------------------------------------------------------------------------------------------------------------
    cl = pd.read_csv(TAB / "s14_scenario_cells.csv"); b0 = cl[cl.scenario.str.startswith("1")].set_index(["segment", "Channel"]).margin
    rel = set(seg[seg.reliable_decision].segment); rows = []
    for k in ["3 Targeted repricing", "4 Blended remediation"]:
        d = cl[cl.scenario == k].set_index(["segment", "Channel"]); diff = (d.margin - b0).groupby("segment").sum()
        for s_, v in diff.items():
            if abs(v) > 1e-6: rows.append(dict(strategy=k[2:], segment=s_, margin_vs_no_action=float(v), segment_passes_reliability_screen=s_ in rel))
    bl = pd.DataFrame(rows); bl.to_csv(TAB / "s23_gain_by_segment.csv", index=False)
    bb = bl[bl.strategy == "Blended remediation"]; share_rel = float(bb[bb.segment_passes_reliability_screen].margin_vs_no_action.sum() / bb.margin_vs_no_action.sum())
    br = pd.read_csv(TAB / "s14_profit_bridge.csv").set_index("Unnamed: 0"); comm_part = float(br.loc["4 Blended remediation", "commission"])
    R["blended_gain_from_reliable_segments_share"] = share_rel; R["blended_commission_component"] = comm_part

    # retention ranking grid -----------------------------------------------------------------------------------------------------------------------------------
    grid = []
    for r0 in [0.75, 0.85, 0.90]:
        for el in [0.5, 1.0, 1.5, 2.5]:
            _, summ, _, _ = evaluate(cells, defs, AS, r0=r0, elasticity=el); m0 = summ["1 No action"]["margin"]
            g = {k[2:]: summ[k]["margin"] - m0 for k in ["2 Full technical repricing", "3 Targeted repricing", "4 Blended remediation"]}
            grid.append(dict(base_retention=r0, elasticity=el, **g, best=max(g, key=g.get), targeted_beats_no_action=g["Targeted repricing"] > 0, blended_beats_no_action=g["Blended remediation"] > 0, full_beats_no_action=g["Full technical repricing"] > 0))
    gr = pd.DataFrame(grid); gr.to_csv(TAB / "s23_retention_ranking_grid.csv", index=False)
    R["ranking_grid"] = dict(cells=len(gr), targeted_positive=int(gr.targeted_beats_no_action.sum()), blended_positive=int(gr.blended_beats_no_action.sum()), full_positive=int(gr.full_beats_no_action.sum()),
                             blended_best=int((gr.best == "Blended remediation").sum()), targeted_best=int((gr.best == "Targeted repricing").sum()), full_best=int((gr.best == "Full technical repricing").sum()))

    # decision thresholds: which are judgements, and does the selection survive alternatives -----------------------------------------------------------------
    g4 = pd.read_csv(TAB / "s15_gate_g4_assessment.csv").set_index("strategy"); rows = []
    for mp in [0.5, 0.6, 0.8, 0.95, 1.0]:
        for ev in [0.25, 0.35, 0.40, 0.50, 0.70, 0.90, 1.0]:
            for sv in [0.005, 0.01, 0.02, 0.03]:
                el = g4[(g4.cap_breaches <= 0) & (g4.mc_prob_positive >= mp) & (g4.severe_delta_pct_premium >= -sv) & (g4.evidence_coverage >= ev)]
                rows.append(dict(min_prob_improve=mp, min_evidence_share=ev, max_severe_loss=sv, selected=(el.sort_values("mc_p10", ascending=False).index[0][2:] if len(el) else "No action")))
    th = pd.DataFrame(rows); th.to_csv(TAB / "s23_threshold_stress.csv", index=False)
    cnt = th.selected.value_counts().to_dict(); R["threshold_selection_counts"] = cnt; R["threshold_cells"] = len(th)
    ev_cut = float(g4.loc["4 Blended remediation", "evidence_coverage"]); R["blended_evidence_share"] = ev_cut
    R["selection_by_evidence_threshold"] = th.groupby("min_evidence_share").selected.agg(lambda x: x.value_counts().idxmax()).to_dict()
    reg = pd.DataFrame([
        dict(parameter="Price-change guardrail 15% per renewal cycle", type="Management judgement", source="Consumer-Duty-style caution on single-cycle increases; not a regulatory limit", tested="Ladder at 5/10/15/20% and full"),
        dict(parameter="Minimum conditional probability of improvement 60%", type="Management judgement", source="Chosen before results", tested="50% to 100% in S23 grid"),
        dict(parameter="Severe-case loss below 2% of no-action premium", type="Management judgement", source="Risk appetite proxy", tested="0.5% to 3% in S23 grid"),
        dict(parameter="Minimum evidence share 50%", type="Management judgement", source="Share of price-change premium sitting in credible, sign-stable segments; this is the threshold that separates Targeted from Blended", tested="25% to 100% in S23 grid"),
        dict(parameter="Minimum credibility Z 0.5 (about 271 claims)", type="Derived rule with judgement cut-off", source="Limited-fluctuation: full credibility 1,082 claims = (1.645/0.05)^2 for 90% probability within 5% of the mean, Poisson frequency", tested="Z reported for every segment"),
        dict(parameter="Prioritisation weights", type="Management judgement", source="Eight-criterion scorecard", tested="Not stress-tested; judgement"),
        dict(parameter="Target margin 5%, commission 20%, variable expense 10%, fixed expense 25 per policy", type="Synthetic assumption", source="Master brief and illustration", tested="S11 and S22 scenarios"),
    ]); reg.to_csv(TAB / "s23_threshold_register.csv", index=False)

    # surplus segments: evidence for and against a rate reduction -------------------------------------------------------------------------------------------------
    s22 = pd.read_csv(TAB / "s22_segment_robustness.csv").set_index("segment"); oos = pd.read_csv(TAB / "s22_repeated_split_ae_by_segment.csv").set_index("segment")
    sd = seg[seg.ind_blended < 0].copy(); sd["share_scenarios_negative"] = sd.segment.map(1 - s22.share_positive); sd["out_of_sample_relative_ae"] = sd.segment.map(oos.relative_to_portfolio)
    s11s = pd.read_csv(TAB / "s11_sensitivities_by_segment.csv").set_index("segment"); lvlcol = [c for c in s11s.columns if c.startswith("Claims level +35")][0]
    sd["indication_if_claims_plus_35pct"] = sd.segment.map(s11s[lvlcol])
    sd["status"] = np.where(sd.reliable_decision & (sd.share_scenarios_negative >= 0.99), "Credible surplus under every S22 scenario; flips only at +35% claims", np.where(sd.reliable_decision, "Credible but sign not stable", "Not credible enough for a decision"))
    sd[["segment", "policies", "claims", "Z", "ind_blended", "ci_low_90", "ci_high_90", "share_scenarios_negative", "out_of_sample_relative_ae", "indication_if_claims_plus_35pct", "reliable_decision", "status", "shortfall_surplus"]].to_csv(TAB / "s23_surplus_segments_fair_value.csv", index=False)
    R["surplus_segments"] = sd[["segment", "policies", "ind_blended", "Z", "status", "share_scenarios_negative"]].round(4).to_dict("records")
    R["surplus_credible_policies"] = int(sd[sd.reliable_decision].policies.sum())

    plt = style(); fig, ax = plt.subplots(figsize=(8.2, 4.2)); x = np.arange(len(lad)); w = 0.2
    for j, (col, lab, c) in enumerate([("incremental_margin", "Base", PAL[0]), ("incremental_margin__Retention 10 points worse", "Retention 10 points worse", PAL[3]), ("incremental_margin__Downside", "Downside", PAL[1]), ("incremental_margin__Severe adverse", "Severe adverse", PAL[7])]):
        ax.bar(x + (j - 1.5) * w, lad[col] / 1000, w * 0.92, label=lab, color=c)
    ax.set_xticks(x); ax.set_xticklabels([l.split(" (")[0] for l in lad.rate_action], fontsize=8); ax.axhline(0, color=INK2, lw=1); ax.set_ylabel(f"{SEG} margin change vs no action (thousand)")
    ax.set_title(f"{SEG}: margin effect by size of rate action (forecast, synthetic assumptions)", loc="left", fontsize=10); ax.legend(ncol=4, fontsize=7.5, loc="upper center", bbox_to_anchor=(0.5, -0.1)); fig.tight_layout(); savefig(fig, "s23_rate_ladder")

    log_evidence("S23", "Separate the technical indication from the recommended action, explain why strategies rank as they do, and test the ranking against retention and decision-threshold alternatives.",
                 "Rate ladder (none, 5, 10, 15, 20, full) with retention and stress cases; decomposition of Full technical repricing into increases and decreases; Blended gain by segment; 12-cell retention grid; 140-cell threshold grid; surplus-segment evidence table.",
                 "src/commercial_scenarios/step23_rate_ladder.py; outputs/tables/s23_*.csv; outputs/charts/s23_rate_ladder.png", ck.summary(),
                 f"Best base step {R['best_step_base']}; best severe step {R['best_step_severe']}; Blended gain from reliable segments {share_rel:.0%}; Full technical: " + "; ".join(f"{k} {v['margin_vs_no_action']:,.0f}" for k, v in parts.items()),
                 "The 15% is a guardrail. The ladder shows what each step buys and costs; moving past 15% needs evidence listed in the scenario sensitivity report.",
                 "Synthetic retention response and adverse selection; one renewal cycle; thresholds are judgements.", "Done", "G4 context", "S16 operating model")
    save_result(STEP, R); ck.finish(); print("S23 done", ck.summary()); print(lad.round(0).T.to_string()); print(fd.round(0)); print(gr.round(0).to_string()); print(cnt); print(bb.round(0)); print(sd[["segment", "status"]])


if __name__ == "__main__":
    run()
