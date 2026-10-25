import numpy as np, pandas as pd
import pytest
from src.common import assumptions
from src.commercial_scenarios.engine import run_cells, summarise, bridge, params
from src.commercial_scenarios.step14_scenarios import load_cells, scenario_defs


@pytest.fixture(scope="module")
def setup(root):
    pol, cells = load_cells(); seg = pd.read_csv(root / "outputs/tables/s12_segment_priorities.csv"); AS = assumptions()
    return cells, scenario_defs(AS, seg), AS


@pytest.mark.parametrize("over", [{}, dict(elasticity=1.5, adverse_selection=0.5), dict(level=1.35, delay_months=6), dict(r0=0.7, stranded=1.0), dict(savings_rate=0.05)])
def test_identities_hold_under_any_parameters(setup, over):
    cells, defs, AS = setup; P = params(AS, **over)
    base = run_cells(cells, {}, defs["1 No action"]["comm"], {**P, "realisation": 1.0})
    for k, d in defs.items():
        r = run_cells(cells, d["intended"], d["comm"], {**P, "realisation": d["real"]}, k); s = summarise(r)
        assert abs(s["margin"] - (s["premium"] - s["claims"] - s["commission"] - s["variable"] - s["fixed"])) < 1e-6
        assert abs(s["combined_ratio"] - (1 - s["margin_pct"])) < 1e-9
        assert (r.retention >= P["min_ret"] - 1e-12).all() and (r.retention <= P["max_ret"] + 1e-12).all()
        b = bridge(base, r, {**P, "realisation": d["real"]}, defs["1 No action"]["comm"], d["comm"])
        assert abs(b["residual_check"]) < 1e-6


def test_no_action_is_neutral_and_claims_level_hurts(setup):
    cells, defs, AS = setup; P = params(AS)
    a = summarise(run_cells(cells, {}, defs["1 No action"]["comm"], P)); b = summarise(run_cells(cells, {}, defs["1 No action"]["comm"], {**P, "level": 1.1}))
    assert b["margin"] < a["margin"] and b["premium"] == a["premium"]


def test_zero_change_full_retention_reconciles_to_required_premium(setup, root):
    cells, defs, AS = setup
    pol = pd.read_parquet(root / "data/processed/technical_pricing_2003.parquet")
    P = params(AS, r0=1.0, max_ret=1.0); s = summarise(run_cells(cells, {}, defs["1 No action"]["comm"], P))
    pr = AS["pricing"]; Lt = pr["commission_rate"] + pr["variable_expense_rate"] + pr["target_margin"]
    A, req = pol.basis_premium.sum(), pol.required_blended.sum()
    assert abs(s["margin"] - ((1 - Lt) * (A - req) + pr["target_margin"] * A)) < 1


def test_fairness_cap_respected_by_selected_scenarios(setup):
    cells, defs, AS = setup; cap = AS["fairness"]["max_annual_increase"]
    for k in ("3 Targeted repricing", "4 Blended remediation"):
        assert max(abs(v) for v in defs[k]["intended"].values()) <= cap + 1e-12


def test_no_savings_in_base_case(setup):
    cells, defs, AS = setup
    r = run_cells(cells, defs["4 Blended remediation"]["intended"], defs["4 Blended remediation"]["comm"], params(AS, realisation=0.9))
    assert r.savings.abs().sum() == 0


def test_gate_g4_selection_follows_rule(results):
    g = pd.DataFrame(results["S15"]["gate_G4_table"]); el = g[g.eligible]
    assert results["S15"]["selected_strategy"] == el.sort_values("mc_p10", ascending=False).iloc[0].strategy
