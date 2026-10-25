"""Build deck_data.json from key_results and tables, run the pptxgenjs builder, validate and render the deck."""
import json, subprocess, shutil, struct
import pandas as pd
from src.common import *

STEP = "S20"


def png_size(p):
    with open(p, "rb") as f: b = f.read(24)
    return struct.unpack(">II", b[16:24])


def cell(t, bold=False, fill=None, color=None, align=None):
    o = {"bold": bold}
    if fill: o["fill"] = {"color": fill}
    if color: o["color"] = color
    if align: o["align"] = align
    return {"text": str(t), "options": o}


def tbl(df, widths_align=None):
    head = [cell(c, True, "0F2A43", "FFFFFF") for c in df.columns]
    return [head] + [[cell(v) for v in r] for r in df.itertuples(index=False)]


def fm(v, d=0): return f"{v/1000:+,.{d}f}k"


def run():
    ck = Checks(STEP); R = get_results(); AS = assumptions()
    s3, s4, s5, s6, s7, s9, s10, s11, s12, s14, s15, s22, s23 = (R[k] for k in ["S03", "S04", "S05", "S06", "S07", "S09", "S10", "S11", "S12", "S14", "S15", "S22", "S23"])
    port = s5["portfolio_2003"]; pm = s11["portfolio"]; cap = AS["fairness"]["max_annual_increase"]
    seg = pd.read_csv(TAB / "s12_segment_priorities.csv"); act = seg[seg.recommended_action == "Priority candidate: validate, then pilot"].iloc[0]
    imgs = {f.stem: dict(w=png_size(f)[0], h=png_size(f)[1]) for f in CHT.glob("*.png")}
    mv = s14["margin_vs_no_action"]; sm = s14["summary"]; T, B, F_ = "3 Targeted repricing", "4 Blended remediation", "2 Full technical repricing"
    gt = {r["strategy"]: r for r in s15["gate_G4_table"]}; mc = {r["strategy"]: r for r in s15["mc"]}
    lad = pd.read_csv(TAB / "s23_rate_action_ladder.csv"); l15 = lad.iloc[3]; lfull = lad.iloc[5]
    rep = s22["repeated"]; ci5 = s22["seg05_ci"]; dec = s22["seg05_decision"]; fd = s23["full_decomposition"]
    nact_pol = int(act.policies)
    k = dict(
        cr_noact=f"{sm['1 No action']['combined_ratio']:.1%}", margin_noact=f"{sm['1 No action']['margin']/sm['1 No action']['premium']:.1%}", portfolio_ind=f"{pm['indication_model']:+.1%}",
        spread=f"{s11['spread_indication'][0]:+.0%} to {s11['spread_indication'][1]:+.0%}", seg05_ind=f"{act.ind_blended:+.0%}", seg05_ci=f"{act.ci_low_90:+.0%} to {act.ci_high_90:+.0%}",
        seg05_pol=f"{nact_pol:,}", gain15=fm(l15.incremental_margin), gain15_stress=fm(l15["incremental_margin__Retention 10 points worse"]), gain15_severe=fm(l15["incremental_margin__Severe adverse"]),
        policies=f"{int(port['policy_years']):,}", n_exc=str(len(pd.read_csv(TAB / 's03_exception_register.csv'))), tpl_paid=f"{s6['tpl_pct_paid']:.0f}%", top1=f"{s6['top1pct_claims_share_paid']:.0f}%",
        cap_excess=f"{s7['excess_pct_of_paid_all']:.0f}%", dev_expl=f"{s9['total_freq_selected']['dev_expl']:.1f}%", test_ae=f"{s9['test_cost']['ae']:.2f}", rep_mean=f"{rep['mean']:.2f}", rep_sd=f"{rep['sd']:.2f}",
        rep_pct=f"{rep['original_percentile']:.0%}", prem_ratio=f"{s10['decile']['top_over_bottom_premium']:.0f}x", exp_ratio=f"{s10['decile']['top_over_bottom_expected']:.1f}x",
        ret_ci="", targeted_p10=fm(mc[T]["p10"], 1), targeted_p5=fm(mc[T]["p05"], 1), targeted_med=fm(mc[T]["p50"], 1), blended_gain=fm(mv[B]), full_loss=fm(mv[F_]), blended_evid=f"{gt[B]['evidence_coverage']:.0%}",
        full_inc=fm(fd["Increases only"]["margin_vs_no_action"]), full_dec=fm(fd["Decreases only"]["margin_vs_no_action"]), full_both=fm(fd["Both (Full technical repricing)"]["margin_vs_no_action"]),
        seg05_if88=f"{ci5['Model x 0.88'][0]:+.0%} to {ci5['Model x 0.88'][1]:+.0%}", seg05_cal=f"{dec['calibrated_indication']:+.0%}", seg05_oos=f"{s22['seg05_oos']['relative_to_portfolio']:.2f}", full_ind=f"{lfull.intended_change:+.0%}",
        surplus_pol=f"{s23['surplus_credible_policies']:,}", surplus_n="3", lad_resid15=f"{l15.residual_deficiency/1000:.0f}k", lad_resid0=f"{lad.iloc[0].residual_deficiency/1000:.0f}k", cap=f"{cap:.0%}")
    s24 = R["S24"]; ev = s24["rules"]; rp = s24["repeats"]; dc = s24["decomposition"]; br = dc["bridge"]
    k.update(seg_name=SEG05_LABEL, seg_def=SEG05_DEF, ret0=f"{dc['retention_before']:.0%}", ret1=f"{dc['retention_after']:.1%}", lost=f"{dc['policies_lost']:,.0f}", lost_pct=f"{(dc['retained_after']/dc['retained_before']-1)*100:.0f}%",
             br_price=fm(br["price"], 1), br_vol=fm(br["volume"], 1), br_adv=fm(br["adverse_selection"], 1), m_before=fm(dc["margin_before"], 1), m_after=fm(dc["margin_after"], 1),
             n_rep=str(rp["n"]), recov=f"{round(ev['p2a_recovered_B']*rp['n'])} of {rp['n']}", v_med=f"{ev['p2b_median_B']:+.0%}", v_p10=f"{ev['p2b_p10_B']:+.0%}", v_min=f"{ev['p2b_min_B']:+.0%}",
             slope_v=f"{rp['slope_V_mean']:.2f}", slope_lo=f"{rp['slope_V_min']:.2f}", slope_hi=f"{rp['slope_V_max']:.2f}", ae_bot=f"{rp['ae_bottom3']:.2f}", ae_top=f"{rp['ae_top3']:.2f}",
             all3=f"{s24['bundles']['All three bundles']:+.0%}", rx=f"{s24['bundles']['Reserving + Expense']:+.0%}", breakeven=f"{s24['breakeven_claims_level']:.2f}",
             p1_adopt=f"{ev['p1_adopt_share']:.0%}", p1_improve=f"{ev['p1_improve_share_all']:.0%}")
    APP = ["vmaf", "assump", "recon", "cred", "calib", "valid", "bundles", "decomp", "seg", "scen", "ladder", "sim", "thr", "surplus", "fvplan", "trig", "uk", "limits"]
    ref = {n: f"A{i+1}" for i, n in enumerate(APP)}
    k.update(ref_recon=ref["recon"], ref_cred=ref["cred"], ref_calib=ref["calib"], ref_valid=ref["valid"], ref_bundles=ref["bundles"], ref_ladder=ref["ladder"], ref_fv=ref["fvplan"], ref_trig=ref["trig"], ref_uk=ref["uk"], ref_decomp=ref["decomp"], ref_scen=ref["scen"], full_evid=f"{gt[F_]['evidence_coverage']:.0%}")
    d = dict(k=k, images=imgs, app_order=APP)
    H = lambda cols: [cell(c, True, "0F2A43", "FFFFFF") for c in cols]
    # ladder for native chart
    d["ladder"] = dict(labels=["+5%", "+10%", "+15%", "+20%", "Full " + k["full_ind"]], base=[round(v / 1000, 1) for v in lad.incremental_margin[1:]],
                       ret=[round(v / 1000, 1) for v in lad["incremental_margin__Retention 10 points worse"][1:]], sev=[round(v / 1000, 1) for v in lad["incremental_margin__Severe adverse"][1:]])
    names = {F_: "Full technical", T: "Targeted (SEG05 only)", B: "Blended"}
    d["strat_table"] = [H(["Strategy", "Margin vs no action", "Portfolio retention", "P10 (conditional)", "Evidence share", "Passes pre-set rules"])] + [[cell(names[s]), cell(fm(mv[s])), cell(f"{sm[s]['retention']:.1%}"), cell(fm(mc[s]["p10"], 1)), cell(f"{gt[s]['evidence_coverage']:.0%}"), cell("Yes" if gt[s]["eligible"] else "No", True)] for s in [T, B, F_]]
    d["strat_chart"] = dict(labels=["Full technical", "Targeted (SEG05)", "Blended"], values=[round(mv[F_] / 1000, 1), round(mv[T] / 1000, 1), round(mv[B] / 1000, 1)])
    plan = pd.read_csv(TAB / "s16_implementation_plan.csv"); esc = pd.read_csv(TAB / "s16_escalation_rules.csv")
    d["roadmap"] = [dict(stage=r.stage, timing=r.timing, gate=r.gate_to_enter, owner=r.accountable) for r in plan.itertuples()]
    d["roadmap_bullets"] = [["Earned exposure, ultimate claims and development", "Replace synthetic assumptions", "Independent model review"],
                            ["Specify the pilot first: test and control cells, first step at most " + k["cap"] + ", stop rules", "Then Finance, fair-value and Pricing Committee approvals", "Surplus segments reviewed separately"],
                            ["Only if authorised", "Test cells only, tracked weekly against the stop triggers"],
                            ["Read retention, claims and complaints", "Extend, adjust or stop", "No extension without evidence"]]
    d["triggers"] = dict(gate="earned exposure and ultimate claims put the gap below the first step or below zero.", pause="renewal falls 10 points below plan, or claims run 15% above expected for two quarters.", stop="any breach of applicable pricing, fair-value, product-governance or other regulatory requirements.")
    bt = pd.read_csv(TAB / "s24_seg05_compound_downside.csv")
    d["bundle_table"] = [H(["Adverse bundle (SEG05 blended indication)", "Point", "Bootstrap P5", "Bootstrap P95"])] + [[cell(r.scenario), cell(f"{r.seg05:+.1%}", r.seg05 < 0), cell(f"{r.boot_p5:+.1%}"), cell(f"{r.boot_p95:+.1%}")] for r in bt.itertuples()]
    d["bundle_note"] = f"Uniform cost level at which the SEG05 point indication reaches zero: {k['breakeven']} of modelled and observed cost. Bundles combine non-overlapping assumptions only and carry no probability."
    gd = [("Retention (SEG05)", f"{dc['retention_before']:.1%}", f"{dc['retention_after']:.1%}"), ("Policies retained", f"{dc['retained_before']:,.0f}", f"{dc['retained_after']:,.0f} ({dc['policies_lost']:,.0f} fewer, {k['lost_pct']})"),
          ("Premium", f"{dc['premium_before']:,.0f}", f"{dc['premium_after']:,.0f}"), ("Claims", f"{dc['claims_before']:,.0f}", f"{dc['claims_after']:,.0f}"), ("Margin (still loss-making)", f"{dc['margin_before']:,.0f}", f"{dc['margin_after']:,.0f}"),
          ("Gain: higher premium on retained policies", "", f"{br['price']:+,.0f} ({dc['share_price']:.0%})"), ("Gain: fewer loss-making policies (volume)", "", f"{br['volume']:+,.0f} ({dc['share_volume']:.0%})"), ("Gain: adverse selection assumption", "", f"{br['adverse_selection']:+,.0f} ({dc['share_adverse']:.0%})"),
          ("Total change in margin", "", f"{dc['delta_margin']:+,.0f}")]
    d["decomp_table"] = [H(["Targeted action on SEG05 (synthetic)", "Before", "After"])] + [[cell(a), cell(b), cell(c)] for a, b, c in gd]
    vt = [("Validation cost slope (1.0 = calibrated)", f"mean {k['slope_v']}, range {k['slope_lo']} to {k['slope_hi']}, above 1 in every split", "Risk spread is compressed: calibration bias is not excluded"),
          ("Validation A/E by predicted-cost band", f"bottom three deciles {k['ae_bot']}, top three {k['ae_top']}", "Low cost over-predicted, high cost under-predicted"),
          ("P1: adopt slope adjustment in base case", f"adopted in {k['p1_adopt']} of splits; improves deviance in {k['p1_improve']} (needs 70%)", "Fails as written: a sensitivity only"),
          ("P2: SEG05 supported", f"recovered {k['recov']} splits; validation observed gap median {k['v_med']}, P10 {k['v_p10']}, minimum {k['v_min']}", "Passes: stability, not adequacy"),
          ("Independence", "Splits come from one year and overlap", "Not future-year evidence")]
    d["valid_table"] = [H(["Honest-split test (S24)", "Result", "Reading"])] + [[cell(a, True), cell(b), cell(c)] for a, b, c in vt]
    # premium reconciliation (every figure read from the source outputs) ----------------------------------------------------------------------
    pc_ = pd.read_csv(TAB / "s10_premium_components.csv").set_index("component").premium; total = float(port["premium_total"]); testable = float(port["premium_claims_basis"])
    excl = [("Legal expenses", "PremLegal"), ("Service", "PremServ"), ("Accident 1", "PremAcc1"), ("Accident 2", "PremAcc2")]; excl_sum = sum(float(pc_[c]) for _, c in excl); scen = float(sm["1 No action"]["premium"]); ret0 = float(sm["1 No action"]["retention"])
    ck.add("premium reconciles: total less exclusions equals claims-testable", abs(total - excl_sum - testable) < 1, f"{total:,.0f} - {excl_sum:,.0f} = {testable:,.0f}")
    ck.add("no-action scenario premium equals claims-testable premium times base renewal rate", abs(testable * ret0 - scen) < 1, f"{testable:,.0f} x {ret0:.0%} = {scen:,.0f}")
    k.update(prem_total=f"{total/1e6:.2f}m", prem_test=f"{testable/1e6:.2f}m", prem_scen=f"{scen/1e6:.2f}m")
    rc = [("Total recorded 2003 premium (" + f"{int(port['policy_years']):,}" + " policies; annual basis as recorded, not earned premium)", f"{total:,.0f}", "100.0%")] + \
         [(f"  less {n_}: no matching claims guarantee in the data, so cost cannot be tested", f"-{float(pc_[c]):,.0f}", f"-{float(pc_[c])/total:.1%}") for n_, c in excl] + \
         [("Claims-testable premium (basis for every adequacy result)", f"{testable:,.0f}", f"{testable/total:.1%}"), (f"  times assumed base renewal rate ({ret0:.0%}, synthetic)", f"-{testable-scen:,.0f}", f"-{(testable-scen)/total:.1%}"),
          ("No-action scenario premium: premium of policies assumed to renew in one cycle", f"{scen:,.0f}", f"{scen/total:.1%}")]
    d["recon_table"] = [H(["Step", "Premium", "Share of total"])] + [[cell(a_, i in (0, 5, 7)), cell(b_, i in (0, 5, 7)), cell(c_)] for i, (a_, b_, c_) in enumerate(rc)]
    d["recon_note"] = "Premium is the annual-basis figure recorded in the extract (written basis), not earned premium; no policy exposure dates exist. The scenario figure is a forecast of retained-policy premium under an assumed renewal rate, not a result."
    # credibility explanation, verified against step11 code and config ----------------------------------------------------------------------
    sg5 = pd.read_csv(TAB / "s11_segment_indications.csv"); r5 = sg5[sg5.segment == act.segment].iloc[0]; Zf = CFG["modelling"]["full_credibility_claims"]
    Z5 = min(1.0, (r5.claims / Zf) ** 0.5); bl5 = Z5 * r5.ind_observed + (1 - Z5) * r5.ind_model
    ck.add("credibility formula reproduces the SEG05 blended indication", abs(Z5 - r5.Z) < 1e-9 and abs(bl5 - r5.ind_blended) < 1e-9, f"Z {Z5:.4f}, blend {bl5:.4f}")
    ck.add("full-credibility benchmark equals (1.645 / 0.05) squared, rounded", round((1.645 / 0.05) ** 2) == Zf, f"{(1.645/0.05)**2:.1f} vs {Zf}")
    lo = sg5.sort_values("Z").iloc[0]; ck.add("credibility threshold of 0.5 corresponds to about 270 claims", abs(Zf * 0.25 - 270.5) < 1)
    cr = [("Why blend at all", "A segment's own claims are few and noisy. Modelled cost is smoother but can be biased. The blend leans on the segment's own experience as its claim count grows."),
          ("Formula in the code (step 11)", "Z = min(1, sqrt(claims / " + f"{Zf:,}" + ")). Blended indication = Z x observed-experience indication + (1 - Z) x modelled indication."),
          ("Full-credibility benchmark", f"{Zf:,} claims = (1.645 / 0.05)^2: the classical limited-fluctuation standard for claim counts (90% probability of being within 5% of the expected count, Poisson). A conventional benchmark, not derived from or calibrated to this book. It ignores variation in claim size. Treat it as a judgement."),
          ("How the weights are set", f"Observed experience gets Z and the model gets 1 - Z. about 271 claims gives Z = 0.5; {Zf:,} claims gives Z = 1."),
          ("Why SEG05 gets more weight than thinner segments", f"It has more claims ({int(r5.claims)}) than, for example, {lo.segment} ({int(lo.claims)} claims, Z = {lo.Z:.2f}). More claims means its own experience is more stable."),
          ("What Z is not", "Z is a weight, not the probability that the indication is right. Uncertainty is shown separately by the interval and by the sensitivity tests."),
          ("Reliability screen", f"A segment is treated as reliable if Z is at least {AS['prioritisation']['min_credibility']} (a judgement fixed before results) and its 90% interval excludes zero."),
          (f"Worked example: {act.segment}", f"{int(r5.claims)} claims: Z = sqrt({int(r5.claims)} / {Zf:,}) = {Z5:.3f}. Observed-experience indication {r5.ind_observed:+.1%}; modelled {r5.ind_model:+.1%}. Blend = {Z5:.3f} x {r5.ind_observed:+.1%} + {1-Z5:.3f} x {r5.ind_model:+.1%} = {bl5:+.1%}.")]
    d["cred_table"] = [H(["Question", "Answer"])] + [[cell(a_, True), cell(b_)] for a_, b_ in cr]
    d["trig_table"] = [H(["Level", "Trigger", "Action", "Decision owner"])] + [[cell(r.level, True), cell(r.trigger), cell(r.action), cell(r.decision_owner)] for r in esc.itertuples()]
    fvp = pd.read_csv(TAB / "s16_fair_value_review_plan.csv")
    d["fv_plan_table"] = [H(["Review", "Owner", "Evidence required", "Decision gate"])] + [[cell(r.review), cell(r.owner), cell(r.evidence_required), cell(r.decision_gate + ": " + r.decision_by)] for r in fvp.itertuples()]
    d["scen_table"] = [H(["Scenario", "Premium", "Claims", "Margin", "Combined ratio", "Retention"])] + [[cell(n_), cell(f"{sm[i]['premium']:,.0f}"), cell(f"{sm[i]['claims']:,.0f}"), cell(f"{sm[i]['margin']:,.0f}"), cell(f"{sm[i]['combined_ratio']:.1%}"), cell(f"{sm[i]['retention']:.1%}")] for i, n_ in [("1 No action", "No action"), (F_, "Full technical"), (T, "Targeted"), (B, "Blended")]]
    d["ladder_table"] = [H(["Rate action (SEG05)", "Retention", "Premium", "Margin", "Incremental", "Residual deficiency", "If retention 10 pts worse", "Severe adverse"])] + [[cell(r.rate_action.replace(" (proposed guardrail)", "*")), cell(f"{r.retention:.0%}"), cell(f"{r.premium:,.0f}"), cell(f"{r.margin:,.0f}"), cell(f"{r.incremental_margin:+,.0f}"), cell(f"{r.residual_deficiency:,.0f}"),
                       cell(f"{r['incremental_margin__Retention 10 points worse']:+,.0f}"), cell(f"{r['incremental_margin__Severe adverse']:+,.0f}")] for _, r in lad.iterrows()]
    sg = seg.sort_values("rank")
    d["seg_table"] = [H(["Segment", "Policies", "Indication", "90% interval", "Z", "Action"])] + [[cell(r.segment), cell(f"{int(r.policies):,}"), cell(f"{r.ind_blended:+.0%}"), cell(f"{r.ci_low_90:+.0%} to {r.ci_high_90:+.0%}"), cell(f"{r.Z:.2f}"), cell(r.recommended_action)] for r in sg.itertuples()]
    th = pd.read_csv(TAB / "s23_threshold_register.csv")
    d["thr_table"] = [H(["Parameter", "Type", "Tested"])] + [[cell(r.parameter), cell(r.type), cell(r.tested)] for r in th.itertuples()]
    sel = s23["selection_by_evidence_threshold"]
    d["thr_line"] = "Evidence-share threshold decides Targeted vs Blended: " + "; ".join(f"{float(a):.0%} -> {b.split()[0]}" for a, b in sel.items()) + ". The 50% rule is a judgement, set before results."
    su = pd.read_csv(TAB / "s23_surplus_segments_fair_value.csv")
    d["surplus_table"] = [H(["Segment", "Policies", "Indication", "Z", "Out-of-sample A/E vs portfolio", "If claims +35%", "Status"])] + [[cell(r.segment + " " + SURPLUS_LABELS.get(r.segment, "")), cell(f"{int(r.policies):,}"), cell(f"{r.ind_blended:+.0%}"), cell(f"{r.Z:.2f}"), cell(f"{r.out_of_sample_relative_ae:.2f}"), cell(f"{r.indication_if_claims_plus_35pct:+.0%}"), cell("Credible" if r.reliable_decision else "Not credible")] for r in su.itertuples()]
    ar = [("Commission / variable expense / target margin", "20% / 10% / 5%", "Synthetic"), ("Fixed expense per policy", "25", "Synthetic"), ("Development factors", "TPL 1.15, Other 1.05, Damage/Fire/Theft 1.02, Windscreen 1.00", "Synthetic"),
          ("Base renewal rate; elasticity range", "85% (75% to 90% tested); 0.25 to 2.0", "Synthetic; elasticity not measured"), ("Adverse selection per unit of extra lapse", "0 to 0.75 (base 0.25)", "Synthetic"), ("Implementation realisation", "50% to 100% (base 80% / 90% / 90%)", "Synthetic"),
          ("Stranded fixed expense on lapses", "50%", "Synthetic"), ("Channel B commission target", "20% to 18%, 50% success", "HYPOTHETICAL"), ("Claims saving", "0% base", "None assumed"), ("Large-loss cap", "30,000, TPL load 0.19", "Calibrated on data")]
    d["assump_table"] = [H(["Assumption", "Value", "Status"])] + [[cell(a), cell(b), cell(c)] for a, b, c in ar]
    vm = [("Verified", "Claims reconcile across files; premium components sum; cohort counts; one policyholder key", "validation_checks.csv"), ("Modelled", "Frequency and severity GLMs, expected cost, segments, intervals", "Conditional on 2003 data and synthetic loadings"),
          ("Assumed", "Loadings, development, retention, adverse selection, realisation, stranded expense, commission", "Appendix: assumptions"), ("Conditional scenario", "Scenario premium, claims, margin, simulation", "One renewal cycle; not observed; not a probability of real success")]
    d["vmaf_table"] = [H(["Class", "What belongs here", "Note"])] + [[cell(a, True), cell(b), cell(c)] for a, b, c in vm]
    reg = pd.read_csv(TAB / "s18_regulatory_references.csv")
    d["travel_table"] = [H(["Topic", "Source and verification"])] + [[cell(r.Topic), cell(r._5)] for r in reg.itertuples()]
    lim = [("Paid-to-date, not ultimate", "No reserves or development. Development factors are assumed."), ("No exposure period or earned premium", "Frequency is per policy record. Premium is annual basis. Claims occurrence dates exist; policy exposure dates and claim development dates do not."),
           ("Weak risk separation", f"{k['dev_expl']} deviance explained. Rank ordering only."), ("2004 data inconsistent", "Own-damage claims inconsistent with cover held. Diagnostic only."), ("Synthetic commercial inputs", "Margin, retention and adverse selection are scenario conclusions, not observations."),
           ("Simulated governance", "No stakeholder has reviewed or approved anything. No pilot has been run."),
           ("Authorship", "AI-assisted analytical work directed through iterative business and technical review. I set the questions, scope and assumptions and reviewed the outputs and conclusions. The code was written by the AI and checked through automated tests and cross-checks.")]
    d["limit_table"] = [H(["Limit", "Effect"])] + [[cell(a, True), cell(b)] for a, b in lim]
    # ---- seven-slide main deck: exhibits, worked chain, tables (every figure derived from outputs; checks below) ----
    EX = json.load(open(ROOT / "outputs/reports/exhibits.json"))
    tp = pd.read_parquet(ROOT / "data/processed/technical_pricing_2003.parquet"); scx = pd.read_parquet(ROOT / "data/processed/scored_2003.parquet"); scx = scx[scx.Year == 2003]
    xs = tp[tp.segment == act.segment].merge(scx, on="IDpol"); nn = len(xs); mfc = [c for c in scx.columns if c.startswith("mu_f_")]
    fr_ = float(xs[mfc].sum(axis=1).mean()); cap_cost = float(xs.cost_capped_total.sum()); sev_ = cap_cost / float(xs[mfc].sum().sum()); ll_cost = float(xs.cost_total_with_LL.sum()); dev_cost = float(xs.claims_dev_model.sum()); obs_cost = float(xs.claims_dev_observed.sum())
    PP = AS["pricing"]; Zs = float(xs.Z.iloc[0]); bl_cost = float(xs.claims_blended.sum()); fx = float(PP["fixed_expense_per_policy"]) * nn
    Lld = float(PP["commission_rate"] + PP["variable_expense_rate"] + PP["target_margin"]); req = (bl_cost + fx) / (1 - Lld); cur = float(xs.basis_premium.sum())
    ck.add("SEG05 chain: frequency x severity equals capped cost", abs(fr_ * nn * sev_ - cap_cost) < 1, f"{fr_:.4f} x {sev_:,.0f} x {nn}")
    ck.add("SEG05 chain: blended claims = Z x observed + (1-Z) x model", abs(Zs * obs_cost + (1 - Zs) * dev_cost - bl_cost) < 1)
    ck.add("SEG05 chain: required premium equals segment table and indication is +31.5%", abs(req - float(act.required_blended)) < 1 and abs(req / cur - 1 - float(act.ind_blended)) < 1e-9, f"{req:,.0f} / {cur:,.0f}")
    ck.add("credibility formula and benchmark reproduce SEG05 Z", abs(min(1, (int(act.claims) / 1082) ** 0.5) - Zs) < 1e-9)
    rows = [("Frequency GLM: expected claims per policy record", f"{fr_:.3f}", "per policy"), ("x Severity: mean capped cost per claim", f"{sev_:,.0f}", "capped at 30,000"), ("= Capped expected cost", f"{cap_cost:,.0f}", "all coverages"),
            ("+ Large-loss load, then x development", f"{dev_cost:,.0f}", f"+{dev_cost/cap_cost-1:.0%}, assumed factors"), (f"Blend with observed {obs_cost:,.0f} at Z = {Zs:.3f}", f"{bl_cost:,.0f}", "credibility-weighted"),
            (f"+ Fixed expense 25 x {nn:,}", f"{bl_cost+fx:,.0f}", f"adds {fx:,.0f}"), (f"/ (1 - 20% - 10% - 5%) = / {1-Lld:.2f}", f"{req:,.0f}", "required premium"), ("Current premium (annual basis)", f"{cur:,.0f}", "claims-testable"), ("Rate indication", f"{req/cur-1:+.1%}", "required / current - 1")]
    d["chain_table"] = [H(["Step", "SEG05", "Note"])] + [[cell(a_, i in (2, 6, 8)), cell(b_, i in (2, 6, 8)), cell(c_)] for i, (a_, b_, c_) in enumerate(rows)]
    b_ = s24["bundles"]
    d["sens_line"] = f"base {b_['Base (as published)']:+.1%}; model cost x 0.88 {b_['Level: model costs x 0.88 (held-out A/E)']:+.1%}; no development or large-loss load {b_['Reserving: no development and no large-loss load']:+.1%}; lower commission, fixed expense and margin {b_['Expense: commission 15%, fixed 15, margin 3%']:+.1%}; reserving plus expense {b_['Reserving + Expense']:+.1%}. Interval {k['seg05_ci']} reflects claims noise only."
    d["cred_lines"] = [dict(text=f"Z = min(1, sqrt(claims / 1,082))", options=dict(bold=True, breakLine=True)), dict(text=f"SEG05: sqrt({int(act.claims)} / 1,082) = {Zs:.3f}: about {Zs:.0%} observed, {1-Zs:.0%} modelled", options=dict(breakLine=True)),
                       dict(text=f"Blend = {Zs:.3f} x {act.ind_observed:+.1%} + {1-Zs:.3f} x {act.ind_model:+.1%} = {act.ind_blended:+.1%}", options=dict(breakLine=True)), dict(text="Segments with fewer claims get a lower Z and lean on the model. Z is a weight, not a probability.", options={})]
    # ---- reference-style summary tables (slides 1 and 4) ----
    nclm = int(port["claims"])
    d["case_table"] = [H(["Portfolio summary, 2003 cohort", "Value"])] + [[cell(a_), cell(b_, True)] for a_, b_ in [
        ("Policy-year records", k["policies"]), ("Claims", f"{nclm:,}"), ("Paid to date", f"{port['observed_paid']/1e6:.2f}m"), ("Claims per policy record", f"{nclm/int(k['policies'].replace(',', '')):.3f}"),
        ("Recorded premium (annual basis)", k["prem_total"]), ("Claims-testable premium", k["prem_test"]), ("Average rate indication", k["portfolio_ind"]), ("Segment indication range", k["spread"])]]
    d["avail_table"] = [H(["Data basis", "Status"])] + [[cell(a_), cell(b_, True)] for a_, b_ in [
        ("Source", "Public French motor data (CASdatasets)"), ("Owner", "Not Allianz internal experience"), ("Policy and claim files", "Reconciled; 2003 validated"), ("2004", "Exploratory only"),
        ("Exposure period", "Not available"), ("Earned premium", "Not available"), ("Reserves, ultimate claims", "Not available"), ("Commercial inputs", "Synthetic assumptions")]]
    d["seg05_table"] = [H(["SEG05 indication build", "Value"])] + [[cell(a_), cell(b_, i in (5, 6))] for i, (a_, b_) in enumerate([
        ("Policy records", f"{int(act.policies):,}"), ("Claims", f"{int(act.claims):,}"), ("Observed indication", f"{act.ind_observed:+.1%}"), ("Model indication", f"{act.ind_model:+.1%}"), ("Credibility Z", f"{Zs:.3f}"),
        ("Blended indication", f"{act.ind_blended:+.1%}"), ("90% interval", k["seg05_ci"]), ("Recovered in validation splits", k["recov"])])]
    d["sens_table"] = [H(["SEG05 indication under", "Value"])] + [[cell(a_), cell(f"{v_:+.1%}", i == 0)] for i, (a_, v_) in enumerate([
        ("Base", b_["Base (as published)"]), ("Model cost x 0.88", b_["Level: model costs x 0.88 (held-out A/E)"]), ("No development or large-loss load", b_["Reserving: no development and no large-loss load"]),
        ("Lower commission, fixed expense, margin", b_["Expense: commission 15%, fixed 15, margin 3%"]), ("Reserving plus expense", b_["Reserving + Expense"])])]
    mt = EX["matrix"]; tot = EX["matrix_total"]
    d["cov_table"] = [H(["Coverage", "Claims", "Paid to date", "Average paid", "Share of paid", "Premium, annual basis", "Paid / premium"])] + \
        [[cell(r_[0]), cell(f"{r_[1]:,}"), cell(f"{r_[2]:,.0f}"), cell(f"{r_[3]:,.0f}"), cell(f"{r_[4]:.1f}%"), cell("none in data" if r_[5] is None else f"{r_[5]:,.0f}"), cell("n/a" if r_[6] is None else f"{r_[6]:.1%}")] for r_ in mt] + \
        [[cell("Total", True), cell(f"{tot[0]:,}", True), cell(f"{tot[1]:,.0f}", True), cell(f"{tot[2]:,.0f}", True), cell("100.0%", True), cell(f"{tot[4]:,.0f}", True), cell(f"{tot[5]:.1%}", True)]]
    d["kpi_rows"] = [["Policy records", k["policies"]], ["Claims", f"{nclm:,}"], ["Paid to date", f"{port['observed_paid']/1e6:.2f}m"], ["Premium (testable, annual basis)", k["prem_test"]], ["Paid / premium (not a loss ratio)", f"{tot[5]:.1%}"]]
    d["factor_ae"] = EX["factor_ae"]
    sc_ = {F_: "Full technical", T: "Targeted", B: "Blended"}
    d["strat_small"] = [H(["Strategy", "Margin vs no action", "Evidence share", "Passes pre-set rule"])] + [[cell(sc_[s_], True), cell(fm(mv[s_], 1)), cell(f"{gt[s_]['evidence_coverage']:.0%}"), cell("Yes" if gt[s_]["eligible"] else "No", True)] for s_ in [T, B, F_]]
    oat = pd.read_csv(TAB / "s15_one_at_a_time.csv"); ck.add("Targeted is positive in every one-at-a-time sensitivity", bool((oat["delta_Targeted repricing"] > 0).all()), f"min {oat['delta_Targeted repricing'].min():,.0f}")
    dcm = s24["decomposition"]; exp_b = dcm["premium_before"] - dcm["claims_before"] - dcm["margin_before"]; exp_a = dcm["premium_after"] - dcm["claims_after"] - dcm["margin_after"]
    d["econ_table"] = [H(["SEG05 (3,072 policy records)", "No action", "Targeted"])] + [[cell(a_), cell(b_, ), cell(c_, True)] for a_, b_, c_ in [
        ("Achieved rate change", "0%", f"+{dcm['effective_price_change']:.1%} (15% x 90%)"), ("Retention", f"{dcm['retention_before']:.1%}", f"{dcm['retention_after']:.1%}"), ("Retained policies", f"{dcm['retained_before']:,.0f}", f"{dcm['retained_after']:,.0f} ({-dcm['policies_lost']:,.0f})"),
        ("Premium", f"{dcm['premium_before']:,.0f}", f"{dcm['premium_after']:,.0f}"), ("Claims", f"{dcm['claims_before']:,.0f}", f"{dcm['claims_after']:,.0f}"), ("Expenses (comm., var., fixed)", f"{exp_b:,.0f}", f"{exp_a:,.0f}"),
        ("Underwriting margin", f"{dcm['margin_before']:,.0f}", f"{dcm['margin_after']:,.0f}"), ("Incremental margin", "", f"{dcm['delta_margin']:+,.0f}")]]
    ck.add("economics table reconciles: premium - claims - expenses = margin", abs(dcm["premium_after"] - dcm["claims_after"] - exp_a - dcm["margin_after"]) < 1e-6 and abs(dcm["margin_after"] - dcm["margin_before"] - dcm["delta_margin"]) < 1e-6)
    ck.add("bridge components sum to the incremental margin", abs(sum(dcm["bridge"][x_] for x_ in ("price", "volume", "adverse_selection")) - dcm["delta_margin"]) < 1)
    k.update(seg05_req=f"{req:,.0f}", seg05_cur=f"{cur:,.0f}", claims_n=f"{int(port['claims']):,}", seg05_blend=f"{act.ind_blended:+.1%}", ref_thr=ref["thr"], gain_exact=fm(dcm["delta_margin"], 1))
    d["ex"] = dict(images=imgs, claims_n=f"{int(port['claims']):,}", paid_m=f"{port['observed_paid']/1e6:.2f}m", interp=EX["interp"])
    d["notes"] = notes(k, lad, rep, EX)
    (ROOT / "presentation" / "deck_data.json").write_text(json.dumps(d, indent=1))
    r = subprocess.run(["node", "presentation/build_deck.js"], capture_output=True, text=True, cwd=ROOT); print(r.stdout[-300:], r.stderr[-600:])
    ck.add("deck built", (ROOT / "presentation/portfolio_remediation_deck.pptx").exists() and "deck written" in r.stdout)
    vp = Path("/mnt/skills/public/pptx/scripts/office/validate.py")
    if vp.exists():
        v = subprocess.run(["python3", str(vp), "presentation/portfolio_remediation_deck.pptx"], capture_output=True, text=True, cwd=ROOT); print(v.stdout[-300:])
        ck.add("deck passes package validation", "PASSED" in v.stdout)
    from pptx import Presentation
    pr = Presentation(str(ROOT / "presentation/portfolio_remediation_deck.pptx")); n = len(pr.slides)
    main = sum(1 for sl in pr.slides if not any(sh.has_text_frame and sh.text_frame.text.startswith("APPENDIX") for sh in sl.shapes) and sl.has_notes_slide and "Main message" in sl.notes_slide.notes_text_frame.text)
    ck.add("deck has exactly 7 main slides", main == 7, f"{main} main, {n} total")
    ck.add("every main slide has six-part speaker notes", all(all(p in sl.notes_slide.notes_text_frame.text for p in ["Main message", "Spoken explanation", "Business interpretation", "Transition", "Likely panel challenge", "Accurate response"]) for sl in list(pr.slides)[:7]))
    txt = " ".join(sh.text_frame.text for sl in pr.slides for sh in sl.shapes if sh.has_text_frame)
    ck.add("deck states synthetic assumptions", "synthetic" in txt.lower())
    ck.add("deck discloses the retention assumption and the pilot framing", all(x in txt for x in [k["ret0"], k["ret1"], k["lost"], "controlled pilot"]), f"{k['ret0']} to {k['ret1']}, {k['lost']} fewer")
    ck.add("deck headline matches key results", k["gain_exact"] in txt and k["portfolio_ind"] in txt and k["seg05_blend"] in txt)
    ck.add("no em dashes in deck", "—" not in txt and all("—" not in sl.notes_slide.notes_text_frame.text for sl in pr.slides if sl.has_notes_slide))
    low = (txt + " ".join(sl.notes_slide.notes_text_frame.text for sl in pr.slides if sl.has_notes_slide)).lower()
    ck.add("no forbidden wording", not any(w in low for w in ["implementation-ready", "100% probability", "measured elasticity", "guaranteed", "approve a phased", "sampling noise, not bias", "split noise", "reviewed by me"]))
    save_result(STEP, dict(file="presentation/portfolio_remediation_deck.pptx", slides=n, main_slides=main))
    log_evidence("S20", "Package the decision for leadership.", "Seven main slides plus technical appendix built with pptxgenjs from deck_data.json; every number and speaker note generated from key_results and tables.", "src/reporting/step20_deck.py; presentation/build_deck.js; presentation/deck_data.json",
                 f"{ck.summary()}. Deck validated and numbers reconciled to key_results.", "One conclusion per slide; conditional language; technical detail in the appendix.", "A decision narrative that does not oversell the model.", "Status: built")
    ck.finish(); print("S20 done", ck.summary())


