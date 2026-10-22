# MASTER EXECUTION PROMPT
## Allianz Partners — Senior Actuarial Portfolio Remediation & Underwriting Transformation Case Study

### YOUR ROLE AND MANDATE

Act as a multidisciplinary team comprising:

1. **Chief General Insurance Actuary (FIA/FCAS level)** — responsible for actuarial methodology, statistical credibility, claims analysis, technical pricing and uncertainty.
2. **Head of Portfolio Underwriting** — responsible for portfolio profitability, underwriting strategy, risk appetite and commercial decisions.
3. **Portfolio Remediation Programme Director** — responsible for coordinating workstreams, prioritising interventions, governance and execution.
4. **Senior Insurance Data Scientist / Analytics Engineer** — responsible for SQL, Python, reproducibility, modelling, data validation and dashboards.
5. **Insurance Commercial Finance Specialist** — responsible for premium adequacy, commissions, expenses, margins and profitability forecasts.
6. **Executive Management Consultant** — responsible for constructing a persuasive, evidence-based presentation for senior underwriting leadership.

You are responsible for **executing an end-to-end insurance portfolio remediation project within the GitHub repository you have already created and can access**.

This must be a complete, technically rigorous, commercially realistic, documented and interview-ready project.

**Do not produce just a project plan, analysis recommendations or pseudocode. Execute the analysis, create the required code and artefacts, run the validations, document the findings, and commit the results to GitHub.**

The final result must demonstrate the capabilities expected from a Senior Underwriter / Actuarial Analyst – Portfolio Management Specialist at Allianz Partners.

---

# PART 1 — BUSINESS CONTEXT

## 1.1 The role being targeted

**Company:** Allianz Partners  
**Employing entity:** AWP Assistance UK Ltd  
**Position:** Senior Underwriter / Actuarial Analyst – Portfolio Management Specialist  
**Job ID:** 105213  
**Reporting line:** Head of Travel Underwriting for the European Hub

The central responsibilities are:

- Lead portfolio remediation initiatives with an initial focus on UK travel insurance.
- Investigate technical portfolio deterioration and inadequate underwriting returns.
- Identify rate inadequacy, shifts in risk mix and weaknesses in rating factors.
- Analyse profitability at both portfolio and commercial partner levels.
- Collaborate with Pricing, Actuarial, Claims, Reserving, Product and Distribution.
- Review tariff and negotiated-rate portfolio performance.
- Quantify required remedial actions and forecast their financial impact.
- Analyse commercial margins and support annual business planning.
- Maintain transparency on assumptions affecting claims and reserving.
- Develop robust portfolio monitoring and management reporting.
- Recommend technically defensible and commercially sustainable actions.
- Communicate clear findings and proposals to senior management.

**Our project must demonstrate these capabilities explicitly.**

## 1.2 Interview requirement

The candidate has been asked to present a case study showing technical capabilities in approaching complex insurance scenarios. The employer has stated that the tool is indifferent and Excel is acceptable.

Therefore, this must not become a data science exercise whose main achievement is building a predictive model.

The objective is to demonstrate:

**Data → Diagnosis → Root Causes → Technical Pricing → Remediation Options → Commercial Impact → Management Decision → Implementation → Monitoring.**

Think like the person accountable for improving the portfolio's underwriting performance.

## 1.3 Proposed case title

**Portfolio Profitability and Remediation: A Data-Driven Underwriting Strategy to Restore Rate Adequacy and Sustainable Margins**

Use a French motor insurance portfolio as the analytical case, but demonstrate how the framework transfers to Allianz Partners' UK travel insurance business.

Clearly state that this is independent public-data research, not an analysis of Allianz's own portfolio.

---

# PART 2 — DATA AND KNOWN CONSTRAINTS

## 2.1 Datasets

Use Version A of the CASdatasets French motor insurance portfolio:

- `fremotor1prem0304a` — premiums and policy risk characteristics.
- `fremotor1freq0304a` — policy-year claim counts by coverage.
- `fremotor1sev0304a` — claim-level payment information.

The files may exist as `.rda` or `.csv`.

Official source documentation:

https://dutangc.github.io/CASdatasets/reference/fremotorclaim.html

Inspect the existing repository and available working files first.

If CSV files are available, use them directly. Otherwise, convert the RDA files programmatically using appropriate Python packages. Do not require the user to install R or Python locally.

