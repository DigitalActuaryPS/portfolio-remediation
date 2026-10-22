import pandas as pd
from openpyxl import load_workbook
from pptx import Presentation


def test_workbook_matches_python_engine(root):
    wb = load_workbook(root / "excel/portfolio_remediation_model.xlsx", data_only=True); s = wb["Summary"]
    py = pd.read_csv(root / "outputs/tables/s14_scenario_summary.csv").set_index("scenario")
    for k, name in enumerate(py.index):
        assert abs(s.cell(11, 2 + k).value - py.loc[name, "margin"]) < 0.01
        assert abs(s.cell(6, 2 + k).value - py.loc[name, "premium"]) < 0.01


def test_workbook_has_live_formulas_and_no_errors(root):
    f = load_workbook(root / "excel/portfolio_remediation_model.xlsx"); v = load_workbook(root / "excel/portfolio_remediation_model.xlsx", data_only=True)
    n = sum(1 for ws in f for r in ws.iter_rows() for c in r if isinstance(c.value, str) and c.value.startswith("="))
    assert n > 2000
    assert not [c.coordinate for ws in v for r in ws.iter_rows() for c in r if isinstance(c.value, str) and c.value.startswith("#")]


def test_dashboard_deck_and_paper_share_headline_numbers(root, results):
    pm = results["S11"]["portfolio"]; mv = results["S14"]["margin_vs_no_action"]["3 Targeted repricing"]
    ind, gain = f"{pm['indication_model']:+.1%}", f"{mv/1000:+.0f}k"
    html = (root / "dashboard/portfolio_monitor.html").read_text()
    deck = " ".join(sh.text_frame.text for sl in Presentation(str(root / "presentation/portfolio_remediation_deck.pptx")).slides for sh in sl.shapes if sh.has_text_frame)
    paper = (root / "docs/executive_recommendation.md").read_text()
    for name, txt in (("dashboard", html), ("deck", deck)):
        assert ind in txt and gain in txt, name
    assert ind in paper and results["S15"]["selected_strategy"][2:] in paper


def test_dashboard_is_self_contained_and_badged(root):
    h = (root / "dashboard/portfolio_monitor.html").read_text()
    assert "<script src=" not in h and h.count('<section class="card') == h.count('class="badge"')
    assert "No post-implementation data exist" in h


def test_deck_has_nine_main_slides_with_six_part_notes(root):
    sl = list(Presentation(str(root / "presentation/portfolio_remediation_deck.pptx")).slides)
    main = [x for x in sl if x.has_notes_slide and "Main message" in x.notes_slide.notes_text_frame.text]
    assert len(main) == 9 and sl[:9] == main
    for x in main:
        t = x.notes_slide.notes_text_frame.text
        assert all(p in t for p in ("Spoken explanation", "Business interpretation", "Transition", "Likely panel challenge", "Accurate response"))
    assert all(any(sh.has_text_frame and sh.text_frame.text == "APPENDIX" for sh in x.shapes) for x in sl[9:])


def test_ladder_reconciles_to_scenario_engine_and_deck(root, results):
    lad = pd.read_csv(root / "outputs/tables/s23_rate_action_ladder.csv")
    assert abs(lad.iloc[3].incremental_margin - results["S14"]["margin_vs_no_action"]["3 Targeted repricing"]) < 1.0
    assert (lad.incremental_margin.diff().dropna() > 0).all()
    deck = " ".join(sh.text_frame.text for sl in Presentation(str(root / "presentation/portfolio_remediation_deck.pptx")).slides for sh in sl.shapes if sh.has_text_frame)
    paper = (root / "docs/executive_recommendation.md").read_text()
    seg05 = f"{results['S22']['seg05']['base']:+.0%}"
    assert seg05 in deck and seg05 in paper


def test_g2_gate_not_rewritten_and_seg05_decision_is_rule_based(root, results):
    s22 = results["S22"]
    assert s22["level_recalibration_applied"] is False
    d = s22["seg05_decision"]; assert d["remains_candidate"] == (d["a_interval_excludes_zero_both"] and d["b_at_least_10pct_in_80pct_of_scenarios"] and d["c_oos_ae_not_materially_below_portfolio"])
    crit = pd.read_csv(root / "outputs/tables/s09_gate_g2_criteria.csv")
    assert (~crit.iloc[:, -1].astype(str).str.lower().isin(["true", "pass", "passed"])).any()


def test_simulation_is_labelled_conditional(root):
    for f in ("docs/commercial_impact.md", "docs/scenario_sensitivity_report.md", "docs/executive_recommendation.md"):
        t = (root / f).read_text().lower()
        assert "100% probability" not in t and "p(gain) 100%" not in t
    h = (root / "dashboard/portfolio_monitor.html").read_text()
    assert "Conditional outcomes" in h and "not probabilities of real-world success" in h and "Paid claims are not ultimate" in h


def test_all_charts_exist(root):
    assert len(list((root / "outputs/charts").glob("*.png"))) >= 25
