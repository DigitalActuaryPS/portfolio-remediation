# Targeted portfolio remediation: addressing technical pricing imbalances while protecting underwriting profitability

A worked example, on public French motor data, of how I would take a portfolio from raw data to a management decision: reconcile the data, diagnose the claims, build technical prices, test whether the tariff matches cost, compare remediation options with their commercial effects, and set up the monitoring that would tell us whether it worked. It uses the public CASdatasets `fremotor1` data (version a), and it is written as interview preparation for a Senior Underwriter / Actuarial Analyst (Portfolio Management Specialist) role.

**Read this first.** The data are real but anonymised and public. Every commercial value (commission, expenses, margin, development, retention, adverse selection, channel terms) is a synthetic assumption, labelled as such, and nothing here is a fact about Allianz. Scenario results are forecasts, not observed performance. No remediation was implemented, no elasticity was measured, and no stakeholder took part or approved anything.

## Case context

This is a self-directed, simulated underwriting portfolio review. It uses anonymised public French motor data (CASdatasets fremotor1, 2003 cohort). It is not an Allianz portfolio and was not assigned by Allianz. It was built in response to an interview brief to present a case showing how I approach a complex scenario.

- Business question: does the portfolio contain material technical pricing imbalances needing targeted remediation? A book can look adequate overall while some segments have deficiencies and others surpluses. The book is not claimed to be deteriorating or loss-making.
- Remit within the case: data quality; claims and cost drivers; technical risk cost and adequacy; priority segments, validated; pricing options and commercial consequences; a defensible recommendation; governance, controls and monitoring.
- Approach: data validation, portfolio diagnosis, actuarial modelling, segment prioritisation, commercial evaluation, management decision and monitoring.
- Intended output: an evidence-based recommendation on where to focus remediation, the potential outcomes, and what to validate before implementation. The decision sought is a candidate segment for validation and controlled pilot design, not an approved price rise.
- Wording note: the technical rate indication is sensitive to claims, development and expense assumptions. The financial benefit of repricing is additionally sensitive to retention and adverse selection.

## The answer in brief

| Question | Result |
|---|---|
| Is the book failing? | Not shown to be. No-action combined ratio 92.9% on synthetic loadings; portfolio indication -5.6%. |
| Where is the problem? | Dispersion. Premium rises about 9x from the lowest to the highest decile; cost much less. Segment indications range from -40% to +100%. |
| What can we act on? | SEG05 (3,072 policies): indicated +32%, interval +20% to +45%. It stays positive if model cost is 12% lower (+14% to +38%). |
| Recommendation | SEG05 (best-bonus drivers in cheaper vehicles) is a priority candidate for additional validation and controlled pilot design. A first step of at most 15% is a proposed ceiling, not an approved or implementation decision. Hold everything else; review the three credible surplus segments separately for fair value. |
| What does the scenario assume? | SEG05 retention falls from 85% to about 71.5% (about 415 fewer policies, -16%). The +43k conditional gain is +45.8k price, +9.0k fewer loss-making policies and -12.1k adverse selection. All synthetic, not evidence about customer behaviour. |
| Is SEG05 stable? | Recovered in 16 of 16 development/validation splits (models and tree fitted on 70% of policyholders, evaluated on the other 30%); validation observed gap median +35%. That is stability within one year, not future-year evidence. |
| Can the gap disappear? | Yes. Reserving plus expense changes together give -6%; all three assumption bundles give -10% (docs/technical_appendix.md, A7). |
| Why not the full +32%? | +15% is a proposed first-step ceiling. Retention is not measured. Margin still rises above it in the model, so the remaining gap is a later decision. |
| Why not Blended? | Higher point estimate, but 39% of its price change sits in credible segments against a 50% judgement threshold. Selected only below about 39%. |
| Is the 0.88 held-out A/E a problem? | The original holdout over-predicted; repeated splits average close to 1 (0.99), so sampling variability is material. Bias is not excluded: validation shows the model's risk spread is compressed (slope about 1.5). A slope adjustment failed its pre-set threshold as a base-case change. The G2 criteria on the single split remain failed and are reported. |
| What breaks it? | Severe stress loses money under every option; rate does not protect against that. |

Scenario results are conditional on synthetic assumptions, not observed. Numbers come from `outputs/reports/key_results.json`; the papers regenerate from it.

## What is in the repository