If the source files are absent, inspect the official repository for authorised access or clearly identify what the user must provide. Never silently substitute a different dataset.

## 2.2 Preliminary audit findings

A prior feasibility audit identified approximately:

| Dataset | Records |
|---|---:|
| Premium | 51,949 |
| Frequency | 64,234 |
| Severity | 9,246 |

Important preliminary findings:

- Claims counts reconcile between frequency and severity records.
- The 2003 premium and frequency policy-year populations are nearly aligned, subject to several duplicate and unmatched records.
- In 2004, approximately 12,288 frequency policy-year records lack corresponding premium records.
- There are duplicated premium policy-year keys requiring interpretation.
- Marital status and occupation have substantial missingness.
- Recorded claim payments are significantly concentrated in TPL and larger claims.
- There are genuine claims occurrence dates covering 2003–2004.

**These are prior findings, not an instruction to hard-code results. Independently reproduce and verify every figure before reporting it.**

Investigate whether different records represent different vehicles, coverages, transactions or genuinely duplicated observations.

Never remove, aggregate or select duplicate records without a documented rationale.

## 2.3 Crucial actuarial limitations

The data does not provide:

- Reliable policy inception and expiry dates.
- Known earned exposure durations.
- Claim reporting dates.
- Claim payment transaction dates.
- Development triangles.
- Ultimate incurred claim amounts.
- Complete IBNR information.
- Commission and operating expenses.
- Actual historical price-change information.
- Observed policy retention response to repricing.
- Real Allianz travel-insurance information.

Premiums are described as annual-basis amounts. Claim `Payment` values must not automatically be treated as ultimate claims.

Consequently:

1. Do not claim that annual premiums are earned premiums without justification.
2. Do not label paid claims divided by annual premium as a validated ultimate earned loss ratio.
3. Do not estimate genuine IBNR from information that does not exist.
4. Do not invent claims reporting or development dates.
5. Do not fabricate observed historical deterioration.
6. Do not treat raw claim-event counts by month as exposure-adjusted seasonality.
7. Do not claim to have measured historical price elasticity.
8. Do not interpret statistical associations as established operational or causal root causes.
9. Do not present hypothetical commercial partners as real identified clients.
10. Do not claim that financial remediation has actually been implemented.

Where necessary, create an explicitly **illustrative forward-looking commercial scenario** and state its assumptions.

The solution must always distinguish:

- Observed data.
- Derived metrics.
- Model predictions.
- External evidence.
- Synthetic assumptions.
- Forecast outcomes.
- Unsupported or unidentifiable quantities.

This separation must be visible in the documentation and the presentation.

---

# PART 3 — DEFINE THE COMMERCIAL MANDATE

Before modelling, create the business scenario.

Assume the Head of Underwriting has commissioned a review because of concerns that:

- Some policy segments may be inadequately priced.
- Claims payments appear concentrated in certain coverages.
- Distribution channels may have different risk compositions and profitability.
- Current pricing may not accurately reflect material rating characteristics.
- Portfolio profitability could potentially be improved through targeted underwriting actions.

**These are hypotheses requiring investigation, not pre-established conclusions.**

Management wants answers to six questions:

1. Is the analytical data reliable?
2. Where is risk cost concentrated, and which differences are statistically credible?
3. Are actual premiums consistent with technically modelled claims costs, allowing for data limitations?
4. Which portfolio segments would be candidates for remedial action?
5. Which actions provide the best expected financial outcome with acceptable commercial disruption?
6. What controls, stakeholders and monitoring would be needed to execute the recommended strategy?

Create:

- A formal project charter.
- Commercial problem statement.
- Objectives and scope.
- Success criteria.
- Key assumptions.
- Constraints and exclusions.
- Stakeholder responsibilities.
- Initial project risk register.
- Technical and commercial decision gates.

Avoid deciding the final intervention before performing the diagnosis.

---

# PART 4 — EXECUTE THE PROJECT CHRONOLOGICALLY

For every step below:

1. State the business objective.
2. Perform the actual analysis.
3. Save reproducible code and outputs.
4. Record the validation checks.
5. Record findings and outstanding issues.
6. Explain the underwriting implications.
7. State what decision is required.
8. Update the chronological evidence log.
9. Commit the completed work to GitHub.

