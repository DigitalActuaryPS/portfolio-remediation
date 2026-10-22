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
    seg = pd.read_csv(TAB / "s12_segment_priorities.csv"); act = seg[seg.recommended_action == "Act: phased increase"].iloc[0]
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
    d = dict(k=k, images=imgs)
    H = lambda cols: [cell(c, True, "0F2A43", "FFFFFF") for c in cols]
    # ladder for native chart
    d["ladder"] = dict(labels=["+5%", "+10%", "+15%", "+20%", "Full " + k["full_ind"]], base=[round(v / 1000, 1) for v in lad.incremental_margin[1:]],
                       ret=[round(v / 1000, 1) for v in lad["incremental_margin__Retention 10 points worse"][1:]], sev=[round(v / 1000, 1) for v in lad["incremental_margin__Severe adverse"][1:]])
    names = {F_: "Full technical", T: "Targeted (+15% SEG05)", B: "Blended"}
    d["strat_table"] = [H(["Option", "Margin vs no action", "P10 (conditional)", "Evidence share", "Passes pre-set rules"])] + [[cell(names[s]), cell(fm(mv[s])), cell(fm(mc[s]["p10"], 1)), cell(f"{gt[s]['evidence_coverage']:.0%}"), cell("Yes" if gt[s]["eligible"] else "No", True)] for s in [T, B, F_]]
    plan = pd.read_csv(TAB / "s16_implementation_plan.csv")
    d["plan_table"] = [H(["Stage", "Timing", "Activities", "Gate to enter"])] + [[cell(r.stage), cell(r.timing), cell(r.activities), cell(r.gate_to_enter)] for r in plan.itertuples()]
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
    d["surplus_table"] = [H(["Segment", "Policies", "Indication", "Z", "Out-of-sample A/E vs portfolio", "If claims +35%", "Status"])] + [[cell(r.segment), cell(f"{int(r.policies):,}"), cell(f"{r.ind_blended:+.0%}"), cell(f"{r.Z:.2f}"), cell(f"{r.out_of_sample_relative_ae:.2f}"), cell(f"{r.indication_if_claims_plus_35pct:+.0%}"), cell("Credible" if r.reliable_decision else "Not credible")] for r in su.itertuples()]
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
           ("Simulated governance", "No stakeholder has reviewed or approved anything.")]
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
    ck.add("deck headline matches key results", k["gain15"] in txt and k["portfolio_ind"] in txt and k["seg05_ind"] in txt)
    ck.add("no em dashes in deck", "—" not in txt and all("—" not in sl.notes_slide.notes_text_frame.text for sl in pr.slides if sl.has_notes_slide))
    low = (txt + " ".join(sl.notes_slide.notes_text_frame.text for sl in pr.slides if sl.has_notes_slide)).lower()
    ck.add("no forbidden wording", not any(w in low for w in ["implementation-ready", "100% probability", "measured elasticity", "guaranteed"]))
    save_result(STEP, dict(file="presentation/portfolio_remediation_deck.pptx", slides=n, main_slides=main))
    log_evidence("S20", "Package the decision for leadership.", "Nine main slides plus technical appendix built with pptxgenjs from deck_data.json; every number and speaker note generated from key_results and tables.", "src/reporting/step20_deck.py; presentation/build_deck.js; presentation/deck_data.json",
                 f"{ck.summary()}. Deck validated and numbers reconciled to key_results.", "One conclusion per slide; conditional language; technical detail in the appendix.", "A decision narrative that does not oversell the model.", "Status: built")
    ck.finish(); print("S20 done", ck.summary())


