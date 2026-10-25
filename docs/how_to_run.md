# How to run the project, one step at a time

Written for someone new to GitHub and to this repo.

## One-time setup

1. Install Python 3.13. In a terminal, go to the project folder (`cd portfolio-remediation`).
2. `python3 -m pip install -r requirements.txt`
3. Only for phase F: Node.js with `npm install pptxgenjs`, and LibreOffice (it recalculates the Excel file).

## Run everything, or one phase

| Command | What it does |
|---|---|
| `make all` | Phases A to F in order (20 to 30 minutes) |
| `python3 -m src.run_all --phase A` | One phase only (A, B, C, D, E or F) |
| `make test` | The checks that numbers agree across outputs |

Phases depend on earlier ones. The outputs of every phase are already saved in `outputs/` and `data/processed/`, so you can start from any phase without running the earlier ones. If you change `config/assumptions.yaml`, re-run from phase C onwards.

## Run a single step (the best way to learn)

Each step is its own file. Run it with `python3 -m` and the path with dots instead of slashes. Read the file first; each one is short and ends with its checks.

| Phase | Command | What it does |
|---|---|---|
| A | `python3 -m src.data_validation.step02_inventory` | File lineage and hashes |
| A | `python3 -m src.data_validation.step03_quality` | Data quality checks, exception register |
| A | `python3 -m src.data_preparation.step04_reconcile` | Claims reconcile to policy file |
| A | `python3 -m src.data_preparation.step05_metrics` | Cohorts, banded rating factors, metric dictionary |
| B | `python3 -m src.portfolio_analysis.step06_baseline` | Portfolio baseline |
| B | `python3 -m src.claims_analysis.step07_claims` | Claims diagnosis, large-loss cap |
| B | `python3 -m src.portfolio_analysis.step08_channel_factors` | Channel and region factors |
| B | `python3 -m src.glm_modelling.step09_models` | Frequency and severity GLMs, held-out test |
| C | `python3 -m src.technical_pricing.step10_premium_structure` | Premium components and claims-testable basis |
| C | `python3 -m src.technical_pricing.step11_technical_pricing` | Required premium, segments, credibility |
| C | `python3 -m src.model_challenge.step22_model_challenge` | Calibration and repeated splits |
| C | `python3 -m src.remediation.step12_prioritise` | Segment prioritisation |
| D | `python3 -m src.remediation.step13_interventions` | Remediation options |
| D | `python3 -m src.commercial_scenarios.step14_scenarios` | Scenario engine (No action, Full, Targeted, Blended) |
| D | `python3 -m src.commercial_scenarios.step15_stress` | Sensitivities and simulation |
| D | `python3 -m src.commercial_scenarios.step23_rate_ladder` | SEG05 rate ladder |
| D | `python3 -m src.model_challenge.step24_honest_validation` | Honest-split validation (slowest) |
| E | `python3 -m src.remediation.step16_operating_model` | Operating model, triggers |
| E | `python3 -m src.reporting.step17_dashboard` | HTML monitor |
| E | `python3 -m src.remediation.step18_uk_travel` | UK travel transfer notes |
| F | `python3 -m src.reporting.step19_excel` | Excel model (needs LibreOffice) |
| F | `python3 -m src.reporting.step20a_exhibits` | Charts for the deck |
| F | `python3 -m src.reporting.step20_deck` | PowerPoint deck and notes (needs Node and pptxgenjs) |
| F | `python3 -m src.reporting.step22_interview_deck` | Separate 10-slide deck |
| F | `python3 -m src.reporting.step21_docs` | Markdown papers |
| F | `python3 -m src.reporting.step23_verification_report` | Verification report |

## Where to look after a step

- `outputs/tables/` CSV results, `outputs/charts/` PNG charts, `outputs/reports/key_results.json` every headline number.
- `outputs/evidence/evidence_log.jsonl` one line per step: what it checked and what it found.
- Read in this order to follow the story: `docs/executive_recommendation.md`, then the step files in phase order.

## GitHub basics for this repo

- **main** is the published version. **build/portfolio-remediation-case-study** is a working branch. A **pull request** (PR #1) asks to copy the branch into main. Until it is merged, main holds only the README and .gitignore.
- To publish: open the repo on GitHub, click Pull requests, open the PR, click Merge pull request. Anything you change after that goes on a new branch and a new PR.
- To get the code on your machine: `git clone https://github.com/DigitalActuaryPS/portfolio-remediation`, then `git checkout build/portfolio-remediation-case-study` until it is merged.