Maintain clear separation between completed, partially completed, blocked and proposed work.

## PHASE A — DATA GOVERNANCE AND RELIABILITY

### STEP 1: Repository and environment audit

Inspect the existing GitHub repository.

Identify:

- Existing files and code.
- Branch structure.
- Dependencies.
- Available execution environment.
- Data availability.
- Previous analysis, if any.
- Current documentation.

Preserve useful work.

Create a reproducible Python environment, dependency specification and clear execution commands.

Do not overwrite existing code without inspecting it.

Respect dataset licensing before committing source data to a public repository. Do not commit credentials, tokens or confidential information.

**Output:** Environment setup, repository structure and execution instructions.

### STEP 2: Source inventory and data dictionary

For all three datasets, calculate:

- Number of records and columns.
- Unique policy IDs.
- Records by year.
- Column types.
- Missing-value rates.
- Valid category values.
- Numerical distributions.
- Zero and negative values.
- Claim and premium totals.
- Potential identifiers and join keys.

Create a complete data dictionary.

Determine the actual grain of every table.

Preserve policy IDs as strings.

Calculate source-file hashes and maintain data lineage.

**Control:** Ensure transformations cannot silently change policy, premium or claim totals.

### STEP 3: Data-quality investigation

Perform comprehensive checks:

- Missing and invalid rating factors.
- Inconsistent categorical values.
- Duplicated policy-year records.
- Duplicated claim records.
- Unusual premium values.
- Zero or negative claims payments.
- Extreme claim amounts.
- Invalid claim dates.
- Coverage mismatches.
- Potential multi-vehicle policies.
- Premium component reconciliation.

Investigate missingness by year, channel and policy characteristics.

Do not automatically drop the records with missing marital status or occupation, as that could produce selection bias.

Develop documented treatments and sensitivity tests.

**Output:** Formal data-quality report and exception register.

### STEP 4: Reconcile premiums, frequency and severity

This is a mandatory technical control.

Reconcile:

- Claim counts from `freq` to claim records in `sev`.
- Claims by policy ID, year and coverage.
- Premium records by policy-year.
- Component premiums to total premium.
- Matched and unmatched policy-year populations.
- Premium totals before and after joins.
- Claim counts and payments before and after joins.

Prevent many-to-many joins from multiplying premiums or claims.

Investigate the 2004 population mismatch separately.

Establish at least:

- A complete raw-source population.
- A validated 2003 analytical cohort.
- A matched 2004 exploratory cohort.
- An unmatched 2004 exception cohort.

Assess whether the matched 2004 cohort is selectively different from the unmatched cohort.

Calculate the share of premiums, claims and risk characteristics potentially affected by exclusions.

**GATE G1:** Do not authorise portfolio-level pricing conclusions until the population and metric definitions are defensible.

If a full reconciliation is impossible, continue with an explicitly limited 2003 or matched-cohort analysis and report the restriction.

### STEP 5: Measurement and accounting controls

Clearly define:

- Recorded annual premium.
- Claims count per recorded policy-year.
- Observed claim payments.
- Average observed payment.
- Claims payment per recorded policy-year.
- Premium per recorded policy-year.
- Technical expected loss cost.
- Indicative payment-to-premium ratio, if used.
- Conditional technical rate adequacy.
- Scenario underwriting margin.

Distinguish an annual policy-year proxy from true annualised exposure.

If a policy may cover multiple vehicles, document the implications.

Do not use an exposure offset of one and describe the result as a fully exposure-adjusted insurance frequency model without qualification.

**Output:** Approved metric dictionary and accounting-basis limitations.

---

## PHASE B — PORTFOLIO DIAGNOSIS

### STEP 6: Baseline portfolio assessment

Perform a complete descriptive analysis for 2003, with a controlled review of 2004.

Investigate:

- Portfolio composition.
- Premium distribution.
- Claims count distribution.
- Payments by coverage.
- Policy and vehicle risk characteristics.
- Distribution-channel composition.
- Geographic exposure.
- Large claims.
- Concentration of claim payments.

Produce clear exhibits showing where claims costs are concentrated.

Compare policy mix across available categories.

Ensure all chart totals reconcile to the analytical cohort.

**Do not assume that high claims costs imply inadequate pricing.**

### STEP 7: Claims-cost and root-cause diagnosis

Investigate the six claims guarantees:

