# Portfolio remediation case study: French motor book

A worked example of how I would take an under-performing motor book from raw data to a management decision: reconcile the data, diagnose the claims, build technical prices, test whether the tariff matches cost, compare remediation options with their commercial effects, and set up the monitoring that would tell us whether it worked. It uses the public CASdatasets `fremotor1` data (version a), and it is written as interview preparation for a Senior Underwriter / Actuarial Analyst (Portfolio Management Specialist) role.

**Read this first.** The data are real but anonymised and public. Every commercial value (commission, expenses, margin, development, retention, adverse selection, channel terms) is a synthetic assumption, labelled as such, and nothing here is a fact about Allianz. Scenario results are forecasts, not observed performance. No remediation was implemented, no elasticity was measured, and no stakeholder took part or approved anything.

## The answer in brief

| Question | Result |
|---|---|
| Is the book mispriced on average? | Roughly adequate on illustrative loadings (indication about -6%), with little margin of safety: it breaks even at about 1.07x modelled claims. |
| Where is the problem? | Dispersion. Premium rises about 9x from the lowest to the highest decile; cost rises about 5.6x. Segment indications range from -40% to +100%. |
| What can we act on? | Of 12 segments, one increase and three decreases pass a reliability screen. The decreases flip sign if claims run 10% higher, so they are held. |
| Recommendation | Phased increase of up to 15% in one segment (3,072 policies), after a fair value check. No unconditional rate cuts. Further segments only when triggers are met. |
| Why not the bigger option? | A blended plan has a higher point estimate but only 39% of its price change sits in reliable segments. It is held as a staged option. The threshold is a judgement and the paper says so. |
| What breaks it? | Severe stress (claims +35%, large losses doubled) loses money under every option; rate does not protect against that. |

Numbers above come from `outputs/reports/key_results.json`; the papers regenerate from it.

## What is in the repository

| Path | Contents |
|---|---|
| `docs/executive_recommendation.md` | Decision paper (start here) |
| `docs/` | Charter, evidence chronology, data quality, assumptions, claims diagnosis, model validation, pricing adequacy, remediation strategy, commercial impact, risks, governance and RACI, UK travel transfer, limitations, requirements matrix |
| `presentation/portfolio_remediation_deck.pptx` | 10 slides plus 4 appendix slides |
| `excel/portfolio_remediation_model.xlsx` | Editable underwriting model with live formulas, recalculated in LibreOffice and reconciled to Python |
| `dashboard/portfolio_monitor.html` | Static Plotly monitor: executive, technical, commercial, remediation views, every panel badged observed, model, scenario or proposed |
| `src/` | Pipeline by step (S02 to S21) |
| `config/` | `analysis_config.yaml` (seed, splits, caps) and `assumptions.yaml` (all synthetic loadings) |
| `outputs/` | Tables, charts, key results, evidence log |
| `tests/`, `sql/` | 31 tests, two SQL reconciliation checks |

## Method in one pass

1. **Data (S02 to S05).** Lineage and hashes, 15 logged exceptions, exact claims reconciliation, cohorts (validated 2003, exploratory 2004), metric dictionary. Gate G1.
2. **Diagnosis and models (S06 to S09).** Concentration, 2003 to 2004 review, channel and region entanglement, Poisson and Gamma GLMs validated on held-out policyholders (grouped by policyholder, not policy). Gate G2: conditional pass; about 2.5% deviance explained.
3. **Technical pricing (S10 to S12).** Model-free tariff test, required premium under synthetic loadings, 12 premium-weighted tree segments with credibility blending and bootstrap intervals, weighted prioritisation. Gate G3.
4. **Remediation and scenarios (S13 to S15).** Five interventions with ten fields each; four scenarios on a 36-cell engine with retention, adverse selection and stranded expense; exact profit bridge; 19 sensitivities, Monte Carlo, break-evens; Gate G4 by a pre-set rule.
5. **Leadership and monitoring (S16 to S18).** Simulated operating model, dashboard with KPI thresholds and credibility rules, UK travel transfer with FCA and legislation references checked on 2026-10-22.
6. **Deliverables (S19 to S21).** Workbook, deck, papers.

## Run it

```bash
pip install -r requirements.txt     # plus: npm install pptxgenjs, and LibreOffice for the workbook check
make all                            # phases A to F, about 6 minutes
make test
```

Phases can run separately (`make phaseC`). Change a value in `config/assumptions.yaml` and re-run phases C to F to refresh everything. Seed 20261022.

## What I would not claim

- Paid-to-date is not ultimate, and there is no exposure or reserve data, so frequency is per policy record and every cost is a paid-basis proxy.
- The cost model separates risk weakly, so results guide segment decisions, not individual prices.
- Interval estimates cover claims-experience noise, not model-parameter uncertainty.
- The Monte Carlo uses synthetic distributions and is not a probability forecast.
- Age and disability rating exceptions, and whether renewal-price rules apply to travel, were not verified.

## Data and licence

Raw files in `data/raw/` come from CASdatasets (Dutang and Charpentier), supplied as CSV with SHA-256 sums. They are anonymised public data; check the CASdatasets licence before making this repository public or redistributing the files. Code is for case-study use.