| Path | Contents |
|---|---|
| `docs/executive_recommendation.md` | Decision paper (start here) |
| `docs/how_to_run.md` | Run the code one step at a time; GitHub basics |
| `docs/technical_appendix.md` | Technical appendix tables A1 to A18 |
| `docs/model_challenge_and_calibration_report.md`, `scenario_sensitivity_report.md`, `surplus_segments_fair_value.md`, `speaker_notes_and_qa.md`, `change_log.md` | Model challenge, ladder and threshold stress, fair-value review, interview notes, findings revised |
| `docs/` | Charter, evidence chronology, data quality, assumptions, claims diagnosis, model validation, pricing adequacy, remediation strategy, commercial impact, risks, governance and RACI, UK travel transfer, limitations, requirements matrix |
| `presentation/portfolio_remediation_deck.pptx` | 13 slides with speaker notes (technical appendix is in `docs/technical_appendix.md`) |
| `docs/excel_demo_guide.md` | One-page guide to the live Excel demonstration (Live_Demo sheet; retention what-if on Assumptions!B3) |
| `excel/portfolio_remediation_model.xlsx` sheet `SEG05_Rate_Build` | Step-by-step SEG05 technical rate indication as live formulas (not on the slides) |
| `docs/verification_report.md` | Numerical, render and workbook checks for the thirteen-slide deck and Excel demo |
| `excel/portfolio_remediation_model.xlsx` | Four-tab SEG05 retention model (Live_Demo, Assumptions, SEG05_Rate_Build, README), live formulas, no hidden sheets, reconciled to Python |
| `dashboard/portfolio_monitor.html` | Static Plotly monitor, executive view first (portfolio position, priority risks, segments, financial impact, actions); technical, commercial and remediation views; every panel badged observed, model, scenario or proposed |
| `src/` | Pipeline by step (S02 to S24) |
| `config/` | `analysis_config.yaml` (seed, splits, caps) and `assumptions.yaml` (all synthetic loadings) |
| `outputs/` | Tables, charts, key results, evidence log |
| `tests/`, `sql/` | Tests for data, scenarios, consistency across outputs and wording rules; two SQL reconciliation checks |

## Method in one pass

1. **Data (S02 to S05).** Lineage and hashes, 15 logged exceptions, exact claims reconciliation, cohorts (validated 2003, exploratory 2004), metric dictionary. Gate G1.
2. **Diagnosis and models (S06 to S09).** Concentration, 2003 to 2004 review, channel and region entanglement, Poisson and Gamma GLMs validated on held-out policyholders (grouped by policyholder, not policy). Gate G2: conditional pass; about 2.5% deviance explained.
3. **Technical pricing (S10 to S12).** Model-free tariff test, required premium under synthetic loadings, 12 premium-weighted tree segments with credibility blending and bootstrap intervals, weighted prioritisation. Gate G3.
4. **Remediation and scenarios (S13 to S15).** Five interventions with ten fields each; four scenarios on a 36-cell engine with retention, adverse selection and stranded expense; exact profit bridge; 21 sensitivities, conditional simulation, break-evens; Gate G4 by a pre-set rule. S22 challenges the calibration; S23 adds the rate ladder and threshold stress; S24 refits models and tree on development policyholders only and evaluates on untouched validation policyholders, tests a slope adjustment, and stacks adverse assumption bundles.
5. **Leadership and monitoring (S16 to S18).** Simulated operating model, dashboard with KPI thresholds and credibility rules, UK travel transfer with FCA and legislation references checked on 2026-10-22.
6. **Deliverables (S19 to S21).** Workbook, deck, papers.

## Run it

```bash
pip install -r requirements.txt     # plus: npm install pptxgenjs, and LibreOffice for the workbook check
make all                            # phases A to F, roughly 20 to 30 minutes (S24 repeated splits dominate)
make test
```

Phases can run separately (`make phaseC`), and every step runs alone (`python3 -m src.glm_modelling.step09_models`). Full beginner guide with a command for every step: `docs/how_to_run.md`. Change a value in `config/assumptions.yaml` and re-run phases C to F to refresh everything. Seed 20261022.

## What I would not claim

- Paid-to-date is not ultimate, and there is no exposure or reserve data, so frequency is per policy record and every cost is a paid-basis proxy.
- The cost model separates risk weakly, so results guide segment decisions, not individual prices.
- Interval estimates cover claims-experience noise, not model-parameter uncertainty.
- Stability across repeated splits is not adequacy: the splits come from one year and overlap, and the technical rate indication is sensitive to claims, development and expense assumptions. The financial benefit of repricing is additionally sensitive to retention and adverse selection.
- No pilot has been run. The roadmap, timings and owners are proposals.
- The simulation is conditional on assumed ranges. It is not a probability forecast. Adverse selection and profitability are scenario conclusions. Earned exposure and ultimate claims are missing. Claims occurrence dates exist; exposure and development dates do not.
- Age and disability rating exceptions, and whether renewal-price rules apply to travel, were not verified.

## Data and licence

Raw files in `data/raw/` come from CASdatasets (Dutang and Charpentier), supplied as CSV with SHA-256 sums. They are anonymised public data; check the CASdatasets licence before making this repository public or redistributing the files. Code is for case-study use.

## How this was built

AI-assisted analytical work directed through iterative business and technical review. I set the questions, scope and assumptions and reviewed the outputs and conclusions. The code was written by the AI and checked through automated tests and cross-checks. All code, tests and generated outputs are in the repository.