- Damage.
- Fire.
- Other.
- Theft.
- Third-party liability (TPL).
- Windscreen.

For each coverage, calculate:

- Claim counts.
- Payment totals.
- Mean and median observed payment.
- Percentiles.
- Large-payment concentration.
- Contribution to total payments.
- Differences by available policy characteristics.

Perform large-loss analysis, including sensitivity to the top 1% and 5% of observed payments, where appropriate.

Investigate:

- Whether cost concentration is driven by the number of claims or payment severity.
- Whether risk groups have materially different observed payment distributions.
- Whether concentration persists after accounting for available risk factors.
- Whether channel differences reflect composition.

Carefully distinguish observed coverage and risk characteristics from genuine accident-cause information.

The dataset does not establish fraud, litigation, claims-handling inefficiency or supplier cost issues.

Where root causes cannot be identified, create a proposed Claims investigation, specifying the additional data required.

**Output:** Claims diagnostics, hypotheses, confidence assessments and recommended investigations.

### STEP 8: Distribution-channel and rating-factor analysis

Analyse available channels A, B and L.

Evaluate:

- Policy mix.
- Recorded premiums.
- Claims counts.
- Claims payments.
- Coverage composition.
- Risk characteristics.
- Potential channel differences after risk adjustment.

Investigate major rating variables, including:

- Driver age.
- Driver gender, subject to appropriate legal and fairness considerations.
- Bonus-malus.
- Vehicle age.
- Vehicle power and class.
- Vehicle usage.
- Garage.
- Area and region.
- Payment frequency.
- Other credible variables.

Avoid inferring causality from raw segment comparisons.

Develop a risk-adjusted view before making commercial recommendations.

**Output:** Segment heatmaps, risk-cost comparisons and channel review.

### STEP 9: Actuarial modelling and validation

Develop suitable statistical models of observed claims occurrence/count and payment amounts, acknowledging the incomplete exposure basis.

Potential approaches include:

- Poisson GLM.
- Negative binomial, if appropriate.
- Frequency classification or count models.
- Gamma or lognormal positive payment severity models.
- Alternative sensitivity models where distributions require them.

Do not force a textbook GLM if its assumptions are unsuitable.

Investigate:

- Overdispersion.
- Zero inflation where relevant.
- Large-loss influence.
- Missing data.
- Coefficient stability.
- Interactions.
- Nonlinear risk relationships.
- Credibility of individual segments.
- Model calibration.
- Actual-to-expected ratios.
- Predictive error and bias.
- Statistical uncertainty.

Use grouped training/test separation by `IDpol`, so records from the same policy do not leak across validation partitions.

Additional grouped cross-validation may be used.

Do not call the validation chronological or out-of-time unless the data genuinely support it.

Compare simple baseline models with more complex alternatives.

Prefer an interpretable model that can support a defendable underwriting decision.

**Output:** Model validation report, reproducible scoring code, model diagnostics and technical loss-cost estimates.

**GATE G2:** Confirm model quality and the limits on what its output represents.

---

## PHASE C — TECHNICAL RATE ADEQUACY

### STEP 10: Investigate existing premium structure

Examine actual premium components and their relationships with observed risk characteristics.

Evaluate:

- Premium differences by segment.
- Premium variation by channel.
- Rating relativities implicit in actual premiums.
- Cover-specific premium availability.
- Whether mappings between claims guarantees and premium components are supportable.

Do not arbitrarily allocate premium components to claim guarantees.

Understand the distinction between a technically high-risk customer and an underpriced customer.

### STEP 11: Construct conditional technical pricing

Create a transparent pricing model:

Expected annual claims cost, where supportable, plus:

- Illustrative claims cost adjustment for incomplete ultimate information.
- Fixed underwriting expenses.
- Variable expenses.
- Commission.
- Target underwriting margin.

A simplified pricing equation may be:

Required Premium = (Expected Claims Cost + Fixed Expenses) / (1 − Commission Rate − Variable Expense Rate − Target Margin)

Ensure the bases and units are consistent.

Because ultimate losses and exposure durations are unavailable, label the results **conditional technical pricing indications**.

Evaluate:

- Existing annual premiums versus modelled technical indications.
- Indicated changes by segment.
- Premium shortfalls and surpluses under assumptions.
- Financial materiality.
- Sensitivity to missing exposure and claims valuation.
- Uncertainty and statistical credibility.

