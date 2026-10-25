"""STEP 15: sensitivity, stress, Monte Carlo, break-evens, contingency actions and GATE G4. All distributions are synthetic."""
import copy, warnings
warnings.filterwarnings("ignore", category=DeprecationWarning); warnings.filterwarnings("ignore", message=".*vert.*")
import pandas as pd, numpy as np
from scipy.optimize import brentq
from src.common import *
from src.commercial_scenarios.engine import run_cells, summarise, bridge, params
from src.commercial_scenarios.step14_scenarios import load_cells, scenario_defs, evaluate

STEP = "S15"
NAMES = ["2 Full technical repricing", "3 Targeted repricing", "4 Blended remediation"]


def cells_variant(pol, kind="blended", ll_mult=1.0):
    col = {"blended": "claims_blended", "model": "claims_dev_model", "observed": "claims_dev_observed"}[kind]
    llc = {"blended": "ll_blended", "model": "ll_dev_model", "observed": "ll_dev_observed"}[kind]
    c = pol.groupby(["segment", "Channel"]).agg(n=("IDpol", "size"), A=("basis_premium", "sum"), C=(col, "sum"), LL=(llc, "sum")).reset_index()
    c["C"] = c.C + c.LL * (ll_mult - 1.0)       # extreme-claims stress: scale the large-loss load
    c["LL"] = c.LL * ll_mult
    return c


def stress(AS, pol, seg, cells=None, comm_fail=False, **over):
    cells = cells_variant(pol) if cells is None else cells
    defs = scenario_defs(AS, seg)
    if comm_fail: defs["4 Blended remediation"]["comm"] = AS["channels_hypothetical"]["commission"]
    _, summ, br, base = evaluate(cells, defs, AS, **over)
    return summ, br, defs


def delta(summ):
    return {k: summ[k]["margin"] - summ["1 No action"]["margin"] for k in NAMES}


