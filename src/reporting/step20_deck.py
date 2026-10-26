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
    # ---- thirteen-slide deck: exhibits, worked chain, tables (every figure derived from outputs; checks below) ----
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
    sv_ = [b_["Base (as published)"], b_["Level: model costs x 0.88 (held-out A/E)"], b_["Reserving: no development and no large-loss load"], b_["Expense: commission 15%, fixed 15, margin 3%"], b_["Reserving + Expense"]]
    k.update(seg05_obs=f"{act.ind_observed:+.1%}", seg05_mod=f"{act.ind_model:+.1%}", seg05_z=f"{Zs:.3f}", seg05_88pt=f"{b_['Level: model costs x 0.88 (held-out A/E)']:+.1%}", seg05_lo=f"{min(sv_):+.0%}", seg05_hi=f"{max(sv_):+.0%}")
    k.update(seg05_req=f"{req:,.0f}", seg05_cur=f"{cur:,.0f}", claims_n=f"{int(port['claims']):,}", seg05_blend=f"{act.ind_blended:+.1%}", ref_thr=ref["thr"], gain_exact=fm(dcm["delta_margin"], 1))
    d["ex"] = dict(images=imgs, claims_n=f"{int(port['claims']):,}", paid_m=f"{port['observed_paid']/1e6:.2f}m", interp=EX["interp"])
    k.update(unm_n=f"{s4['unmatched_2004_n']:,}", unm_claims_pct=f"{s4['unmatched_2004_claim_share_pct']:.0f}%")
    from src.reporting.deck_notes import build_notes
    d["notes"] = build_notes(k, R, EX)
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
    ck.add("deck has exactly 13 main slides", main == 13, f"{main} main, {n} total")
    ck.add("every main slide has six-part speaker notes", all(all(p in sl.notes_slide.notes_text_frame.text for p in ["Main message", "Spoken explanation", "Simple reasons (low-hanging fruit)", "Link to the remediation role", "Business interpretation", "Transition", "Likely panel challenge", "Accurate response"]) for sl in list(pr.slides)[:13]))
    txt = " ".join(sh.text_frame.text for sl in pr.slides for sh in sl.shapes if sh.has_text_frame)
    ck.add("deck states synthetic assumptions", "synthetic" in txt.lower())
    ck.add("deck discloses the retention assumption and the pilot framing", all(x in txt for x in [k["ret0"], k["ret1"], k["lost"], "controlled pilot"]), f"{k['ret0']} to {k['ret1']}, {k['lost']} fewer")
    ck.add("deck headline matches key results", k["gain_exact"] in txt and k["portfolio_ind"] in txt and k["seg05_blend"] in txt)
    ck.add("no em dashes in deck", "—" not in txt and all("—" not in sl.notes_slide.notes_text_frame.text for sl in pr.slides if sl.has_notes_slide))
    low = (txt + " ".join(sl.notes_slide.notes_text_frame.text for sl in pr.slides if sl.has_notes_slide)).lower()
    ck.add("no forbidden wording", not any(w in low for w in ["implementation-ready", "100% probability", "measured elasticity", "guaranteed", "approve a phased", "sampling noise, not bias", "split noise", "reviewed by me"]))
    save_result(STEP, dict(file="presentation/portfolio_remediation_deck.pptx", slides=n, main_slides=main))
    log_evidence("S20", "Package the decision for leadership.", "Thirteen slides (appendix moved to docs) built with pptxgenjs from deck_data.json; every number and speaker note generated from key_results and tables.", "src/reporting/step20_deck.py; presentation/build_deck.js; presentation/deck_data.json",
                 f"{ck.summary()}. Deck validated and numbers reconciled to key_results.", "One conclusion per slide; conditional language; technical detail in the appendix.", "A decision narrative that does not oversell the model.", "Status: built")
    ck.finish(); print("S20 done", ck.summary())


if __name__ == "__main__":
    run()