Do not report a final real-world rate indication without highlighting the material uncertainty.

### STEP 12: Prioritise remediation opportunities

Develop a formal prioritisation approach combining:

- Technical rate gap.
- Estimated financial opportunity.
- Portfolio volume.
- Reliability of the result.
- Claims concentration.
- Commercial importance.
- Feasibility of intervention.
- Customer fairness.
- Execution risks.

Produce a ranked list of the largest **credible** remediation opportunities.

A segment should not be prioritised solely because it has the highest raw claim severity or indicated rate increase.

**GATE G3:** Select the segments justified for detailed remediation scenario analysis.

---

## PHASE D — UNDERWRITING REMEDIATION AND COMMERCIAL STRATEGY

### STEP 13: Design competing interventions

Consider the following actions:

**A. Targeted repricing**
- Adjust material deficiencies.
- Phase increases where necessary.
- Avoid indiscriminate across-the-board repricing.

**B. Rating structure refinement**
- Review technical relativities.
- Consider interactions.
- Assess complexity, explainability and fairness.

**C. Portfolio mix management**
- Improve the mix of adequately priced business.
- Identify segments requiring underwriting review.
- Assess customer attrition and possible adverse selection.

**D. Distribution-channel intervention**
- Evaluate hypothetical commercial terms for channels.
- Consider commission renegotiation.
- Review channel-specific pricing or underwriting controls.

The observed channel codes are not proof of distinct contractual distributor relationships. Any invented commissions, contracts or named partners must be labelled as hypothetical.

**E. Claims interventions**
- Suggest targeted claims reviews.
- Large-loss management.
- Coverage or product review.
- Operational investigation.

Do not assume savings are realisable without supporting claims evidence.

Every action must have:

- Problem addressed.
- Technical justification.
- Expected impact.
- Commercial implications.
- Customer impact.
- Owner.
- Required approval.
- Implementation dependency.
- Residual risk.
- Monitoring KPI.

### STEP 14: Build the commercial scenario model

Create at least four scenarios:

1. **No action** — current hypothetical forward portfolio.
2. **Full technical repricing** — implementation of the indicated pricing corrections.
3. **Targeted repricing** — focus on the most material and credible deficiencies.
4. **Blended remediation** — targeted repricing, portfolio mix management and expense/commission interventions.

Create an editable assumptions panel.

Initial illustrative assumptions may include:

- Commission: 20%.
- Other variable expenses: 10%.
- Target underwriting margin: 5%.
- Multiple retention response assumptions.
- Alternative claims-cost and valuation adjustments.
- Different implementation rates.

These must be adjustable and independently stress-tested. They must not be described as facts about the source insurer.

Forecast:

- Premium.
- Retained business.
- Expected claims.
- Commissions.
- Expenses.
- Underwriting result.
- Combined ratio under clearly defined hypothetical accounting assumptions.
- Residual technical shortfall.
- Financial effect of each intervention.
- Uncertainty.

Recalculate claims costs based on the assumed retained risk mix, rather than treating premium increases as pure additional profit.

Explicitly distinguish scenario results from historical observed performance.

Create a quantified and reconciled profitability bridge.

### STEP 15: Scenario sensitivity and stress testing

Investigate:

- Higher claims costs.
- Model uncertainty.
- Extreme claims.
- Customer retention.
- Adverse selection.
- Lower-than-planned pricing implementation.
- Commission negotiations failing.
- Higher expense assumptions.
- Delays in remediation.

Estimate the break-even conditions for proposed actions where the model permits.

Provide:

- Base scenario.
- Downside scenario.
- Severe adverse scenario.
- Key sensitivities.
- Management contingency actions.

Do not select a strategy solely because it has the largest point-estimate profit.

**GATE G4:** Recommend the most defensible strategy after considering technical, commercial and execution risk.

---

## PHASE E — LEADERSHIP, IMPLEMENTATION AND MONITORING

### STEP 16: Develop the remediation operating model

Define a cross-functional remediation team.

Assign:

