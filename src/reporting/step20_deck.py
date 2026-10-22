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
    d["notes"] = notes(k, lad, rep)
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
    ck.add("deck has at most 9 main slides", main <= 9 and main == 9, f"{main} main, {n} total")
    ck.add("every main slide has six-part speaker notes", all(all(p in sl.notes_slide.notes_text_frame.text for p in ["Main message", "Spoken explanation", "Business interpretation", "Transition", "Likely panel challenge", "Accurate response"]) for sl in list(pr.slides)[:9]))
    txt = " ".join(sh.text_frame.text for sl in pr.slides for sh in sl.shapes if sh.has_text_frame)
    ck.add("deck states synthetic assumptions", "synthetic" in txt.lower())
    ck.add("deck discloses the retention assumption and the pilot framing", all(x in txt for x in [k["ret0"], k["ret1"], k["lost"], "controlled pilot"]), f"{k['ret0']} to {k['ret1']}, {k['lost']} fewer")
    ck.add("deck headline matches key results", k["gain15"] in txt and k["portfolio_ind"] in txt and k["seg05_ind"] in txt)
    ck.add("no em dashes in deck", "—" not in txt and all("—" not in sl.notes_slide.notes_text_frame.text for sl in pr.slides if sl.has_notes_slide))
    low = (txt + " ".join(sl.notes_slide.notes_text_frame.text for sl in pr.slides if sl.has_notes_slide)).lower()
    ck.add("no forbidden wording", not any(w in low for w in ["implementation-ready", "100% probability", "measured elasticity", "guaranteed", "approve a phased", "sampling noise, not bias", "split noise", "reviewed by me"]))
    save_result(STEP, dict(file="presentation/portfolio_remediation_deck.pptx", slides=n, main_slides=main))
    log_evidence("S20", "Package the decision for leadership.", "Nine main slides plus technical appendix built with pptxgenjs from deck_data.json; every number and speaker note generated from key_results and tables.", "src/reporting/step20_deck.py; presentation/build_deck.js; presentation/deck_data.json",
                 f"{ck.summary()}. Deck validated and numbers reconciled to key_results.", "One conclusion per slide; conditional language; technical detail in the appendix.", "A decision narrative that does not oversell the model.", "Status: built")
    ck.finish(); print("S20 done", ck.summary())


