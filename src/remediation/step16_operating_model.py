"""STEP 16: simulated remediation operating model. Roles are proposed, no real stakeholder took part, no approval has been given."""
import pandas as pd, numpy as np
from src.common import *

STEP = "S16"
ROLES = ["Head of Underwriting", "Portfolio Remediation Specialist", "Pricing", "Actuarial / Portfolio Monitoring", "Claims", "Reserving", "Finance", "Distribution", "Product", "Compliance", "BI/Data"]
# R = responsible, A = accountable (exactly one per activity), C = consulted, I = informed
RACI = {
    "Data validation, lineage and metric definitions":            ["I", "A", "C", "R", "I", "C", "I", "I", "I", "I", "R"],
    "Technical model build and independent validation":           ["I", "A", "R", "R", "C", "C", "I", "I", "I", "I", "C"],
    "Rate adequacy and segment indications (S11, S12)":           ["I", "A", "R", "R", "C", "C", "C", "I", "I", "I", "C"],
    "Strategy selection and Gate G4 recommendation":              ["A", "R", "C", "C", "C", "C", "C", "C", "C", "C", "I"],
    "Tariff change build, test and release":                      ["I", "C", "A", "C", "I", "I", "I", "I", "C", "C", "R"],
    "Fair value and Consumer Duty assessment":                    ["C", "R", "C", "C", "C", "I", "C", "C", "R", "A", "I"],
    "Claims-cost investigation (large loss, TPL, own damage)":    ["I", "C", "I", "C", "A", "C", "I", "I", "C", "I", "R"],
    "Ultimate claims and development view":                       ["I", "C", "C", "R", "C", "A", "C", "I", "I", "I", "I"],
    "Financial plan, scenario sign-off and commercial planning":  ["C", "R", "C", "C", "I", "C", "A", "C", "I", "I", "I"],
    "Channel economics and commission discussions (hypothetical)":["C", "C", "C", "C", "I", "I", "R", "A", "I", "C", "I"],
    "Product, cover and underwriting-rule review":                ["C", "C", "R", "I", "C", "I", "I", "C", "A", "C", "I"],
    "Monitoring pack and KPI reporting":                          ["I", "A", "C", "R", "C", "C", "C", "C", "I", "I", "R"],
    "Escalation and contingency decisions":                       ["A", "R", "C", "C", "C", "C", "C", "C", "C", "C", "I"],
}