- Head of Underwriting — sponsor and approval authority.
- Portfolio Remediation Specialist — programme owner.
- Pricing — modelling and tariff implementation.
- Actuarial / Portfolio Monitoring — technical validation and performance measurement.
- Claims — claims-cost investigation.
- Reserving — ultimate claims and emerging experience.
- Finance — earnings and commercial planning.
- Distribution — channel economics and negotiation.
- Product — coverage and underwriting changes.
- Compliance — regulatory obligations and customer outcomes.
- BI/Data — controlled reporting.

Create:

- RACI matrix.
- Decision log.
- Risk register.
- Workstream tracker.
- Implementation plan.
- Approval workflow.
- Escalation rules.
- Dependencies.
- Progress reporting template.

This is a simulated corporate operating model, not evidence that real Allianz employees participated.

Demonstrate how a senior portfolio specialist leads an initiative instead of merely delivering calculations.

### STEP 17: Design the portfolio monitoring system

Build an interactive dashboard or professionally designed static HTML reporting package using suitable available tools.

Where feasible, use Plotly, Streamlit or another maintainable Python dashboard solution.

Do not claim a native Power BI file exists unless one has actually been created.

Include views for:

**Executive dashboard**
- Portfolio performance.
- Claims and premium metrics.
- Modelled profitability.
- Major risks.
- Remediation opportunities.

**Technical dashboard**
- Claim frequency proxies.
- Payment severity.
- Coverage mix.
- Actual versus expected.
- Rating factor segmentation.
- Technical rate adequacy under assumptions.

**Commercial dashboard**
- Channel comparison.
- Repricing scenarios.
- Retention assumptions.
- Projected underwriting results.
- Financial sensitivities.

**Remediation dashboard**
- Actions.
- Owners.
- Progress.
- Dependencies.
- Exceptions.
- Expected versus subsequently realised results, once real post-implementation data become available.

Clearly distinguish actual historical observations from proposed monitoring measures that require future data feeds.

Define KPI escalation thresholds and statistical credibility requirements.

### STEP 18: Transfer the framework to Allianz UK travel insurance

Create a dedicated translation of the methodology.

Map:

- Motor risk factors → destination, traveller characteristics, trip duration, medical risk and coverage.
- Motor claims guarantees → medical, cancellation, baggage and travel disruption.
- Motor channels → travel insurers' distribution partners and affinity arrangements.
- Motor tariffs → travel product-specific technical tariffs.
- Motor claims interventions → travel medical assistance networks, suppliers and coverage reviews.
- Motor portfolio monitoring → UK travel segment and partner monitoring.

Explain the additional data Allianz would need:

- Written and earned premiums.
- Policy inception and expiry.
- Exposure and trip dates.
- Historical tariffs and implemented rate changes.
- Partner identifiers and commercial contracts.
- Claim occurrence, report and payment dates.
- Case reserves and development snapshots.
- Ultimate claims estimates.
- Product coverage, benefits and limits.
- Commission and expenses.
- Renewal, retention and conversion experience.
- Claims handling and operational data.

Discuss appropriate consideration of FCA Consumer Duty, fair value, pricing practices, product governance, customer outcomes and applicable rating-factor restrictions. Verify current legal/regulatory references using authoritative FCA sources before citing them.

Do not claim access to internal Allianz underwriting guidelines.

---

# PART 5 — MANDATORY GITHUB PROJECT DELIVERABLES

Create a professional and navigable repository.

Suggested structure:

```text
portfolio-remediation-case-study/
│
├── README.md
├── pyproject.toml
├── requirements.txt
├── .gitignore
├── Makefile
│
├── data/
│   ├── raw/
│   ├── processed/
│   └── data_dictionary/
│
├── config/
│   ├── assumptions.yaml
│   └── analysis_config.yaml
│
├── src/
│   ├── data_validation/
│   ├── data_preparation/
│   ├── claims_analysis/
│   ├── portfolio_analysis/
│   ├── glm_modelling/
│   ├── technical_pricing/
│   ├── remediation/
│   ├── commercial_scenarios/
│   └── reporting/
│
├── sql/
│
├── tests/
│
├── outputs/
│   ├── charts/
│   ├── tables/
│   ├── models/
│   └── reports/
│
├── dashboard/
│
├── excel/
│
├── presentation/
│
├── docs/
│   ├── project_charter.md
│   ├── chronology_and_evidence.md
│   ├── data_quality_report.md
│   ├── assumptions_register.md
│   ├── claims_diagnosis.md
│   ├── model_validation.md
│   ├── pricing_adequacy.md
│   ├── remediation_strategy.md
│   ├── commercial_impact.md
│   ├── risk_register.md
│   ├── governance_and_raci.md
│   ├── uk_travel_transfer.md
│   ├── limitations.md
│   └── executive_recommendation.md
│
└── .github/
    └── workflows/
```