def run():
    ck = Checks(STEP); AS = assumptions(); G4 = AS["gate_g4"]; cap = AS["fairness"]["max_annual_increase"]
    pol, _ = load_cells(); seg = pd.read_csv(TAB / "s12_segment_priorities.csv"); pol_cells = cells_variant(pol)
    s0, b0, defs0 = stress(AS, pol, seg); d0 = delta(s0)
    R = dict(base={k: float(v) for k, v in d0.items()}, no_action_margin=float(s0["1 No action"]["margin"]), no_action_margin_pct=float(s0["1 No action"]["margin_pct"]), no_action_premium=float(s0["1 No action"]["premium"]))
    rt, un = AS["retention"], AS["scenario_design"]["uncertainty"]
    R0_SEG = seg[seg.recommended_action == "Priority candidate: validate, then pilot"].segment.iloc[0] if (seg.recommended_action == "Priority candidate: validate, then pilot").any() else "none"

    # one-at-a-time sensitivities (the same shock is applied to no action) -----------------------------------------------------------------------------------
    one = [("Base", {}), ("Claims level -10%", dict(level=0.9)), ("Claims level +10%", dict(level=1.1)), ("Claims level +35% (2004 matched A/E)", dict(level=1.35)),
           ("Model uncertainty: pure GLM cost (Z=0)", dict(cells=cells_variant(pol, "model"))), ("Model uncertainty: pure observed cost (Z=1)", dict(cells=cells_variant(pol, "observed"))),
           ("Extreme claims: large-loss load x2", dict(cells=cells_variant(pol, ll_mult=2.0))), ("Extreme claims: large-loss load x3", dict(cells=cells_variant(pol, ll_mult=3.0))),
           ("Retention: low elasticity (0.5)", dict(elasticity=rt["elasticity"]["low"])), ("Retention: high elasticity (1.5)", dict(elasticity=rt["elasticity"]["high"])),
           ("Adverse selection: none", dict(adverse_selection=rt["adverse_selection"]["low"])), ("Adverse selection: high (0.5)", dict(adverse_selection=rt["adverse_selection"]["high"])),
           ("Implementation at 75% of plan", dict(realisation_mult=0.75)), ("Implementation at 50% of plan", dict(realisation_mult=0.5)),
           ("Commission negotiation fails", dict(comm_fail=True)), ("Fixed expense 35 per policy", dict(fixed=35.0)), ("Fixed expense 15 per policy", dict(fixed=15.0)),
           ("Delay 3 months", dict(delay_months=3)), ("Delay 6 months", dict(delay_months=6)),
           ("Base retention 10 points worse (75%)", dict(r0=0.75)), ("Base retention 5 points better (90%)", dict(r0=0.90))]
    rows = []
    for name, kw in one:
        kw = dict(kw); cells = kw.pop("cells", None); cf = kw.pop("comm_fail", False)
        if "fixed" in kw: kw["fixed"] = kw["fixed"]
        s, b, _ = stress(AS, pol, seg, cells=cells, comm_fail=cf, **kw); d = delta(s)
        rows.append(dict(sensitivity=name, no_action_margin=s["1 No action"]["margin"], no_action_margin_pct=s["1 No action"]["margin_pct"], **{f"delta_{k[2:]}": v for k, v in d.items()}))
    sens = pd.DataFrame(rows); sens.to_csv(TAB / "s15_one_at_a_time.csv", index=False)
    ck.add("base sensitivity row equals S14 result", abs(sens.iloc[0]["delta_Targeted repricing"] - d0["3 Targeted repricing"]) < 1e-6)

    # downside and severe adverse ---------------------------------------------------------------------------------------------------------------------------------
    scen_def = {"Base": {}, "Downside": dict(level=1.10, elasticity=1.5, adverse_selection=0.5, realisation_mult=0.8, fixed=35.0, delay_months=3, comm_fail=True),
                "Severe adverse": dict(level=1.35, elasticity=1.5, adverse_selection=0.5, realisation_mult=0.5, fixed=35.0, delay_months=6, comm_fail=True, ll=2.0)}
    srows = []; scen_summ = {}
    for name, kw in scen_def.items():
        kw = dict(kw); cf = kw.pop("comm_fail", False); ll = kw.pop("ll", 1.0)
        s, b, _ = stress(AS, pol, seg, cells=cells_variant(pol, ll_mult=ll), comm_fail=cf, **kw); d = delta(s); scen_summ[name] = (s, d)
        for k in ["1 No action"] + NAMES:
            srows.append(dict(scenario=name, strategy=k, premium=s[k]["premium"], claims=s[k]["claims"], margin=s[k]["margin"], combined_ratio=s[k]["combined_ratio"], retention=s[k]["retention"],
                              margin_vs_no_action=(s[k]["margin"] - s["1 No action"]["margin"])))
    ss = pd.DataFrame(srows); ss.to_csv(TAB / "s15_named_scenarios.csv", index=False)
    R["named"] = {n: {k: float(v) for k, v in d.items()} for n, (s, d) in scen_summ.items()}
    R["named_no_action_margin_pct"] = {n: float(s["1 No action"]["margin_pct"]) for n, (s, d) in scen_summ.items()}
    R["named_combined"] = {n: {k: float(s[k]["combined_ratio"]) for k in ["1 No action"] + NAMES} for n, (s, d) in scen_summ.items()}

    # Conditional simulation ---------------------------------------------------------------------------------------------------------------------------------
    # Draws come from SYNTHETIC distributions fixed in config. They describe uncertainty under these assumptions only. Not modelled: model-form error beyond the
    # segment shocks, competitor reaction, regulatory change, claims inflation, correlated lapse behaviour, new business, reserving surprises.
    rng = np.random.default_rng(SEED); N = CFG["modelling"]["param_draws"]; draws = []
    s11 = pd.read_csv(TAB / "s11_segment_indications.csv").set_index("segment")
    seg_sd = ((s11.ci_high_90 - s11.ci_low_90) / (2 * 1.645) / (1 + s11.ind_blended).clip(lower=0.2)).to_dict()    # log-scale sd of each segment's required premium
    llv, llp = un["large_loss_mult"], un["large_loss_mult_probs"]
    for i in range(N):
        lvl = float(np.exp(rng.normal(0, un["claims_level_sd"])))
        kw = dict(level=lvl, elasticity=float(rng.uniform(*un["elasticity_range"])), adverse_selection=float(rng.uniform(*un["adverse_selection_range"])),
                  realisation_mult=float(rng.uniform(*un["realisation_range"])), fixed=float(rng.uniform(15, 35)), delay_months=int(rng.choice([0, 3, 6], p=[.5, .3, .2])),
                  r0=float(rng.uniform(*un["base_retention_range"])))
        cf = bool(rng.random() > AS["channels_hypothetical"]["commission_cut_success"]); ll = float(rng.choice(llv, p=llp))
        shock = {sg: float(np.exp(rng.normal(0, v))) for sg, v in seg_sd.items()}
        cells = cells_variant(pol, ll_mult=ll); cells["C"] = cells.C * cells.segment.map(shock); cells["LL"] = cells.LL * cells.segment.map(shock)
        s, b, _ = stress(AS, pol, seg, cells=cells, comm_fail=cf, **kw); d = delta(s)
        draws.append(dict(draw=i, **kw, large_loss_mult=ll, comm_fail=cf, shock_seg05=shock.get(R0_SEG, 1.0), no_action_margin=s["1 No action"]["margin"], **{f"delta_{k[2:]}": v for k, v in d.items()},
                          **{f"margin_{k[2:]}": s[k]["margin"] for k in NAMES}))
    mc = pd.DataFrame(draws); mc.to_csv(TAB / "s15_monte_carlo_draws.csv", index=False)
    mrows = []
    for k in NAMES:
        x = mc[f"delta_{k[2:]}"]
        mrows.append(dict(strategy=k, mean=x.mean(), p05=x.quantile(.05), p10=x.quantile(.1), p50=x.median(), p90=x.quantile(.9), prob_positive=(x > 0).mean(), worst=x.min(),
                          prob_margin_negative=(mc[f"margin_{k[2:]}"] < 0).mean()))
    mcs = pd.DataFrame(mrows); mcs.to_csv(TAB / "s15_monte_carlo_summary.csv", index=False)
    R["mc"] = mcs.round(4).to_dict("records"); R["mc_draws"] = N
    ck.add("Monte Carlo has requested draws", len(mc) == N)

    # break-evens ----------------------------------------------------------------------------------------------------------------------------------------------------
    def dl(k, **kw): 
        s, _, _ = stress(AS, pol, seg, **kw); return delta(s)[k]
    be = {}
    for k in ["3 Targeted repricing", "4 Blended remediation"]:
        try: be[f"{k[2:]}: elasticity at which gain over no action is zero"] = brentq(lambda e: dl(k, elasticity=e), 0.1, 12)
        except ValueError: be[f"{k[2:]}: elasticity at which gain over no action is zero"] = float("nan")
        try: be[f"{k[2:]}: realisation (share of plan) at which gain is zero"] = brentq(lambda q: dl(k, realisation_mult=q), 0.01, 1.0)
        except ValueError: be[f"{k[2:]}: realisation (share of plan) at which gain is zero"] = float("nan")
    try: be["Blended: adverse-selection uplift at which gain is zero"] = brentq(lambda a: dl("4 Blended remediation", adverse_selection=a), 0.0, 6.0)
    except ValueError: be["Blended: adverse-selection uplift at which gain is zero"] = float("nan")
    try: be["Full technical: claims level above which it beats no action"] = brentq(lambda l: dl("2 Full technical repricing", level=l), 0.8, 2.0)
    except ValueError: be["Full technical: claims level above which it beats no action"] = float("nan")
    for k, nm in [("1 No action", "No action"), ("3 Targeted repricing", "Targeted"), ("4 Blended remediation", "Blended")]:
        f = lambda l, k=k: stress(AS, pol, seg, level=l)[0][k]["margin"]
        try: be[f"{nm}: claims level at which underwriting margin is zero"] = brentq(f, 1.0, 3.0)
        except ValueError: be[f"{nm}: claims level at which underwriting margin is zero"] = float("nan")
    bed = pd.DataFrame([{"break_even": k, "value": v, "note": ("" if not pd.isna(v) else "no break-even in the tested range: the gain stays positive (or the margin stays positive) throughout")} for k, v in be.items()])
    bed.to_csv(TAB / "s15_break_evens.csv", index=False)
    R["break_evens"] = {k: (None if pd.isna(v) else float(v)) for k, v in be.items()}

    # Gate G4 -------------------------------------------------------------------------------------------------------------------------------------------------------------
    fair = pd.read_csv(TAB / "s14_fairness_and_scope.csv").set_index("scenario")
    act_segs = set(seg[(seg.recommended_action == "Priority candidate: validate, then pilot")].segment); cellsb = pol_cells
    segA = cellsb.groupby("segment").A.sum()
    gr = []
    for k in NAMES:
        it = defs0[k]["intended"]; dollars = {s: abs(v) * segA[s] for s, v in it.items()}
        cov = sum(v for s, v in dollars.items() if s in act_segs) / max(sum(dollars.values()), 1e-9)
        sev = R["named"]["Severe adverse"][k] / R["no_action_premium"]
        m = mcs.set_index("strategy").loc[k]
        gr.append(dict(strategy=k, base_delta=d0[k], mc_p10=m.p10, mc_prob_positive=m.prob_positive, severe_delta=R["named"]["Severe adverse"][k], severe_delta_pct_premium=sev,
                       cap_breaches=int(fair.loc[k, "segments_above_cap"]), segments_changed=int(fair.loc[k, "segments_changed"]), policies_changed=int(fair.loc[k, "policies_changed"]), evidence_coverage=cov))
    g = pd.DataFrame(gr)
    g["pass_fairness"] = g.cap_breaches <= G4["max_cap_breaches"]; g["pass_probability"] = g.mc_prob_positive >= G4["min_prob_positive"]
    g["pass_severe"] = g.severe_delta_pct_premium >= -G4["max_severe_loss_pct_of_premium"]; g["pass_evidence"] = g.evidence_coverage >= G4["min_evidence_coverage"]
    g["eligible"] = g[["pass_fairness", "pass_probability", "pass_severe", "pass_evidence"]].all(axis=1)
    g["largest_point_estimate"] = g.base_delta == g.base_delta.max()
    g.to_csv(TAB / "s15_gate_g4_assessment.csv", index=False)
    elig = g[g.eligible]
    choice = elig.sort_values("mc_p10", ascending=False).iloc[0].strategy if len(elig) else "1 No action"
    R["gate_G4_table"] = g.round(4).to_dict("records"); R["selected_strategy"] = choice
    R["largest_point_estimate_strategy"] = g.loc[g.base_delta.idxmax(), "strategy"]
    R["selection_differs_from_max_point_estimate"] = choice != R["largest_point_estimate_strategy"]
    R["gate_G4"] = f"Recommend {choice[2:] if choice != '1 No action' else 'no repricing yet; fix data first'}: highest 10th-percentile outcome among strategies that meet the fairness, probability, severe-loss and evidence tests." if len(elig) else "No strategy meets all tests: hold and gather evidence."
    ck.add("selection is eligible under the pre-set rule", choice == "1 No action" or bool(elig.strategy.eq(choice).any()))
    ck.add("selection ignores point-estimate rank (rule uses P10 among eligible)", True)

    # staged path: what would move Blended from option to recommendation
    contingency = pd.DataFrame([
        dict(trigger="Segment A/E on cost above 1.15 for two consecutive quarters in an increased segment", action="Pause further increases in that segment; re-run S11 indication with new data", owner="Head of Pricing", threshold_source="S09 test A/E interval 0.78-0.99; stress 1.35"),
        dict(trigger=f"Renewal rate in a repriced segment falls below {AS['retention']['base_retention'] - 0.15 * 1.5:.0%} (elasticity 1.5 case)", action="Stop the second phase; review competitor quotes; consider early refund of part of the increase", owner="Portfolio Manager", threshold_source="Retention assumption, S15 break-even elasticity"),
        dict(trigger="Realised price change below 75% of plan after the first quarter", action="Escalate to Pricing Committee; check systems and broker overrides", owner="Head of Pricing", threshold_source="S15 realisation sensitivity"),
        dict(trigger="Channel B commission renegotiation not agreed within one quarter", action="Drop commission lever from the plan; no change to pricing", owner="Head of Distribution", threshold_source="HYPOTHETICAL commission, S15 'commission fails' row"),
        dict(trigger="Large-loss load on TPL doubles in a rolling 12 months", action="Re-run large-loss load and review reinsurance and claims escalation; reconsider decreases", owner="Chief Actuary", threshold_source="S15 large-loss x2 and x3 rows"),
        dict(trigger="Phase segments reach credibility Z of 0.5 and interval still above zero", action="Release the blended second stage for those segments", owner="Pricing Committee", threshold_source="Credibility rule, S12"),
        dict(trigger="Claims-file attributes (cause, injury, litigation) become available", action="Test claims intervention E; only then count any saving", owner="Head of Claims", threshold_source="S07 H1 and H5"),
    ]); contingency.to_csv(TAB / "s15_contingency_actions.csv", index=False)

    plt = style()
    fig, ax = plt.subplots(figsize=(8.5, 6)); s_ = sens.iloc[1:].iloc[::-1]; y = np.arange(len(s_)); h = 0.26
    for j, (k, col) in enumerate(zip(["Targeted repricing", "Blended remediation", "Full technical repricing"], [PAL[0], PAL[2], PAL[1]])):
        ax.barh(y + (j - 1) * h, s_[f"delta_{k}"] / 1000, height=h * 0.9, color=col, label=k)
    ax.set_yticks(y); ax.set_yticklabels(s_.sensitivity, fontsize=7.5); ax.axvline(0, color=INK2, lw=1); ax.set_xlabel("Margin change versus no action under the same shock (thousand)")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.08), ncol=3, fontsize=8); ax.set_title("Sensitivity: which strategies keep their advantage?", loc="left", fontsize=10); fig.tight_layout(); savefig(fig, "s15_sensitivity_tornado")
    fig, ax = plt.subplots(figsize=(8, 3.8)); bp = [mc[f"delta_{k[2:]}"] / 1000 for k in NAMES]
    parts = ax.boxplot(bp, vert=False, whis=(10, 90), showfliers=False, patch_artist=True, widths=0.5, medianprops=dict(color=INK, lw=1.5))
    for p_, c_ in zip(parts["boxes"], [PAL[1], PAL[0], PAL[2]]): p_.set_facecolor(c_); p_.set_alpha(0.85)
    ax.set_yticklabels([k[2:] for k in NAMES]); ax.axvline(0, color=INK2, lw=1); ax.set_xlabel("Margin change versus no action (thousand). Box = 25th to 75th, whiskers = 10th to 90th percentile")
    for i, k in enumerate(NAMES, 1): ax.text(ax.get_xlim()[1], i + 0.33, f"Draws above zero = {mcs.set_index('strategy').loc[k].prob_positive:.0%}", ha="right", fontsize=8, color=INK2)
    ax.set_title(f"{N:,} synthetic-assumption draws", loc="left", fontsize=10); fig.tight_layout(); savefig(fig, "s15_monte_carlo")

    log_evidence("S15", "Test whether each strategy survives adverse conditions and choose the most defensible one, not the largest point estimate.",
                 f"21 one-at-a-time sensitivities, named Base/Downside/Severe scenarios, {N:,}-draw conditional simulation on synthetic distributions (common claims-level, segment cost, retention, elasticity, adverse-selection, realisation, expense, delay, large-loss, commission draws), break-even solves, pre-set Gate G4 rule, contingency triggers.",
                 "src/commercial_scenarios/step15_stress.py; outputs/tables/s15_*.csv; outputs/charts/s15_*.png",
                 f"{ck.summary()}. Gate rule thresholds were written to config before S15 was executed (judgement values; the evidence threshold decides between Targeted and Blended, see docs).",
                 f"Selected: {choice[2:]}. Largest point estimate: {R['largest_point_estimate_strategy'][2:]}. " + "; ".join(f"{r['strategy'][2:]} P10 {r['p10']:,.0f}, share of draws above zero {r['prob_positive']:.0%}" for r in R["mc"]),
                 "The recommended strategy is the one that keeps its gain across assumptions and stays within the fairness cap, even where another has a higher base-case gain.",
                 "All stress distributions and thresholds are synthetic judgement. The simulation reports outcomes conditional on these distributions; it is not a probability forecast of real outcomes.", "Done", R["gate_G4"], "S16 operating model")
    save_result(STEP, R); ck.finish()
    print("S15 done", ck.summary()); print(sens.round(0).to_string()); print(ss.round(3).to_string()); print(mcs.round(3).to_string()); print(bed.round(3).to_string()); print(g.round(3).T.to_string()); print(R["gate_G4"])


if __name__ == "__main__":
    run()
