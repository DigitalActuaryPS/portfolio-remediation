"""STEP 13: competing interventions A to E, each with the ten required fields. Quantities come from S07 to S12; no savings are assumed."""
import pandas as pd, numpy as np
from src.common import *

STEP = "S13"


def run():
    ck = Checks(STEP); R = get_results(); AS = assumptions()
    s6, s7, s8, s10, s11, s12 = R["S06"], R["S07"], R["S08"], R["S10"], R["S11"], R["S12"]
    seg = pd.read_csv(TAB / "s12_segment_priorities.csv")
    act = seg[seg.recommended_action == "Priority candidate: validate, then pilot"]; phase = seg[seg.recommended_action.str.startswith("Phase")]
    hold = seg[seg.recommended_action.str.startswith("Hold")]; inv = seg[seg.recommended_action.str.startswith("Investigate")]
    fl = pd.read_csv(TAB / "s10_paid_to_premium_by_factor.csv")
    cap = AS["fairness"]["max_annual_increase"]; ch = {r["level"]: r for r in s10["channel"]}
    ev_b = [r for r in s8["ae_channel"] if r["channel"] == "B"][0]
    rel_rng = fl[fl.variable == "BMBand"].expected_to_premium
    rows = [
        dict(action="A. Targeted repricing",
             problem="Segments where required premium exceeds premium and the evidence is strong enough to act, while the book overall is near adequate.",
             technical_justification=f"{len(act)} segment(s) ({', '.join(act.segment)}; {int(act.policies.sum()):,} policies) pass the reliability screen and keep their sign under every sensitivity. {len(phase)} more ({', '.join(phase.segment)}) have an interval above zero but credibility below {AS['prioritisation']['min_credibility']:.0%}. Indications: {', '.join(f'{r.segment} {r.ind_blended:+.0%}' for r in pd.concat([act, phase]).itertuples())}.",
             expected_impact=f"Indicated shortfall in the act-now segment {act.shortfall_surplus.sum():,.0f} on a {R['S11']['portfolio']['basis_premium']:,.0f} claims-testable premium base. Net effect after lapses is scenario output (S14), not this number.",
             commercial_implications="Rate rises of up to the cap per cycle. Lapses reduce premium and fixed-cost absorption; retention loss is an assumption, not a measurement.",
             customer_impact=f"Increases capped at {cap:.0%} per renewal; segment needing more than the cap takes {int(act.fairness_cycles_to_full.max())} cycles. Customers in unchanged segments are not repriced.",
             owner="Head of Pricing", required_approval="Pricing Committee, then Product Governance / Consumer Duty sign-off", implementation_dependency="Rating engine change for vehicle class and bonus-malus cells; renewal communication timetable",
             residual_risk="Model overstates cost in some thin segments. Elasticity unknown. Competitor response unknown.", monitoring_kpi="Segment A/E on cost, renewal rate by segment, quote-to-bind, complaint rate"),
        dict(action="B. Rating structure refinement",
             problem="The tariff differentiates far more than observed cost does, so some groups subsidise others.",
             technical_justification=f"Premium rises {s10['decile']['top_over_bottom_premium']:.1f}x from lowest to highest premium decile; model cost rises {s10['decile']['top_over_bottom_expected']:.1f}x and actual capped cost {s10['decile']['top_over_bottom_actual']:.1f}x. Expected cost per unit of premium by bonus-malus band ranges {rel_rng.min():.2f} to {rel_rng.max():.2f}. No pairwise interaction improved the held-out test (S09), so the fix is in the main-effect relativities, not new interactions.",
             expected_impact="Not quantified separately: it works through the same segment indications as A and through mix over time. No figure is claimed.",
             commercial_implications="Changes the relative price of low-risk and high-risk customers; competitive position moves with it. Needs rate-filing style review of explainability.",
             customer_impact="Some customers pay less, some more. Gender is excluded as a rating factor (not significant in frequency, p>0.4, and subject to legal restriction; confirm in S18).",
             owner="Pricing Actuary", required_approval="Pricing Committee", implementation_dependency="Credible additional data (exposure, policy years in force, claim cause) before relativities are rebuilt",
             residual_risk="Cost model separates risk weakly (about 2.5% deviance explained), so relativity changes rest on a thin signal.", monitoring_kpi="Gini and A/E by decile on new year data; relativity stability across folds"),
        dict(action="C. Portfolio mix management",
             problem="Business whose indicated price is far from technical is a growing or shrinking share of the book without anyone choosing it.",
             technical_justification=f"Segment indications span {s12['segment_spread_pp']:.0f} points. {len(hold)} reliable over-priced segments are large ({int(hold.policies.sum()):,} policies) but the surplus disappears under a +10% claims level. {len(inv)} segments ({', '.join(inv.segment)}) have indications driven by a fixed-expense effect on low-premium policies and need underwriting review before action.",
             expected_impact="Mix effect enters S14 through lapse-driven change in the retained book and adverse selection. Not claimed separately.",
             commercial_implications="Letting price-sensitive business leave raises average risk if lapsers are better than stayers (adverse selection, synthetic uplift in S14). Low-premium policies may not cover fixed cost.",
             customer_impact="Underwriting review may decline or re-rate some renewals; handle under renewal fairness rules.",
             owner="Portfolio Manager", required_approval="Underwriting Committee", implementation_dependency="Policy-level customer value and expense data; minimum premium rule design",
             residual_risk="Fixed expense per policy is a synthetic assumption; the low-premium findings move with it (S11 sensitivity).", monitoring_kpi="Mix of policies by segment, share of policies below minimum viable premium, retained-risk A/E"),
        dict(action="D. Distribution-channel intervention (HYPOTHETICAL terms)",
             problem="Channel B and L sell the same cover at similar cost to channel A, so any commission difference is not justified by risk.",
             technical_justification=f"After adjusting for rating factors, channel is not a significant driver of frequency (Wald p={s8['channel_wald_p_freq']:.2f}) or severity (p={s8['channel_wald_p_sev']:.2f}). Channel B A/E on cost {ev_b['ae_cost']:.2f} (interval {ev_b['ae_cost_lo']:.2f} to {ev_b['ae_cost_hi']:.2f}) includes 1. Required premium by channel varies only {s12['channel_spread_pp']:.0f} points, driven by channel B at {ch['B']['paid_to_premium']:.2f} paid-to-premium. B is sold only in one region, so channel and region cannot be separated.",
             expected_impact=f"Illustrative only: channel B commission {AS['channels_hypothetical']['commission']['B']:.0%} to {AS['channels_hypothetical']['renegotiated_commission']['B']:.0%} (HYPOTHETICAL), weighted by an assumed {AS['channels_hypothetical']['commission_cut_success']:.0%} chance of success.",
             commercial_implications="Observed channel codes are not evidence of separate distributor contracts. Any commission, contract or partner here is hypothetical and must be checked against real terms.",
             customer_impact="None directly. Channel-specific pricing would raise fairness issues and is not proposed.",
             owner="Head of Distribution", required_approval="Distribution Committee and Legal review of contract terms", implementation_dependency="Actual commission schedule and contract terms by channel, which are not in the data",
             residual_risk="Distributor may reduce volume; channel code may be a data artefact.", monitoring_kpi="New business and renewal volume by channel, commission ratio, channel-level A/E"),
        dict(action="E. Claims interventions",
             problem="Cost is concentrated in third-party liability, and a few claims carry a large share of it.",
             technical_justification=f"TPL is {s6['tpl_pct_claims']:.0f}% of claims and {s6['tpl_pct_paid']:.0f}% of payments; the largest 1% of claims carry {s6['top1pct_claims_share_paid']:.0f}% of payments; {s7['claims_above_cap_all']} claims above the {s7['cap']:,} cap carry {s7['excess_pct_of_paid_all']:.1f}% of all payments. Causes (injury, litigation, fraud, supplier cost) cannot be tested because the data has no such fields. 2004 own-damage records are inconsistent with cover held (H7).",
             expected_impact="NO SAVING ASSUMED in the base case. S14 shows a labelled upside of 5% on the large-loss part of TPL cost, which is a sensitivity not a forecast.",
             commercial_implications="Savings, if any, reduce required premium everywhere and avoid price rises; they take time and need claims-handling evidence.",
             customer_impact="Faster, fairer handling is neutral to positive; tougher settlement practice carries conduct risk.",
             owner="Head of Claims", required_approval="Claims Committee; Legal for any practice change", implementation_dependency="Claim file attributes (cause, injury split, litigation flag, reserves, payment dates, valuation date)",
             residual_risk="No evidence yet on what is controllable. Savings may not exist.", monitoring_kpi="Large-loss count and severity, TPL severity trend, proportion of claims with complete file attributes"),
    ]
    df = pd.DataFrame(rows)
    need = ["problem", "technical_justification", "expected_impact", "commercial_implications", "customer_impact", "owner", "required_approval", "implementation_dependency", "residual_risk", "monitoring_kpi"]
    ck.add("five interventions A to E", len(df) == 5)
    ck.add("every intervention has all ten required fields filled", bool(df[need].map(lambda s: isinstance(s, str) and len(s.strip()) > 10).all().all()))
    ck.add("channel intervention is labelled hypothetical", "HYPOTHETICAL" in df.action.iloc[3] and "HYPOTHETICAL" in df.expected_impact.iloc[3])
    ck.add("claims intervention assumes no saving in the base case", "NO SAVING ASSUMED" in df.expected_impact.iloc[4] and AS["claims_interventions"]["large_loss_saving_rate_base"] == 0)
    df.to_csv(TAB / "s13_interventions.csv", index=False)
    save_result(STEP, dict(n_actions=len(df), actions=df.action.tolist()))
    log_evidence("S13", "Design the competing interventions and make each one decision-ready.",
                 "Five interventions (A to E), each with problem, technical justification, expected impact, commercial and customer implications, owner, approval, dependency, residual risk and KPI. Numbers pulled from S07 to S12 results.",
                 "src/remediation/step13_interventions.py; outputs/tables/s13_interventions.csv",
                 f"{ck.summary()}. Hypothetical channel terms and zero base-case claims saving are enforced by check.",
                 f"Only A has an evidence-backed, reliable target ({', '.join(act.segment)}). B rests on a thin signal. C needs data not in the extract. D is hypothetical. E has no assumed saving.",
                 "Not every lever has evidence. The deck should say which are supported, which are options and which need data first.",
                 "Owners and approval bodies are proposed roles, not confirmed stakeholders.", "Done", "n/a", "S14 scenario model")
    ck.finish(); print("S13 done", ck.summary())


if __name__ == "__main__":
    run()