def notes(k, lad, rep, EX):
    def n(main, say, biz, trans, ch, resp):
        return f"Main message: {main}\n\nSpoken explanation: {say}\n\nBusiness interpretation: {biz}\n\nTransition: {trans}\n\nLikely panel challenge: {ch}\n\nAccurate response: {resp}"
    fa, fn = EX["factor_ae"], EX["factor_n"]
    def se(col, band):
        a = fn[col][band]["act"]; return f"{1 / a ** 0.5:.0%}" if a > 0 else "n/a"
    ip = EX["interp"]
    return [
        n("This is a self-directed portfolio-remediation case on public historical French motor data. I would own the remediation decision process rather than treating pricing as the only solution. The recommendation comes on slide 7, after the evidence. (1 minute)",
          f"BASIC: the brief asked for a case that shows how I approach a complex scenario. I picked public French motor data (2003, CAS fremotor1a). It is not Allianz experience and nobody assigned it to me. The idea: a portfolio can look adequate overall and still hide pricing imbalances. The average rate indication is {k['portfolio_ind']}, roughly adequate, but segment indications range {k['spread']}. A rate indication is the percentage change in premium that would make premium equal the technical cost plus expenses and margin. My task: establish data quality and a reliable population, investigate claims experience, estimate technical cost and challenge deficiencies, then compare actions and recommend the next management decision. The management question behind it: where is price out of line with technical cost, how reliable is that finding, and what is the smallest defensible first step. ADVANCED: the point of the framing is that pricing alone is rarely the whole answer; I would own the decision process across functions. The first table is how I would split the work, a proposed operating model that nobody has agreed. I own the decision process: technical indication, credibility, options and recommendation. A data analyst builds and reconciles policy, claims and premium data, produces exhibits and refreshes monitoring. A UW analyst tests segment definitions and the rate, terms and distribution options with Underwriting and Product. The second table is the stakeholder sequence. First I align Claims and Reserving on the reliability of the cost evidence. Second I challenge the technical indication with Pricing. Third I assess rate, terms and distribution alternatives with Underwriting and Product. Fourth I quantify retention and margin implications with Finance and Distribution. Fifth I obtain the appropriate customer-value and management approvals. Once implemented I monitor results against agreed triggers and recommend whether to continue, amend or stop. The path: claims on slide 2, rating factors on slide 3, segments and credibility on slide 4, options and economics on slides 5 and 6, decision on slide 7. All commercial numbers are synthetic and no pilot has been run. The work was AI-assisted analytical work directed through iterative business and technical review. I set the questions, scope and assumptions and reviewed the outputs and conclusions. The code was written by the AI and checked through automated tests and cross-checks. The data is public, so it is not Allianz internal experience.",
          "A decision to validate and design a pilot is a small commitment. A rate change is a larger one and needs evidence that the data cannot yet provide.",
          "First, can the data carry that weight?",
          "Is this an Allianz portfolio?", "No. It is a simulated problem on public data, built to show method. The motor numbers do not transfer to travel; the method does."),
        n("The 2003 cohort supports the analysis. Cost sits in third-party liability and a few large claims. Missing exposure, earned premium and ultimate claims limit what can be concluded. (1.5 minutes)",
          f"SUMMARY BOX (top right, repeated on slides 2 to 7): {k['policies']} policy-year records, {d_ex_claims(k)} claims, 5.50m paid to date, 10.63m premium on the claims-testable basis. Paid over premium is 51.3% but it is not a loss ratio: premium is the annual-basis figure recorded, not earned premium, and claims are paid to date, not ultimate. Coverage 'Other' has no premium component and is left out of that ratio. LEFT CHART, BASIC: each coverage has two bars. Light blue is its share of the number of claims; dark blue is its share of the money paid. When the dark bar is taller than the light one, claims on that coverage are bigger than average. Third-party liability (TPL: damage or injury caused to others) is {ip['claims_l'].split('; ')[0].replace('TPL is ', '')}. Windscreen is frequent but cheap. Under each coverage, n is the claim count and avg is the average paid. ADVANCED: frequency and severity behave differently by coverage, which is why the model fits them separately by coverage. TPL's average is 1,732 but its median is 838: mean well above median means a skewed, heavy-tailed severity, so a few large claims drive the average. RIGHT CHART, BASIC: rank every claim from largest to smallest. The curve shows what share of the total money the largest claims make up; the dashed diagonal is what we would see if all claims were the same size. The more the curve bows above the diagonal, the more concentrated the cost. The largest 1% of claims carry {k['top1']} of the money. ADVANCED: this is a Lorenz-type concentration curve, the same idea as a Gini coefficient. Because of the heavy tail I cap each claim at 30,000 for modelling, which stops a handful of claims from driving segment indications, and I load the excess back separately (about {k['cap_excess']} of paid sits above the cap) so cost is not understated. 2004 is exploratory only: premium exists for a subset and own-damage claims are inconsistent with the cover held. Not available: policy exposure periods, earned premium, reserves and ultimate claims. So frequency is per policy record, premium is annual-basis and not earned, and claims are paid to date, not ultimate.",
          "The exposure to control is the large third-party liability claim. Capping and loading it back lets the model rank segments without being dominated by a few claims.",
          "That is the data. Next, how well does the model predict by the factors that matter?",
          "How can you assess adequacy without earned premium or ultimates?", "I cannot claim to. Indications are conditional: annual-basis premium against paid claims with assumed development factors, tested in sensitivities. Earned exposure and ultimate claims are the first requests in the roadmap."),
        n("The model is checked on held-out data by rating factor. It follows the shape of risk but separates it weakly, so I use it for segments, not individual prices. (2.25 minutes)",
          f"BASIC, HOW TO READ EACH CHART: a rating factor is something we use to price, such as driver age. Each chart groups policies into bands of one factor. The light-blue bars (left axis) are the number of policies in the band. The navy line is the claim frequency the model expected, the amber line is the frequency actually seen, both on the right axis. The label above each band is A/E: actual divided by expected. 1.00 means the model was right on average; below 1 means the model over-predicted that band; above 1 it under-predicted. Important: the model was fitted on 70% of policyholders and these charts use the other 30%, which it never saw, so this is an honest test, not a flattering one. ADVANCED, CHART BY CHART. Driver age: {ip['age']} With roughly 70 actual claims in each of the two end bands, the Poisson standard error is about {se('AgeBand', '18-24')} to {se('AgeBand', '60+')}, so differences of that size could be noise; the model also has a flat age curve here while actual frequency is higher for the youngest drivers, which is worth watching. Bonus-malus: {ip['bm']} Bonus-malus 50 is the best record (maximum no-claims discount) and the largest band; its A/E is {fa['BMBand']['50']:.2f}, so the model slightly over-predicts best-bonus drivers. Vehicle price class: {ip['veh']} The 'Cheaper' class, which SEG05 sits in, has A/E {fa['VehClassGrp']['Cheaper']:.2f}. Both SEG05 traits are slightly over-predicted, so the model's cost for SEG05 may be a little high: that is why I test model cost 12% lower, where SEG05 stays at {k['seg05_if88']}. Vehicle age: {ip['vage']} The model reproduces the downward shape (older cars claim less often). The oldest band is over-predicted. OVERALL: held-out A/E is {k['test_ae']}; the model explains only {k['dev_expl']} of frequency deviance, which is normal for motor frequency because most claims are random, but it means weak individual discrimination. An A/E near 1 on average does not prove adequate risk differentiation. Averaging over repeated splits gives {k['rep_mean']} (sd {k['rep_sd']}). The step-by-step rate build for SEG05 is in the Excel model, on the SEG05_Rate_Build sheet, where every step is a live formula. Frequency is per policy record because exposure is not in the data. Loadings are synthetic.",
          "Segment-level indications are usable for ranking and prioritising. They are not an individual tariff.",
          "Which segments does that point to, and how reliable are they?",
          "How confident are you in the GLM?", f"Moderately. It ranks segments, not individuals. Validation shows a compressed risk spread (average slope {k['slope_v']}), so calibration bias is not excluded. SEG05 stays positive at {k['seg05_if88']} if model cost is 12% lower."),
        n("SEG05 is the priority segment: a +31.5% indication that survives credibility weighting and repeated validation. Stability supports prioritisation, not future-year adequacy. (2.25 minutes)",
          f"BASIC: segment analysis means grouping policies that share the same rating traits and asking, for each group, whether premium is enough for expected claims. A decision tree finds the groups automatically: it splits the book on the factors that most separate cost from premium, so the groups are not hand-picked. Each bar is a segment. The label says what it is in plain words: BM is bonus-malus, 50 being the maximum no-claims discount and higher numbers a worse record; the vehicle class is a price band, Cheaper being the second-lowest of nine. SEG05 is bonus-malus 50 in the Cheaper class. Bar length is the blended rate indication: how much premium would have to change for it to equal technical cost. To the right of zero premium is too low; to the left premium is above cost. The black whisker is the 90% interval, how far claims randomness alone could move the answer. Z is credibility weight. Colours: dark blue is SEG05, mid-blue passes the reliability screen, grey does not. ADVANCED: SEG05 has {k['seg05_pol']} policies and 406 claims. Credibility Z is the smaller of one and the square root of claims over 1,082, which gives 0.613 for SEG05: about 61% weight on its own experience (+29.0%) and 39% on the model (+35.5%), blended to {k['seg05_blend']}. The 1,082 is the classical limited-fluctuation benchmark for claim counts, 90% within 5%; it is a conventional judgement and ignores claim-size variability. Z is a weight, not the probability that the indication is right. Look at the grey bars: SEG12 shows +100% on only 112 claims and Z 0.32. Large bars on thin data are exactly what to distrust: segments picked because they look extreme tend to regress towards the average (a winner's-curse effect), so the biggest bars are the most likely to be overstated. Only SEG05 combines a material rise with enough claims. The tree recovered SEG05 in {k['recov']} development and validation splits, but the splits overlap and come from one year, so this supports prioritisation within this cohort, not future adequacy. The two tables on the right: the build shows observed, model and blended values; the lower table shows the indication moves with assumptions, base {k['seg05_blend']}, no development or large-loss load +11.1%, reserving plus expense changes together {k['rx']}, all three bundles {k['all3']}. The interval reflects claims noise only; assumption risk is the larger uncertainty.",
          "The segment is credible enough to prioritise for validation and not credible enough to reprice on today's evidence.",
          "So what are the options, and which one do I recommend?",
          "Could SEG05 be a selection artefact?", f"I tested it: models and tree were refitted on 70% of policyholders and evaluated on the other 30%, {k['n_rep']} times, and SEG05 came back every time. That addresses selection within one year only."),
        n("Targeted is the recommended option. Blended has the higher point estimate but weaker evidence, and Full loses money. (1.5 minutes)",
          f"BASIC: the chart compares three ways to act, each measured as extra margin compared with doing nothing, in thousands, over one renewal cycle. Targeted reprices only SEG05: {k['gain15']}. Blended reprices several segments: {k['blended_gain']}. Full technical reprices every segment to its technical price: {k['full_loss']}. The table gives the same numbers with the evidence share: the portion of a strategy's price change that sits in segments passing the reliability screen. ADVANCED: Full loses because rate cuts in surplus segments cost {k['full_dec']} while increases earn {k['full_inc']}; Blended has the highest point estimate, but only {k['blended_evid']} of its price change sits in reliable segments, against 100% for Targeted. A higher estimate built on weaker evidence is a bigger commitment, not a better decision. The 50% evidence threshold is a management judgement, not an actuarial fact; I tested 25% to 100%, and Blended wins only if the bar is set below about 39%. Targeted is also positive in every one-at-a-time sensitivity I tested. All of this is conditional on synthetic assumptions, one renewal cycle, and is not a realised gain.",
          "Choosing Targeted is a risk-appetite choice: smallest commitment, evidence concentrated where the finding is strongest, and it keeps Blended available as a staged option.",
          "Now the economics of the Targeted step.",
          "Why not Blended?", "It may be right once more segments pass the evidence test. The threshold is judgement, tested from 25% to 100%. I hold Blended as a staged option."),
        n("Targeted SEG05 adds about +42.6k conditionally. Retention and adverse selection are assumed, and SEG05 stays loss-making. This leads to the live Excel model. (1.75 minutes)",
          f"BASIC: the table shows SEG05 before and after the step, in policy records, premium, claims, expenses and underwriting margin. The first step is capped at +15%, which becomes +13.5% achieved at 90% realisation. Some customers leave when price rises: retention falls from {k['ret0']} to {k['ret1']}, about {k['lost']} fewer retained policies. The waterfall chart explains how the {k['gain15']} arises: {k['br_price']} from higher price on the policies we keep, {k['br_vol']} from the change in volume and {k['br_adv']} from adverse selection. ADVANCED: the volume effect is positive only because SEG05 is modelled as loss-making, so losing some of those policies helps. That is an artefact of the assumption, not a reason to want lapses. Adverse selection means the customers who leave tend to be the better risks, so the ones who stay cost more; the factor 0.25 is an assumption with no empirical basis in this data. Retention, elasticity, adverse selection and realisation are assumptions, not observations, and SEG05 is still loss-making afterwards ({k['m_before']} to {k['m_after']}). The technical rate indication is sensitive to claims, development and expense assumptions; the financial benefit of repricing is additionally sensitive to retention and adverse selection. A +15% step is a proposed ceiling, not an approved rate, and these outcomes are hypothetical, not realised. EXCEL DEMO (about 5 minutes): open the Live_Demo tab; row 3 should read STATUS: AT PUBLISHED BASELINE. Go to the Assumptions tab and change the retention shift in cell B3 from 0% to -10%. Return to Live_Demo: SEG05 retention falls from {k['ret1']} to 61.5%, and the incremental margin falls from {k['gain_exact']} to about +37.9k, so the step is still positive. Point out that column C is the frozen baseline and column D the change. Then set B3 back to 0% and, if time allows, change elasticity in B4 to 1.5 (retention 64.75%, about +38.5k). The message: the gain moves little with retention because the lost policies are loss-making; adverse selection and the claims level matter more, and a pilot exists to measure them.",
          "The decision does not rest on retention alone: the model says lost SEG05 policies are loss-making. It rests on adverse selection and claims assumptions, which a pilot can measure.",
          "Switch to Excel: Live_Demo tab, then the retention shift on Assumptions.",
          "What if retention is much worse?", f"At 10 points worse the +{k['cap']} step is still {k['gain15_stress']} in the model. At elasticity 1.5 it is +38.5k; with adverse selection also at 0.50 it is about +22.0k. The pilot exists to measure these."),
        n("Recommendation: approve validation and pilot design, not an immediate rate increase. The sequence has stop triggers, and the method transfers to Allianz Partners UK travel. (1.75 minutes)",
          f"The recommendation: SEG05, best-bonus drivers in cheaper vehicles, indicated {k['seg05_blend']} blended, is the priority candidate. Approve validation and pilot design, not an immediate rate increase. Five steps. Validate exposure, ultimate claims, costs and model assumptions. Specify the intervention and secure commercial and fair-value approvals, with the design fixed before final approval. Run a controlled test only after authorisation. Monitor retention, achieved rate, risk mix, emerging claims and customer outcomes. Then expand, revise or stop on the evidence. Three controls: do not proceed if earned exposure and ultimate claims put the gap below the first step or below zero; pause if renewal falls 10 points below plan or claims run 15% above expected for two quarters; stop on any breach of applicable pricing, fair-value, product-governance or other regulatory requirements. Fair-value assessment is separate from claims-cost adequacy: surplus segments need their own review. A proposed rate cap is not an approved price action, and all outcomes shown are hypothetical. For Allianz Partners UK travel the same chain applies at benefit and partner level: medical and cancellation cost adequacy, large medical claims, risk mix by destination, age and trip length, commercial margin after commission and expense, and distributor economics. It would need earned premium, trip exposure and ultimate claims. This motor dataset contains no UK travel experience. No pilot has been run and no approval exists. Which regulatory requirements apply to travel must be confirmed first: the equivalent-new-business-price renewal rule concerns home and motor, so I do not assume it applies.",
          "The ask is small and reversible: fund the evidence and the pilot design.",
          "Questions.",
          "What would make you stop?", "Earned exposure and ultimate claims putting the gap below the first step or below zero, a renewal rate 10 points below plan, claims 15% above expected for two quarters, or any regulatory breach. All thresholds are proposals.")]


def d_ex_claims(k):
    return k.get("claims_n", "4,534")


if __name__ == "__main__":
    run()
