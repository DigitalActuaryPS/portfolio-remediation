"""Run the pipeline in dependency order. `python -m src.run_all --phase A` (or B..F, or all)."""
import argparse, importlib, time, shutil
from src.common import EVD, REP, TAB

PHASES = {
    "A": ["src.data_validation.step02_inventory", "src.data_validation.step03_quality", "src.data_preparation.step04_reconcile", "src.data_preparation.step05_metrics"],
    "B": ["src.portfolio_analysis.step06_baseline", "src.claims_analysis.step07_claims", "src.portfolio_analysis.step08_channel_factors", "src.glm_modelling.step09_models", "src.glm_modelling.step09b_factor_value"],
    "C": ["src.technical_pricing.step10_premium_structure", "src.technical_pricing.step11_technical_pricing", "src.model_challenge.step22_model_challenge", "src.remediation.step12_prioritise"],
    "D": ["src.remediation.step13_interventions", "src.commercial_scenarios.step14_scenarios", "src.commercial_scenarios.step15_stress", "src.commercial_scenarios.step23_rate_ladder", "src.model_challenge.step24_honest_validation"],
    "E": ["src.remediation.step16_operating_model", "src.reporting.step17_dashboard", "src.remediation.step18_uk_travel"],
    "F": ["src.reporting.step19_excel", "src.reporting.step20a_exhibits", "src.reporting.step20_deck", "src.reporting.step22_interview_deck", "src.reporting.step21_docs", "src.reporting.step23_verification_report"],
}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--phase", default="all"); a = ap.parse_args()
    phases = list(PHASES) if a.phase == "all" else [a.phase.upper()]
    if "A" in phases:
        for f in [EVD / "evidence_log.jsonl", REP / "key_results.json", TAB / "validation_checks.csv"]:
            f.unlink(missing_ok=True)
    for ph in phases:
        for mod in PHASES[ph]:
            t0 = time.time(); importlib.import_module(mod).run(); print(f"  [{ph}] {mod} {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