Adapt this to the existing repository rather than blindly recreating directories.

## Mandatory outputs

### 1. Reproducible actuarial analysis

Working scripts, processed data pipeline, documented assumptions, tests and validation reports.

### 2. Excel underwriting financial model

Produce a functional `.xlsx` workbook containing:

- Assumptions.
- Portfolio metrics.
- Technical indications.
- Segment prioritisation.
- Remediation scenarios.
- Commercial margin.
- Sensitivity testing.
- Executive outputs.
- Reconciliation and formula controls.

Use actual formulas and linked inputs wherever practical, not merely pasted final values.

### 3. Portfolio dashboard

Interactive or appropriately static reporting with transparent data sources and calculations.

### 4. Executive presentation

Create an attractive, senior-management-ready presentation, ideally in PowerPoint.

Target approximately 9–10 slides:

1. Executive summary and decision required.
2. Commercial context and scope.
3. Data controls and portfolio reliability.
4. Portfolio claims and risk diagnostics.
5. Pricing model and technical adequacy.
6. Underperforming segments and priorities.
7. Remediation strategies.
8. Commercial forecast and sensitivity.
9. Implementation, governance and monitoring.
10. UK travel application and final recommendation.

Include technical appendices.

All charts must contain real calculated values or clearly labelled illustrative scenario figures.

### 5. Complete chronological project evidence log

This is mandatory and particularly important.

For every completed action, record:

| Field | Requirement |
|---|---|
| Step ID | Chronological identifier |
| Objective | Why the work matters |
| Action | Exactly what was done |
| Code / file | Reproducible location |
| Validation | Checks performed |
| Result | Observed finding |
| Business meaning | Underwriting implication |
| Limitations | What cannot be inferred |
| Status | Done / partial / blocked |
| Decision gate | Pass / fail / conditional |
| Next action | Subsequent dependency |

Do not record something as completed unless the underlying work has actually run.

Do not invent stakeholder approvals.

### 6. Executive decision paper

Produce a standalone management recommendation answering:

- What is the principal technical concern?
- What evidence supports it?
- How reliable is the evidence?
- What are the proposed interventions?
- What financial impact is forecast?
- Which assumptions drive that result?
- What are the commercial risks?
- Who should execute the actions?
- What approvals are required?
- How should performance be monitored?

---

# PART 6 — QUALITY AND GOVERNANCE REQUIREMENTS

Create automated tests wherever practical.

Required checks include:

- Source record counts.
- Claim reconciliation.
- Join cardinality.
- Duplicate protection.
- Premium component reconciliation.
- No silent claim or premium loss.
- Scenario accounting identities.
- Consistent units and valuation bases.
- No invented exposure.
- No negative or impossible denominators.
- No model data leakage.
- No mislabelling of payment ratios as ultimate earned loss ratios.
- No unsupported historical trend claims.
- Consistency between analysis, workbook, dashboard and presentation.

Use a GitHub Actions workflow to execute at least the reproducibility and unit/smoke tests where technically feasible.

Make errors visible.

If a test fails, investigate and document it rather than suppressing it.

Prioritise valid, auditable financial reasoning over complexity.

---

# PART 7 — CONTINUOUS SELF-REVIEW AGAINST THE ALLIANZ ROLE

After each phase, check the project's relevance to the actual job specification.

Maintain a requirements-to-evidence matrix.

Include:

| Allianz capability | Required demonstration |
|---|---|
| Portfolio remediation | Prioritised actions and quantified business case |
| Technical underwriting | Defensible technical conclusions |
| Claims deterioration diagnosis | Coverage, frequency-proxy, severity and mix diagnostics, with evidence limits |
| Rating factors | Segmentation and model relativities |
| Tariff and non-tariff performance | Actual premium analysis and explicitly hypothetical negotiated business |
| Pricing collaboration | Technical indications and model validation |
| Client-level management | Channel analysis and illustrative commercial partner decision |
| Portfolio monitoring | Dashboard, KPI definitions and data controls |
| Annual planning | Financial forecast and margin analysis |
| Reserving collaboration | Transparency on ultimate-claims information requirements |
| Commercial judgement | Retention, commission, fairness and profitability trade-offs |
| Cross-functional leadership | Programme governance, RACI and workstream ownership |
| Management reporting | Clear executive recommendations |