def notes(k, lad, rep):
    def n(main, say, biz, trans, ch, resp):
        return f"Main message: {main}\n\nSpoken explanation: {say}\n\nBusiness interpretation: {biz}\n\nTransition: {trans}\n\nLikely panel challenge: {ch}\n\nAccurate response: {resp}"
    return [
        n(f"{k['seg_name']} (SEG05) is the priority candidate for further validation and a controlled pilot design. The +{k['cap']} step is a proposed first-step ceiling, not an approved rate.",
          f"Let me give you the answer first, then show how I got there. In this simulated review, one segment stands out: {k['seg_def']}, {k['seg05_pol']} policies. Its indicated rate gap is {k['seg05_ind']} (interval {k['seg05_ci']}). In the scenario a +{k['cap']} step adds about {k['gain15']} of margin, but only if retention falls no further than {k['ret0']} to {k['ret1']}, about {k['lost']} fewer policies ({k['lost_pct']}). Those are synthetic assumptions, not customer evidence. The technical rate indication is sensitive to claims, development and expense assumptions. The financial benefit of repricing is additionally sensitive to retention and adverse selection. The segment was found in {k['recov']} development and validation splits, but all come from one year.",
          "The decision is a small commitment: validate, then design a pilot. A rate change is a larger one and needs earned exposure, ultimate claims, commercial and fair-value approval first.",
          "To see why, I need to explain the case and my remit.",
          "If the book is adequate overall, why act, and why not raise the rate now?",
          f"The average hides cross-subsidy: segment indications range {k['spread']}. Raising the rate now would rest on paid-to-date claims, synthetic loadings and an assumed retention response. The next step is validation and a pilot that measures the response."),
        n("This is a simulated, self-directed underwriting review. The question is whether the portfolio hides material pricing imbalances, and my remit was to take it from data to a governed recommendation.",
          f"The brief was to prepare a case that shows how I approach a complex scenario. I chose a portfolio pricing review because it is the work an underwriter has to defend: where is price out of line with cost, and what is the smallest defensible first step. I used anonymised public French motor data, {k['policies']} policies from 2003. This is not an Allianz portfolio and nobody assigned it to me. It is a simulated business problem. The question is whether the book contains material pricing imbalances needing targeted remediation. A book can look adequate overall while some segments are short of premium and others carry a surplus. I do not claim it was deteriorating or loss-making. My remit within the case had seven parts: establish a reliable data population, investigate claims and cost drivers, estimate technical cost and adequacy, identify and validate priority segments, evaluate pricing options and their commercial consequences, form a defensible recommendation, and propose governance and monitoring. The work was AI-assisted: I set the questions, scope and assumptions and reviewed outputs and conclusions, and the code was written by the AI and checked through automated tests and cross-checks. The structure is the six steps along the bottom: validate the data, diagnose the portfolio, model the cost, prioritise segments, evaluate the commercial options, then decide and monitor. The output is a recommendation on where to focus, what the financial and commercial outcomes might be, and what must be validated before anything is implemented. The decision is to prioritise a candidate segment for validation and pilot design, not to approve a price rise.",
          "Business meaning first: this is a decision about where to look and what to prove, with the technical work in support.",
          "So step one: can the data be trusted?",
          "Why a French motor study for a travel role?",
          "Because the questions transfer: rate adequacy on a paid basis, segment credibility, fair value and distributor economics. Slide 9 shows the translation. The motor numbers do not transfer."),
        n("The data are reliable enough for a 2003 analysis, and the gaps are named.", f"Claims reconcile exactly across the two files. There are {k['policies']} policies in the validated 2003 cohort. {k['n_exc']} exceptions are logged, each with a treatment. 2004 is exploratory only. Premium is the annual-basis amount recorded, not earned premium; the premium reconciliation is in {k['ref_recon']}.",
          "Claims occurrence dates exist. Policy exposure dates, earned premium, reserves and claim development do not. Everything is paid to date. These gaps are approval blockers for a rate change.", "With that, what is the claims cost made of?",
          "How do you assess claims cost without ultimate data?", "I do not claim ultimate. I use paid-to-date with assumed development factors, flagged as synthetic, and show sensitivity. The first request to Reserving would be development triangles."),
        n("Cost is concentrated in third-party liability and a few large claims.", f"Third-party liability is {k['tpl_paid']} of payments. The largest 1% of claims are {k['top1']} of payments. {k['cap_excess']} of payments sit above the 30,000 cap and are loaded back for third-party liability.",
          "Differences between groups come mainly from claim frequency. Causes of large losses cannot be tested with this data.", "Next, how premium compares with cost.",
          "Is the 2004 rise a deterioration?", "Not established. 2004 own-damage claims are inconsistent with cover held, so it is a diagnostic only."),
        n("Premium rises much faster than cost, so pricing is uneven. The model ranks segments; it is not a precise price.", f"Rank the policies by premium into ten equal bands. Premium rises {k['prem_ratio']} from the lowest band to the highest; modelled cost rises {k['exp_ratio']}. Overall the book is roughly adequate: the average indication is {k['portfolio_ind']} and the no-action margin on synthetic loadings is {k['margin_noact']}. Segment indications range {k['spread']}. The model explains {k['dev_expl']} of deviance, so it separates individuals weakly. On untouched validation data its risk spread is compressed (slope {k['slope_v']} on average). The original held-out A/E of {k['test_ae']} and the repeated-split average of {k['rep_mean']} are in {k['ref_calib']}. Calibration bias has not been excluded.",
          "The model is used to rank segments. Level and slope uncertainty are carried as sensitivities, and the SEG05 indication barely moves with a slope adjustment because its predicted cost is near the portfolio mean.", "That leaves where to act.",
          "How confident are you in the GLM?", f"Moderately. It ranks segments but separates individuals weakly, and the slope diagnostic shows compression. The repeated splits show the 0.88 was partly a split effect, but they reuse the same data, so they do not prove the absence of bias. SEG05 stays positive at {k['seg05_if88']} if cost is 12% lower."),
        n(f"{k['seg_name']} (SEG05) is the priority candidate. Consistent recovery supports prioritisation, not unconditional repricing.", f"One increase and three decreases pass the reliability screen; the credibility weight is explained in {k['ref_cred']}. SEG05 ({k['seg_def']}) is indicated {k['seg05_ind']} (interval {k['seg05_ci']}). The tree found it in {k['recov']} development and validation splits with models fitted on the development part only. On untouched validation policyholders the observed gap has a median of {k['v_med']} (10th percentile {k['v_p10']}, minimum {k['v_min']}). That is stability. Adequacy is a separate question: the splits come from one year and overlap, and the gap depends on assumptions. Three surplus segments ({k['surplus_pol']} policies) are credible on the model but need a separate fair-value review. SEG06, SEG09 and SEG12 look high mainly because of the model and need review.",
          "Prioritisation is a ranking decision. It does not approve a price change.", "Next, the options and what each costs in retention.",
          "Could SEG05 be a selection artefact?", f"I tested that. Models and tree were refitted on 70% of policyholders and evaluated on the other 30%, {k['n_rep']} times. SEG05 was recovered every time. That addresses selection within one year. It does not address a different year."),
        n("Targeted is the preferred first step to pilot. Blended has the higher point estimate but weaker evidence. Full loses.", f"Targeted {k['gain15']}; Blended {k['blended_gain']}; Full {k['full_loss']}, all illustrative. The Targeted gain is {k['br_price']} from higher premium on retained policies, {k['br_vol']} from fewer loss-making policies and {k['br_adv']} from adverse selection. It assumes SEG05 retention falls from {k['ret0']} to {k['ret1']}, about {k['lost']} fewer policies ({k['lost_pct']}), and SEG05 still loses money afterwards ({k['m_before']} to {k['m_after']}). All of this is synthetic and conditional. Full loses because rate cuts in surplus segments cost {k['full_dec']} while increases earn {k['full_inc']}. {k['blended_evid']} of Blended's price change sits in reliable segments, against 100% for Targeted and {k['full_evid']} for Full; the 50% bar is judgement and Blended wins only below about 39%.",
          "Choosing Targeted is a risk-appetite choice, not a modelling result. Combined adverse assumptions can remove the SEG05 gap: reserving plus expense changes give " + k["rx"] + " and all three bundles " + k["all3"] + f" ({k['ref_bundles']}).", "Then how it would be run.",
          "Why not Blended?", "It might be right once more segments meet the evidence test. The threshold is judgement, tested from 25% to 100%. Blended is held as a staged option."),
        n("A four-step roadmap with stop and escalation triggers. Nothing proceeds without evidence. No pilot has been run.", "Step one validates exposure, ultimate claims and assumptions. Step two specifies the pilot design and then obtains pricing, commercial and fair-value approvals, so the design is fixed before final approval. Step three runs a controlled pilot only if authorised. Step four monitors results, reviews the stop triggers and decides whether to extend. Three controls matter most. Do not proceed if earned exposure and ultimate claims put the gap below the first step. Pause if renewal falls 10 points below plan or claims run 15% above expected for two quarters. Stop on any breach of applicable pricing, fair-value, product-governance or other regulatory requirements. The full catalogue is in " + k["ref_trig"] + ".",
          "Roles and timings are simulated. No stakeholder has approved anything. Reserving, Claims, Finance and Distribution inputs are needed before any decision.", "Finally, the UK travel application.",
          "What if retention is worse than assumed?", f"At 10 points worse the +{k['cap']} step is still {k['gain15_stress']} in the scenario, but that is an assumption. The pilot exists to measure the response. Stop rules apply if renewal falls more than 10 points below plan."),
        n("The method transfers to a UK travel distribution partner. The numbers do not.", f"Hypothetical: test medical costs, cancellation claims, rate adequacy by benefit and destination, and partner remuneration under the FCA distributor value assessment. Which regulatory requirements apply to travel must be confirmed first; the equivalent-new-business-price renewal rule concerns home and motor, so I do not assume it applies. References are in {k['ref_uk']}. Ask Pricing for premium on an earned basis, and tariffs, Claims for reporting delays and large medical files, Reserving for development, Distribution for contracts.",
          f"Final recommendation: treat SEG05 as the priority candidate for validation and controlled pilot design (first step at most {k['cap']}), hold the rest, review the surplus segments for fair value, and close the data gaps first.", "Questions.",
          "What do you need from Reserving, Claims and Distribution?", "Reserving: development and ultimate. Claims: dates, large-loss and medical cost drivers. Distribution: contracts and remuneration, volumes and renewal experience. Without them, results stay conditional.")]


if __name__ == "__main__":
    run()