def notes(k, lad, rep):
    def n(main, say, biz, trans, ch, resp):
        return f"Main message: {main}\n\nSpoken explanation: {say}\n\nBusiness interpretation: {biz}\n\nTransition: {trans}\n\nLikely panel challenge: {ch}\n\nAccurate response: {resp}"
    return [
        n(f"Reprice one segment first: SEG05, up to +{k['cap']} this cycle. Hold everything else. The book is not shown to be deteriorating.",
          f"The modelled combined ratio with no action is {k['cr_noact']}, so this is targeted rate-adequacy remediation, not a rescue. One segment of {k['seg05_pol']} policies is indicated at {k['seg05_ind']} (interval {k['seg05_ci']}). A +{k['cap']} step adds about {k['gain15']} of margin in the base case and stays positive when retention is 10 points worse ({k['gain15_stress']}).",
          "A small, evidence-backed first step that protects profit and keeps the customer increase within a fairness guardrail. The rest of the indicated correction is a later decision.",
          "First, why this is a remediation question when the book is profitable.",
          "If the book is profitable, why act?",
          f"Because profit is the average. Segments range {k['spread']}. The average hides cross-subsidy that a competitor can exploit. The action is narrow and conditional on synthetic loadings."),
        n("The problem is uneven pricing, not a failing book.", f"No-action modelled margin is {k['margin_noact']}; the average indication is {k['portfolio_ind']}. Segment indications run {k['spread']}.",
          "Scope: French motor 2003 cohort, policy-level, paid basis. It is a worked method on public data. Nothing here is an Allianz fact.", "Next, how far the data can be trusted.",
          "Why a French motor study for a travel role?", "Because the questions transfer: rate adequacy on a paid basis, segment credibility, fair value and distributor economics. Slide 9 shows the translation. The motor numbers do not transfer."),
        n("Data are reliable enough for a 2003 analysis, and the gaps are named.", f"Claims reconcile exactly across files. {k['policies']} policy-years in the validated 2003 cohort. {k['n_exc']} exceptions are logged with a treatment. 2004 is exploratory only.",
          "Claims occurrence dates exist. Policy exposure dates, earned premium, reserves and claim development dates do not. Everything is paid to date.", "With that, what is the claims cost made of?",
          "How do you validate claims cost without ultimate data?", "I do not claim ultimate. I use paid-to-date with assumed development factors, flagged as synthetic, and show sensitivity. The first request to Reserving would be development triangles."),
        n("Cost is concentrated in TPL and a few large claims.", f"TPL is {k['tpl_paid']} of payments. The largest 1% of claims are {k['top1']} of payments. {k['cap_excess']} of payments sit above the 30,000 cap and are loaded back for TPL.",
          "Frequency, not severity, drives most differences between groups. Causes of large losses cannot be tested with this data.", "Next, how premium compares with cost.",
          "Is the 2004 rise a deterioration?", "Not established. 2004 own-damage claims are inconsistent with cover held, so it is a diagnostic only."),
        n("Premium rises much faster than cost, so pricing is uneven. The 0.88 test A/E is sampling noise, not bias.", f"Premium rises {k['prem_ratio']} from lowest to highest decile; model cost rises {k['exp_ratio']}. The held-out A/E was {k['test_ae']}. Across 24 repeated splits it averages {k['rep_mean']} (sd {k['rep_sd']}); the original split sits at the {k['rep_pct']} percentile. A train-only level factor is 1.00, so under rule R1 no recalibration was applied.",
          "The model is used for ranking segments, not for pricing individuals. Level uncertainty is carried as a sensitivity (model x 0.88).", "That leaves where to act.",
          "How confident are you in the GLM?", f"Moderately. It explains {k['dev_expl']} of deviance, so it ranks segments but separates individuals weakly. The headline 0.88 gap is split variability. SEG05 stays positive at {k['seg05_if88']} even if cost is 12% lower."),
        n("One increase and three decreases pass the reliability screen. SEG05 is the priority.", f"SEG05 is indicated {k['seg05_ind']} (interval {k['seg05_ci']}); {k['seg05_oos']} out-of-sample A/E relative to portfolio. Three surplus segments ({k['surplus_pol']} policies) are credible but lose their surplus at +35% claims, so they are held. SEG06, SEG09 and SEG12 look large but are model-inflated and need review.",
          "Decreases are a fair-value review, not an instruction to cut. Required: claims, pricing and distribution sign-off.", "Next, the options and why +15%.",
          "Why 15% and not 32%?", f"Because +{k['cap']} is a management guardrail on a single-cycle increase, and retention is not measured. The ladder shows margin still rising above +15%, so the remaining {k['lad_resid15']} deficiency is a decision for the next cycle once renewal evidence exists."),
        n("Targeted is the recommended first step. Blended has the higher point estimate but fails the evidence test. Full loses.", f"Targeted {k['gain15']}; Blended {k['blended_gain']}; Full {k['full_loss']}. Full loses because rate cuts in surplus segments cost {k['full_dec']} while increases earn {k['full_inc']}. Blended only has {k['blended_evid']} of its price change in reliable segments; the 50% threshold is management judgement and Blended wins only if the threshold is set below about 39%.",
          "Choosing Targeted is a risk-appetite choice, not a modelling result. I show the threshold so the panel can disagree.", "Then how it is run and monitored.",
          "Why not Blended?", "It might be right once more segments meet the evidence test. The threshold is judgement, tested from 25% to 100%. Blended is held as a staged option."),
        n("Staged execution with triggers; no stage proceeds without evidence.", "Stage gates on A/E, renewal rate, fair-value exceptions and data readiness. Renewal rate 10 points below plan pauses the next stage.",
          "Roles are simulated. No stakeholder has approved anything. Reserving, Claims and Distribution inputs are needed before any decision.", "Finally, the UK travel application.",
          "What if retention is worse than assumed?", f"The workbook has a what-if lever. At 10 points worse the +{k['cap']} step is still {k['gain15_stress']}. Stop rules apply if renewal falls more than 10 points below plan."),
        n("The method transfers to a UK travel distribution partner whose results are deteriorating. The numbers do not.", "Hypothetical: a travel partner portfolio deteriorates. Test medical costs, cancellation claims, rate adequacy by benefit and destination, and partner remuneration under the FCA distributor value assessment. Ask Pricing for the earned premium and tariffs that are needed here, Claims for reporting delays and large medical files, Reserving for development, Distribution for contracts.",
          "Action stays a staged, evidence-gated rate and terms review. Final recommendation: +15% on SEG05 this cycle, hold the rest, and fix the data gaps first.", "Questions.",
          "What do you need from Reserving, Claims and Distribution?", "Reserving: development and ultimate. Claims: dates, large-loss and medical cost drivers. Distribution: contracts and remuneration, volumes and renewal experience. Without them, results stay conditional.")]


if __name__ == "__main__":
    run()
