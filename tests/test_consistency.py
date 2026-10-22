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


def test_deck_slide_count(root):
    assert len(Presentation(str(root / "presentation/portfolio_remediation_deck.pptx")).slides) == 14


def test_all_charts_exist(root):
    assert len(list((root / "outputs/charts").glob("*.png"))) >= 25