def run():
    ck = Checks(STEP); R = get_results(); AS = assumptions(); cap = AS["fairness"]["max_annual_increase"]
    r12, r15 = R["S12"], R["S15"]
    raci = pd.DataFrame(RACI, index=ROLES).T; raci.index.name = "activity"; raci.to_csv(TAB / "s16_raci.csv")
    ck.add("every RACI row has exactly one Accountable", bool((raci.eq("A").sum(axis=1) == 1).all()))
    ck.add("every RACI row has at least one Responsible", bool((raci.eq("R").sum(axis=1) >= 1).all()))
    ck.add("all eleven roles present", len(ROLES) == 11)
    sel = r15["selected_strategy"][2:]
    act = ", ".join(r12["act_segments"])
    dec = [
        ("D01", "Validated cohort is 2003 policies with premium; 2004 matched is exploratory only", "S04", "Premium and claims reconcile for 2003; 2004 premium presence is selective and own-damage claims are inconsistent with cover", "Proposed"),
        ("D02", "Split and cross-validate by policyholder stem, not policy ID", "S09", "One stem holds several contracts; policy-level splits would leak", "Proposed"),
        ("D03", "Headline premium basis is claims-testable premium (excludes Legal, Service, Acc1, Acc2)", "S05, S10", "No claim guarantee in the data for those components; including them flatters adequacy", "Proposed"),
        ("D04", f"Cap payments at {CFG['modelling']['large_loss_cap']:,} for modelling and load back the excess for TPL", "S07, S09", "Eight claims above cap carry about 10% of payments; relativities were sensitive to them", "Proposed"),
        ("D05", "Gender excluded from the tariff", "S09, S18", "Not significant (p>0.4 in frequency); legally restricted in UK pricing", "Proposed"),
        ("D06", "GLM retained over gradient boosting", "S09", "GBM not materially better on held-out data; explainability", "Proposed"),
        ("D07", "Gate G2 conditional pass: models rank segments, they are not individual-risk prices", "S09", "About 2.5% deviance explained; severity not differentiable", "Proposed"),
        ("D08", "Twelve premium-weighted tree segments as decision units", "S11", "Exhaustive and mutually exclusive; each at least 1,200 policies", "Proposed"),
        ("D09", "Gate G3 conditional pass: proceed to targeted design; no unconditional rate reductions", "S12", "Reductions disappear under +10% claims; only some increases are reliable", "Proposed"),
        ("D10", f"Treat {act} as the priority candidate for further validation and controlled pilot design under the {sel} strategy (first step at most {cap:.0%}; not approved, not implementation-ready)", "S15, S24", "Meets fairness, probability, severe-loss and evidence tests and is recovered consistently across repeated development and validation splits; the indication is sensitive to claims, expense and retention assumptions; Blended fails evidence test", "Proposed, approval pending"),
        ("D11", "Blended elements held as a staged option behind explicit triggers", "S15", "Higher point estimate but only 39% of its price change sits in reliable segments", "Proposed"),
        ("D12", "No claims saving counted in any base case", "S13", "Data has no claim cause, litigation or supplier fields", "Proposed"),
        ("D13", "Channel commission lever is hypothetical and shown separately", "S13, S14", "Channel codes are not contract evidence", "Proposed"),
    ]
    dl = pd.DataFrame(dec, columns=["id", "decision", "step", "basis", "status"]); dl["approved_by"] = "none (simulated case study)"; dl.to_csv(TAB / "s16_decision_log.csv", index=False)

    risks = [
        ("R01", "Data", "2004 own-damage claims inconsistent with cover; 2004 premium selective", 4, 3, "BI/Data", "Treat 2004 as exploratory; obtain extraction notes and policy cover history", "Share of claims on zero-premium cover by year"),
        ("R02", "Model", "Cost model separates risk weakly; indications rest on thin signal", 4, 3, "Actuarial / Portfolio Monitoring", "Credibility blend; act only on reliable segments; refit with exposure and more years", "Decile A/E and Gini on new data"),
        ("R03", "Model", "Large losses dominate TPL cost; load is estimated from eight claims", 3, 4, "Actuarial / Portfolio Monitoring", "Cap and load; cap sensitivity; reinsurance review", "TPL large-loss count and load, rolling 12 months"),
        ("R04", "Assumption", "Commission, expense, margin, development, retention and adverse-selection values are synthetic", 5, 4, "Finance", "Replace with real values before any decision; every result is conditional", "Number of synthetic parameters still in use"),
        ("R05", "Commercial", "Retention falls more than assumed after increases", 3, 3, "Pricing", "Cap at 15% per cycle; pilot one segment; pause trigger", "Renewal rate by repriced segment"),
        ("R06", "Commercial", "Adverse selection after increases", 3, 3, "Actuarial / Portfolio Monitoring", "Track A/E of retained book; second-stage gate", "A/E on retained vs lapsed"),
        ("R07", "Regulatory", "Breach of applicable pricing, fair-value, product-governance or other regulatory requirements", 2, 5, "Compliance", "Fair value assessment before release; applicable pricing-practice rules checked for the product", "Exceptions logged, complaints"),
        ("R08", "Regulatory", "Use of a prohibited or sensitive rating factor (gender)", 1, 5, "Compliance", "Gender excluded; factor review checklist", "Factor audit"),
        ("R09", "Execution", "Tariff change implemented below plan or late", 3, 3, "Pricing", "Release plan, UAT, broker override monitoring", "Realised vs planned change"),
        ("R10", "Execution", "Fixed expense per policy mis-stated, shifting low-premium findings", 4, 2, "Finance", "Sensitivity 15 to 35; get real expense allocation", "Expense per policy actual"),
        ("R11", "Distribution", "Commission renegotiation fails or distributor reduces volume", 3, 2, "Distribution", "Lever is optional and hypothetical; drop if no agreement in one quarter", "Volume and commission by channel"),
        ("R12", "Claims", "Claims intervention yields no saving", 4, 2, "Claims", "No saving assumed; evidence first", "Large-loss severity trend"),
        ("R13", "Governance", "Case-study roles are simulated; real owners not yet engaged", 5, 2, "Portfolio Remediation Specialist", "Confirm sponsor, owners and approval route before any use", "Owner sign-off count"),
        ("R14", "Model", "Paid-basis data, no exposure, no reserves: paid to date is not ultimate", 5, 4, "Reserving", "Label all measures as paid-basis; obtain development data", "Availability of reserve snapshots"),
    ]
    rk = pd.DataFrame(risks, columns=["id", "category", "risk", "likelihood_1to5", "impact_1to5", "owner", "mitigation", "early_warning_kpi"])
    rk["score"] = rk.likelihood_1to5 * rk.impact_1to5; rk["rating"] = np.where(rk.score >= 15, "High", np.where(rk.score >= 8, "Medium", "Low")); rk = rk.sort_values("score", ascending=False)
    rk.to_csv(TAB / "s16_risk_register.csv", index=False)
    ck.add("risk scores are likelihood times impact", bool((rk.score == rk.likelihood_1to5 * rk.impact_1to5).all()))

    ws = pd.DataFrame([
        ("W1", "Data validation and lineage", "BI/Data", "Complete (case study)", "S02 to S05 outputs", "Real extract notes and cover history requested"),
        ("W2", "Technical modelling and validation", "Actuarial / Portfolio Monitoring", "Complete (case study); independent validation not done", "S09 gate G2", "Independent model review needed"),
        ("W3", "Rate adequacy and prioritisation", "Pricing", "Complete (case study)", "S11, S12, gate G3", "Real loadings and development factors"),
        ("W4", "Strategy and scenarios", "Portfolio Remediation Specialist", "Complete (case study); recommendation not approved", "S14, S15, gate G4", "Finance review of assumptions"),
        ("W5", "Fair value and customer outcome: priority-segment change, and the three surplus segments assessed separately", "Compliance", "Not started", "Stage 1 evidence pack", "Fair value assessment and value metrics"),
        ("W6", "Controlled pilot design and, only if approved, tariff change", "Pricing", "Not started", "Fair value sign-off", "Pilot design and rating engine change"),
        ("W7", "Claims-cost investigation", "Claims", "Not started", "Claim file attributes", "Data feed for claim cause, injury, litigation, dates"),
        ("W8", "Monitoring and reporting", "BI/Data", "Prototype built (static dashboard)", "Data feeds", "Policy-year exposure, reserves, post-change data"),
    ], columns=["id", "workstream", "owner", "status", "gate_or_dependency", "next_dependency"]); ws.to_csv(TAB / "s16_workstream_tracker.csv", index=False)

    plan = pd.DataFrame([
        ("Stage 1: Validate exposure, ultimate claims and assumptions", "Proposed weeks 0 to 8", "Request earned exposure, ultimate claims and development; replace synthetic assumptions; independent model review including the slope compression; re-test the segment on a second period if one is available", "Sponsor agrees to start validation", "Head of Underwriting"),
        ("Stage 2: Design the pilot and obtain approvals", "Proposed weeks 8 to 20", f"Specify the pilot in {act} (test and control cells, first rate step of at most {cap:.0%} with a lower step as an option, duration, sample size, success and stop rules, customer wording); then Finance review of retention and adverse selection, fair-value review of the change and, separately, of the three surplus segments, and Pricing Committee decision on the fully specified design", "Stage 1 evidence pack complete and the segment indication still above the first step", "Head of Pricing"),
        ("Stage 3: Run a controlled pilot, only if authorised", "From the first renewal cycle after approval", "Release the approved pilot to the test cells only; weekly tracking against the stop triggers", "All Stage 2 approvals recorded and the pilot design signed off", "Pricing"),
        ("Stage 4: Monitor and decide on extension", "From the first pilot renewals", "Read retention, claims experience and complaints against the triggers; decide extend, adjust or stop; consider Blended elements only where triggers and evidence are met", "Pilot readout; credibility Z >= 0.5 in any segment considered; independent validation", "Pricing Actuary"),
    ], columns=["stage", "timing", "activities", "gate_to_enter", "accountable"]); plan.to_csv(TAB / "s16_implementation_plan.csv", index=False)

    aw = pd.DataFrame([
        (1, "Analysis and recommendation paper", "Portfolio Remediation Specialist", "Peer review by Actuarial / Portfolio Monitoring"),
        (2, "Technical validation", "Actuarial / Portfolio Monitoring", "Validation note signed"),
        (3, "Financial review of scenario assumptions", "Finance", "Assumptions replaced or accepted in writing"),
        (4, "Fair value and customer-outcome review", "Compliance", "Assessment filed"),
        (5, "Pricing Committee decision", "Head of Pricing", "Minuted decision"),
        (6, "Sponsor approval", "Head of Underwriting", "Approval recorded in decision log"),
        (7, "Release and tracking", "Pricing, BI/Data", "Release checklist complete"),
    ], columns=["step", "action", "owner", "evidence_required"]); aw.to_csv(TAB / "s16_approval_workflow.csv", index=False)

    esc = pd.DataFrame([
        ("Amber", "Segment A/E on cost 1.10 to 1.15, or renewal rate 5 points below plan", "Programme owner reviews within 2 weeks", "Portfolio Remediation Specialist"),
        ("Red", "A/E above 1.15 for two quarters, renewal rate 10 points below plan, or realised change below 75% of plan", "Pause next stage; Pricing Committee within 1 week", "Head of Underwriting"),
        ("Red", "Any breach of applicable pricing, fair-value, product-governance or other regulatory requirements", "Stop release; Compliance owns", "Compliance"),
        ("Gate", "Earned exposure and ultimate claims put the segment indication below the first step (+10%) or below zero, or independent review rejects the model slope", "Do not proceed to pilot design; revisit the segment choice", "Pricing Committee"),
        ("Data", "Credibility below threshold (fewer than 270 claims, about Z=0.5) in a segment being judged", "Report as insufficient evidence; do not act on the point estimate", "Actuarial / Portfolio Monitoring"),
    ], columns=["level", "trigger", "action", "decision_owner"]); esc.to_csv(TAB / "s16_escalation_rules.csv", index=False)
    fv = pd.DataFrame([
        ("Surplus segments (SEG01, SEG03, SEG04): premium adequacy", "Pricing with Reserving", "Refit on earned exposure and ultimate claims; confirm whether the surplus persists on that basis; out-of-sample A/E per segment", "Stage 2 decision gate", "Pricing Committee"),
        ("Surplus segments: customer value", "Compliance (accountable), Product", "Price-to-expected-benefit ratio, commission and expense load taken from each segment, add-on and cover content, claims acceptance and complaints, comparison with market prices for equivalent cover", "Stage 2 decision gate", "Pricing Committee with Compliance"),
        ("Surplus segments: distribution", "Distribution", "Whether the surplus sits in a channel or partner whose remuneration, not the customer price, should change", "Stage 2 decision gate", "Head of Underwriting"),
        ("Priority segment: customer outcome of the proposed increase", "Compliance (accountable), Pricing", "Fair-value assessment of the increase, vulnerable-customer and affordability review, check of any applicable renewal-pricing rules for the product, communication wording", "Stage 2, before any pilot is released", "Compliance"),
    ], columns=["review", "owner", "evidence_required", "decision_gate", "decision_by"]); fv.to_csv(TAB / "s16_fair_value_review_plan.csv", index=False)
    deps = pd.DataFrame([
        ("Real commission, expense and development values", "Finance, Reserving", "All scenario results", "Open"),
        ("Policy exposure and in-force dates", "BI/Data", "Frequency and adequacy on an earned basis", "Open"),
        ("Claim cause, injury, litigation, dates and reserves", "Claims, Reserving", "Claims interventions; ultimate view", "Open"),
        ("Competitor prices and market position", "Pricing, Distribution", "Retention response", "Open"),
        ("Rating-engine capacity", "Pricing, IT", "Tariff release", "Open"),
        ("Fair value assessment", "Compliance, Product", "Any customer-facing change", "Open"),
    ], columns=["dependency", "owner", "blocks", "status"]); deps.to_csv(TAB / "s16_dependencies.csv", index=False)
    rep = pd.DataFrame([("Reporting period", ""), ("Status (green/amber/red) and one-line reason", ""), ("Actions completed and due", ""), ("KPIs against thresholds, with claim counts behind each", ""), ("Risks changed or new", ""), ("Decisions needed, by whom, by when", ""), ("Expected versus realised result (only when post-change data exist)", ""), ("Data feeds missing", "")], columns=["section", "content"])
    rep.to_csv(TAB / "s16_progress_report_template.csv", index=False)

    z_claims = int(round(CFG["modelling"]["full_credibility_claims"] * 0.25))
    ck.add("credibility 0.5 corresponds to about 270 claims", z_claims == 270, f"{z_claims}")
    pd.DataFrame(raci).to_csv(TAB / "s16_raci.csv")
    md = ["# Governance and RACI", "", "SIMULATED OPERATING MODEL. Roles are proposed for this case study. No real Allianz employee took part, no approval exists, and nothing here has been implemented. Approval status in the decision log is 'Proposed'.", "",
          "## How the programme is led", "", "The Portfolio Remediation Specialist owns the programme, not the model. The role frames the decision, runs the gates, keeps every number labelled observed, modelled or assumed, brings Finance, Compliance and Claims in before the recommendation reaches the sponsor, and sets the triggers that decide what happens next. The sponsor (Head of Underwriting) approves; Pricing builds; Actuarial validates; Compliance owns customer outcome.", "",
          "## RACI (R responsible, A accountable, C consulted, I informed)", "", md_table(raci.reset_index()), "",
          "## Decision log", "", md_table(dl), "", "## Risk register", "", md_table(rk), "", "## Workstream tracker", "", md_table(ws), "",
          "## Implementation plan", "", md_table(plan), "", "## Approval workflow", "", md_table(aw), "", "## Escalation rules", "", md_table(esc), "", "## Fair-value review plan", "", "A claims stress alone does not show that customers receive fair value. Premium adequacy and customer value are assessed separately, with named owners, evidence and a decision gate. The outcome is not pre-judged: if the review finds the surplus persists and value is poor, the segment premium is reduced or rebalanced; if not, it is held with the reason recorded.", "", md_table(fv), "",
          "Credibility rule: limited-fluctuation credibility Z = min(1, sqrt(claims / 1,082)). Z of 0.5 needs about 270 claims. The 1,082 full-credibility standard is a conventional value, not calibrated to this book.", "",
          "## Dependencies", "", md_table(deps), "", "## Progress report template", "", md_table(rep), ""]
    (DOCS / "governance_and_raci.md").write_text("\n".join(md))
    save_result(STEP, dict(n_risks=len(rk), high_risks=int((rk.rating == "High").sum()), n_decisions=len(dl), top_risks=rk.head(5)[["id", "risk", "score"]].to_dict("records")))
    log_evidence("S16", "Show how the remediation would be led, not just calculated.", "RACI, decision log, risk register, workstream tracker, implementation plan, approval workflow, escalation rules, dependencies, report template.",
                 "src/remediation/step16_operating_model.py; outputs/tables/s16_*.csv; docs/governance_and_raci.md", f"{ck.summary()}. One Accountable per activity.",
                 f"{len(rk)} risks ({int((rk.rating=='High').sum())} high); {len(dl)} decisions logged, none approved; staged plan gates Blended elements behind triggers.",
                 "Gives a decision route and escalation thresholds that match the analysis, so the sponsor can approve a small first step.", "Simulated roles. No stakeholder consulted. Approval and ownership are not evidenced.", "Done", "n/a", "S17 monitoring")
    ck.finish(); print("S16 done", ck.summary()); print(rk[["id", "score", "rating"]].T.to_string())


if __name__ == "__main__":
    run()
