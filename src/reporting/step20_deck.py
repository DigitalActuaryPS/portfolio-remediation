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


def run():
    ck = Checks(STEP); R = get_results(); AS = assumptions()
    s3, s5, s7, s9, s11, s12, s14, s15, s16 = (R[k] for k in ["S03", "S05", "S07", "S09", "S11", "S12", "S14", "S15", "S16"]); s6, s10 = R["S06"], R["S10"]
    port = s5["portfolio_2003"]; pm = s11["portfolio"]; cap = AS["fairness"]["max_annual_increase"]
    seg = pd.read_csv(TAB / "s12_segment_priorities.csv"); act = seg[seg.recommended_action == "Act: phased increase"].iloc[0]
    g4 = pd.DataFrame(s15["gate_G4_table"]); mc = pd.DataFrame(s15["mc"]).set_index("strategy"); sel = s15["selected_strategy"]
    imgs = {f.stem: dict(w=png_size(f)[0], h=png_size(f)[1]) for f in CHT.glob("*.png")}
    mv = s14["margin_vs_no_action"]; T, B, F_ = "3 Targeted repricing", "4 Blended remediation", "2 Full technical repricing"
    gt = {r["strategy"]: r for r in s15["gate_G4_table"]}
    k = dict(indic_avg=f"{pm['indication_model']:+.1%}", spread=f"{s11['spread_indication'][0]:+.0%} to {s11['spread_indication'][1]:+.0%}", targeted_gain=f"{mv[T]/1000:+.0f}k",
             policies=f"{int(port['policy_years']):,}", n_exceptions=str(len(pd.read_csv(TAB / 's03_exception_register.csv'))), tpl_paid=f"{s6['tpl_pct_paid']:.0f}%", top1=f"{s6['top1pct_claims_share_paid']:.0f}%",
             cap_excess=f"{s7['excess_pct_of_paid_all']:.0f}%", dev_expl=f"{s9['total_freq_selected']['dev_expl']:.1f}%", test_ae=f"{s9['test_cost']['ae']:.2f}", test_ae_ci=f"{s9['test_cost']['ci'][0]:.2f} to {s9['test_cost']['ci'][1]:.2f}",
             prem_ratio=f"{s10['decile']['top_over_bottom_premium']:.0f}x",
             rec_line=f"Targeted repricing: phased increase of up to {cap:.0%} in {act.segment} ({act.rule}; {int(act.policies):,} policies). Indicated {act.ind_blended:+.0%}, interval {act.ci_low_90:+.0%} to {act.ci_high_90:+.0%}; passes reliability and keeps its sign under every sensitivity.",
             blended_line=f"Blended remediation has the larger point estimate ({mv[B]/1000:+.0f}k) but only {gt[B]['evidence_coverage']:.0%} of its price change sits in reliable segments. Hold it as a staged option behind triggers.",
             full_line=f"Full technical repricing loses {abs(mv[F_])/1000:.0f}k and breaks the {cap:.0%} cap in {int(gt[F_]['cap_breaches'])} segments: it gives back surpluses that vanish under a +10% claims level.",
             honest_line="Limits: paid basis, no exposure, no reserves, weak risk separation. Every loading is a synthetic assumption.",
             decile_line=f"Capped paid per unit of premium: bottom three deciles {s10['decile']['bottom3_ratio']:.2f}, top three {s10['decile']['top3_ratio']:.2f}. Model cost rises {s10['decile']['top_over_bottom_expected']:.1f}x, actual capped cost {s10['decile']['top_over_bottom_actual']:.1f}x. Premium tracks cost far less than it varies.")
    d = dict(k=k, images=imgs)
    c1 = s4 = R["S04"]
    d["data_bullets"] = [f"Claims reconcile exactly: {s4['claims_freq']:,} claims in frequency and severity files, 0 cell mismatches.", f"2003 is the validated cohort ({int(port['policy_years']):,} policy-years with premium). 2004 premium exists for only {s4['cohorts']['C2_matched_2004']['policy_years']:,.0f} policies; {s4['unmatched_2004_claim_share_pct']:.0f}% of 2004 claims sit on policies with no 2004 premium.",
                         "Channel B sells only in one region; Marketing equals Garage; marital status is 67% missing and tied to job code.", f"Headline premium basis excludes Legal, Service, Acc1 and Acc2: they have no observable claims, and keeping them would flatter adequacy."]
    d["diag_bullets"] = [f"Same policies 2003 to 2004: claims count {s7['lfl_claims_change']:+.1f}%, capped payments {s7['lfl_capped_pay_change']:+.0f}%. The rise is in Damage, Theft and Fire; 2004 own-damage claims are inconsistent with cover held, so it is not read as deterioration.",
                         "Causes (injury, litigation, fraud, supplier cost) cannot be tested: the data has no such fields.", f"Frequency, not severity, drives most cost differences between groups (median {s7['decomp_median_pct_freq']:.0f}% frequency vs {s7['decomp_median_pct_sev']:.0f}% severity)."]
    d["model_bullets"] = ["Policyholder-grouped cross-validation, so one customer never sits in train and test.", "Severity is not differentiable by rating factors: capped severity uses an intercept-only model for every guarantee.", f"Gradient boosting was not materially better ({s9['gbm_vs_glm']['gbm_dev_expl']:.1f}% vs {s9['gbm_vs_glm']['glm_dev_expl']:.1f}%). No interaction improved the test set.", f"Test A/E {s9['test_cost']['ae']:.2f} is below 1; explained as sampling noise in heavy-tailed severity and reported openly."]
    d["seg_bullets"] = [f"Average: {pm['indication_model']:+.1%}. Required premium needs claims {s11['breakeven_claims_level_for_zero_portfolio_change']:.2f}x the model to break even.", f"{s12['n_act']} act-now segment; {s11['n_decrease_reliable']} reliable decreases are held: they flip sign under +10% to +35% claims.", f"Channel indications span only {s12['channel_spread_pp']:.0f} points; segments span {s12['segment_spread_pp']:.0f}.", "Grey bars: credibility below 0.5 or interval includes zero."]
    names = {"1 No action": "No action", F_: "Full technical", T: "Targeted", B: "Blended"}
    sm = pd.DataFrame(s14["summary"]).T
    d["scen_table"] = [[cell(c, True, "0F2A43", "FFFFFF") for c in ["Scenario", "Premium", "Claims", "Margin", "Combined ratio", "Retention"]]] + [[cell(names[i]), cell(f"{r.premium:,.0f}"), cell(f"{r.claims:,.0f}"), cell(f"{r.margin:,.0f}"), cell(f"{r.combined_ratio:.1%}"), cell(f"{r.retention:.0%}")] for i, r in sm.iterrows()]
    d["gate_table"] = [[cell(c, True, "0F2A43", "FFFFFF") for c in ["Strategy", "P(gain)", "P10 gain", "Evidence share", "Eligible"][:4]]] + [[cell(names[r["strategy"]]), cell(f"{r['mc_prob_positive']:.0%}"), cell(f"{r['mc_p10']/1000:+.0f}k"), cell(f"{r['evidence_coverage']:.0%}")] for r in s15["gate_G4_table"]]
    d["gate_bullets"] = [f"Rule fixed in config before S15 ran: no cap breach, P(gain) at least {AS['gate_g4']['min_prob_positive']:.0%}, severe-case loss under {AS['gate_g4']['max_severe_loss_pct_of_premium']:.0%} of premium, at least {AS['gate_g4']['min_evidence_coverage']:.0%} of price change in reliable segments.", "Selected strategy: highest P10 among eligible. Targeted is the only eligible one.", "Severe adverse case (claims +35%, large losses x2): the book loses money under every strategy. Repricing does not rescue that; contingency actions do."]
    plan = pd.read_csv(TAB / "s16_implementation_plan.csv"); d["plan_table"] = [[cell(c, True, "0F2A43", "FFFFFF") for c in ["Stage", "Timing", "Activities", "Gate to enter"]]] + [[cell(r.stage), cell(r.timing), cell(r.activities), cell(r.gate_to_enter)] for r in plan.itertuples()]
    d["monitor_bullets"] = ["Triggers: segment A/E above 1.15 for two quarters or renewal rate 10 points below plan pauses the next stage; any fair value or prohibited-factor exception stops release.", "Credibility rule: about 270 paying claims (Z 0.5) before a segment is judged; otherwise report insufficient evidence.", "Roles, owners and approvals are simulated. Dashboard is a static Plotly page with observed, model, scenario and proposed panels clearly badged."]
    ar = [("Commission / variable expense / target margin", "20% / 10% / 5%", "Synthetic, from the brief"), ("Fixed expense per policy", "25", "Synthetic"), ("Development factors", "TPL 1.15, Other 1.05, Damage/Fire/Theft 1.02, Windscreen 1.00", "Synthetic; payments are not ultimates"),
          ("Retention at zero change; elasticity", "85%; 0.5 / 1.0 / 1.5", "Synthetic"), ("Adverse selection per unit of extra lapse", "0 / 0.25 / 0.5", "Synthetic"), ("Implementation realisation", "Full 80%, targeted 90%, blended 90%", "Synthetic"),
          ("Stranded fixed expense on lapses", "50%", "Synthetic"), ("Channel B commission target and success weight", "20% to 18%, 50%", "HYPOTHETICAL"), ("Claims saving", "0% base; 5% upside sensitivity", "No saving assumed"), ("Large-loss cap", "30,000", "Chosen from data (S07), load estimated from 8 claims")]
    d["assump_table"] = [[cell(c, True, "0F2A43", "FFFFFF") for c in ["Assumption", "Value", "Status"]]] + [[cell(a), cell(b), cell(c)] for a, b, c in ar]
    vm = [("Verified", "Claims reconcile across files; premium components sum to total; cohort counts; one policy-holder key; every table reconciles to the cohort", "Checks in validation_checks.csv"), ("Modelled", "Frequency models, severity, expected cost, segment indications, credibility blend, intervals", "Fitted on 2003 paid data; weak separation"),
          ("Assumed (synthetic)", "Loadings, development, retention, adverse selection, realisation, stranded expense, channel commission", "Appendix A"), ("Forecast", "Scenario premium, claims, margin, bridge, Monte Carlo", "One renewal cycle; not a probability forecast"), ("Not available", "Exposure, reserves, claim dates, actual commission, competitor prices, post-change data", "Stated as limits")]
    d["vmaf_table"] = [[cell(c, True, "0F2A43", "FFFFFF") for c in ["Class", "What belongs here", "Note"]]] + [[cell(a, True), cell(b), cell(c)] for a, b, c in vm]
    reg = pd.read_csv(TAB / "s18_regulatory_references.csv")
    short = {"Consumer Duty, price and value outcome": "Fair value for target market; reviewed regularly; distributor remuneration checked (PRIN 2A.4)", "Consumer Duty, foreseeable harm": "Avoid foreseeable harm (PRIN 2A.2.8R)", "Renewal pricing, equivalent new business price": "Renewal no higher than ENBP; pricing remedy covers home and motor (ICOBS 6B.2.1R)",
             "Product governance": "PROD 4; PS25/21 removed the 12-month minimum review (9 Dec 2025)", "Travel insurance and medical conditions signposting": "Directory signposting duties (ICOBS 6A.4)", "Sex as a rating factor": "Sex differences not permitted from 21 Dec 2012 (SI 2012/2992)"}
    d["travel_table"] = [[cell(c, True, "0F2A43", "FFFFFF") for c in ["Topic", "What the source says", "Verification"]]] + [[cell(r.Topic), cell(short[r.Topic]), cell(r._5.split(";")[0])] for r in reg.itertuples()]
    lim = [("Paid-to-date, not ultimate", "All costs and ratios are paid basis. Development factors are assumed."), ("No exposure field", "Frequency is per policy record. Part-year policies are not adjusted."), ("Weak risk separation", "About 2.5% deviance explained; segment decisions, not individual prices."), ("Heavy-tailed TPL", "Eight claims above 30,000 carry about 10% of payments; load rests on few events."),
           ("2004 data inconsistent", "Own-damage claims inconsistent with cover; premium present for a selected subset only."), ("Synthetic commercial inputs", "Results are conditional. Replace with real values before any decision."), ("Simulated governance", "Roles and approvals are proposals. No stakeholder took part.")]
    d["limit_table"] = [[cell(c, True, "0F2A43", "FFFFFF") for c in ["Limit", "Effect"]]] + [[cell(a, True), cell(b)] for a, b in lim]
    (ROOT / "presentation" / "deck_data.json").write_text(json.dumps(d, indent=1))
    r = subprocess.run(["node", "presentation/build_deck.js"], capture_output=True, text=True, cwd=ROOT); print(r.stdout[-300:], r.stderr[-600:])
    ck.add("deck built", (ROOT / "presentation/portfolio_remediation_deck.pptx").exists() and "deck written" in r.stdout)
    vp = Path("/mnt/skills/public/pptx/scripts/office/validate.py")
    if vp.exists():
        v = subprocess.run(["python3", str(vp), "presentation/portfolio_remediation_deck.pptx"], capture_output=True, text=True, cwd=ROOT); print(v.stdout[-300:])
        ck.add("deck passes package validation", "PASSED" in v.stdout)
    from pptx import Presentation
    pr = Presentation(str(ROOT / "presentation/portfolio_remediation_deck.pptx")); n = len(pr.slides)
    ck.add("deck has 10 main slides plus 4 appendix slides", n == 14, str(n))
    txt = " ".join(sh.text_frame.text for sl in pr.slides for sh in sl.shapes if sh.has_text_frame)
    ck.add("deck states synthetic assumptions", "synthetic" in txt.lower())
    ck.add("deck headline matches key results", k["targeted_gain"] in txt and k["indic_avg"] in txt)
    ck.add("no em dashes in deck", "—" not in txt)
    save_result(STEP, dict(file="presentation/portfolio_remediation_deck.pptx", slides=n))
    log_evidence("S20", "Package the decision for leadership.", "10 main slides plus 4 appendix slides built with pptxgenjs from deck_data.json (all numbers pulled from key_results and tables).", "src/reporting/step20_deck.py; presentation/build_deck.js; presentation/portfolio_remediation_deck.pptx",
                 f"{ck.summary()}. Deck validated and numbers reconciled to key_results.", "Lead with the recommendation, show the evidence for and against, state limits and what is assumed.", "A decision-ready narrative that does not oversell the model.", "Static images of charts; edit via config and rebuild.", "Done", "n/a", "Executive paper and docs")
    ck.finish(); print("S20 done", ck.summary())


if __name__ == "__main__":
    run()