If an element cannot be demonstrated using the data, say so and create a defensible future implementation framework.

Do not fabricate evidence just to tick a job-specification box.

---

# PART 8 — EXECUTION RULES

**You must autonomously execute this project within the resources available.**

Follow these operating rules:

1. Inspect the existing GitHub repository first.
2. Discover available files and tools.
3. Use the existing repository and preserve useful work.
4. Establish the data and business definitions before analysing profitability.
5. Execute phases in dependency order.
6. Run code and inspect the actual outputs.
7. Correct failed validations.
8. Document all material methodological decisions.
9. Update the chronological evidence log after each completed step.
10. Commit useful working increments to GitHub with descriptive commit messages.
11. Use an appropriate branch and pull-request workflow where supported.
12. Do not force-push or overwrite unrelated work.
13. Do not publish restricted data or sensitive information.
14. Continue through all feasible phases without repeatedly asking for confirmation.
15. If a critical input is unavailable, complete the independent workstreams and record the blocker precisely.
16. If a proposed calculation cannot be justified, do not perform it as though it were factual; provide the closest defensible alternative.
17. Never substitute invented numbers for analysis that should have been calculated.
18. Verify that generated Excel files, charts, reports and presentations open correctly.
19. Prefer a coherent, complete project over a collection of disconnected notebooks.
20. Keep the final project suitable for someone to review and reproduce independently.

**Do not stop after creating a README or roadmap. Do not stop after exploratory charts or GLM fitting. The project is only complete when the underwriting analysis is connected to a commercially defensible remediation decision and its governance plan.**

If execution limits prevent full completion, preserve and commit finished work, clearly distinguish pending tasks from completed tasks, and identify exact remaining actions.

---

# PART 9 — FINAL ACCEPTANCE CRITERIA

The project will be considered interview-ready only when:

- The source data and major reconciliation exceptions are documented.
- The analytical cohort and limitations are clear.
- Claims and portfolio risk are analysed in meaningful segments.
- Model outputs have been appropriately validated.
- Indicative technical rate adequacy is assessed on an explicitly qualified basis.
- Remediation opportunities are ranked by materiality and credibility.
- Multiple interventions have been evaluated.
- The commercial scenario model is internally consistent and sensitivity-tested.
- The final recommendation is justified.
- The implementation and governance responsibilities are defined.
- A monitoring system or monitoring blueprint is delivered.
- The executive presentation is polished and evidence-based.
- The difference between motor analysis and UK travel application is made explicit.
- Code, tests, model outputs and relevant deliverables are available in GitHub.
- The chronological project log reflects what was genuinely executed.

The final presentation must make the candidate appear capable of leading a portfolio remediation initiative, not simply conducting statistical analysis.

---

# PART 10 — WHAT YOU MUST REPORT AT THE END

After execution, produce a concise final project handover containing:

1. **GitHub repository URL and final branch/PR information.**
2. Summary of completed phases.
3. Most important observed actuarial findings.
4. Major data-quality issues and their disposition.
5. Technical rate adequacy results with qualifications.
6. Selected remediation strategy and why.
7. Commercial scenario results and uncertainty.
8. Deliverable file locations.
9. Test outcomes and remaining warnings.
10. Outstanding issues and additional data required.
11. Recommended speaking narrative for the Allianz interview.

Explicitly distinguish verified results from assumptions and forecasts.

### FINAL DIRECTION

Your mindset throughout must be:

**"I am the Senior Portfolio Remediation Specialist. I own the business problem, not merely the actuarial model. My responsibility is to identify technical weaknesses, quantify their financial consequences, recommend commercially sustainable underwriting interventions, coordinate delivery and establish controls to measure success."**

I want a project that would withstand scrutiny from:

- A Chief Actuary.
- A Head of Travel Underwriting.
- A Pricing Director.
- A Claims Director.
- A Commercial Distribution Director.

**Start by auditing the existing GitHub repository and source data. Then execute the complete work programme in chronological order, maintaining a rigorous evidence trail and committing the deliverables as they are completed.**
