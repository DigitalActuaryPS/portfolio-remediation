import pandas as pd
from openpyxl import load_workbook
from pptx import Presentation


def test_workbook_matches_python_engine(root):
    wb = load_workbook(root / "excel/portfolio_remediation_model.xlsx", data_only=True); ld = wb["Live_Demo"]
    py = pd.read_csv(root / "outputs/tables/s14_scenario_summary.csv").set_index("scenario")
    assert abs(ld["B24"].value - (py.margin.iloc[2] - py.margin.iloc[0])) < 0.01


def test_workbook_is_lean_with_live_formulas_and_no_errors(root):
    f = load_workbook(root / "excel/portfolio_remediation_model.xlsx"); v = load_workbook(root / "excel/portfolio_remediation_model.xlsx", data_only=True)
    assert f.sheetnames == ["Live_Demo", "Assumptions", "SEG05_Rate_Build", "README"] and all(w.sheet_state == "visible" for w in f)
    n = sum(1 for ws in f for r in ws.iter_rows() for c in r if isinstance(c.value, str) and c.value.startswith("="))
    assert n > 100
    assert not [c.coordinate for ws in v for r in ws.iter_rows() for c in r if isinstance(c.value, str) and c.value.startswith("#")]
    # every Assumptions input is referenced by at least one formula (no unused assumptions)
    used = " ".join(str(c.value) for ws in f for r in ws.iter_rows() for c in r if isinstance(c.value, str) and c.value.startswith("="))
    a = f["Assumptions"]
    for r in range(2, 15): assert f"Assumptions!$B${r}" in used, a.cell(r, 1).value
    for r in range(19, 22): assert f"Assumptions!$B$19:$B$21" in used


def test_dashboard_deck_and_paper_share_headline_numbers(root, results):
    pm = results["S11"]["portfolio"]; mv = results["S14"]["margin_vs_no_action"]["3 Targeted repricing"]
    ind, gain = f"{pm['indication_model']:+.1%}", f"{mv/1000:+.0f}k"
    html = (root / "dashboard/portfolio_monitor.html").read_text()
    deck = " ".join(sh.text_frame.text for sl in Presentation(str(root / "presentation/portfolio_remediation_deck.pptx")).slides for sh in sl.shapes if sh.has_text_frame)
    paper = (root / "docs/executive_recommendation.md").read_text()
    for name, txt in (("dashboard", html), ("deck", deck)):
        assert ind in txt and (gain in txt or f"{mv/1000:+.1f}k" in txt), name
    assert ind in paper and results["S15"]["selected_strategy"][2:] in paper


def test_dashboard_is_self_contained_and_badged(root):
    h = (root / "dashboard/portfolio_monitor.html").read_text()
    assert "<script src=" not in h and h.count('<section class="card') == h.count('class="badge"')
    assert "No post-implementation data exist" in h


def test_deck_has_seven_main_slides_with_six_part_notes(root):
    sl = list(Presentation(str(root / "presentation/portfolio_remediation_deck.pptx")).slides)
    main = [x for x in sl if x.has_notes_slide and "Main message" in x.notes_slide.notes_text_frame.text]
    assert len(main) == 7 and sl[:7] == main
    for x in main:
        t = x.notes_slide.notes_text_frame.text
        assert all(p in t for p in ("Spoken explanation", "Business interpretation", "Transition", "Likely panel challenge", "Accurate response"))
    assert all(any(sh.has_text_frame and "Appendix" in sh.text_frame.text for sh in x.shapes) for x in sl[7:])


def test_ladder_reconciles_to_scenario_engine_and_deck(root, results):
    lad = pd.read_csv(root / "outputs/tables/s23_rate_action_ladder.csv")
    assert abs(lad.iloc[3].incremental_margin - results["S14"]["margin_vs_no_action"]["3 Targeted repricing"]) < 1.0
    assert (lad.incremental_margin.diff().dropna() > 0).all()
    deck = " ".join(sh.text_frame.text for sl in Presentation(str(root / "presentation/portfolio_remediation_deck.pptx")).slides for sh in sl.shapes if sh.has_text_frame)
    paper = (root / "docs/executive_recommendation.md").read_text()
    seg05 = f"{results['S22']['seg05']['base']:+.0%}"
    assert (seg05 in deck or f"{results['S22']['seg05']['base']:+.1%}" in deck) and seg05 in paper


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


def test_honest_validation_outputs_and_rules(root, results):
    r = results["S24"]; sl = pd.read_csv(root / "outputs/tables/s24_slope_repeats.csv"); tp = pd.read_csv(root / "outputs/tables/s24_top_leaf_repeats.csv")
    assert len(sl) >= 12 and r["repeats"]["n"] == len(sl)
    assert r["verdict"]["P1_slope_adjustment_adopted_in_base"] == bool(r["rules"]["p1_adopt_share"] > 0.5 and r["rules"]["p1_improve_share_all"] >= 0.70)
    assert r["verdict"]["P2_seg05_supported"] == r["rules"]["p2_pass"]
    b = tp[tp.variant.str.startswith("B")]
    assert abs(r["rules"]["p2a_recovered_B"] - (b.best_jaccard >= 0.5).mean()) < 1e-9
    assert (root / "docs/honest_validation_report.md").exists()


def test_s24_downside_base_row_and_decomposition_reconcile(root, results):
    bt = pd.read_csv(root / "outputs/tables/s24_seg05_compound_downside.csv"); seg = pd.read_csv(root / "outputs/tables/s11_segment_indications.csv")
    s05 = seg[seg.rule == "BMBand=50 & VehClassGrp=Cheaper"].ind_blended.iloc[0]
    assert abs(bt.seg05.iloc[0] - s05) < 1e-9
    d = results["S24"]["decomposition"]; br = d["bridge"]
    assert abs(br["price"] + br["volume"] + br["adverse_selection"] - d["delta_margin"]) < 1.0
    assert abs(d["delta_margin"] - results["S14"]["margin_vs_no_action"]["3 Targeted repricing"]) < 1.0


ASSERTION = "I set the questions, scope and assumptions and reviewed the outputs and conclusions. The code was written by the AI and checked through automated tests and cross-checks."


def _deck_text(root):
    pr = Presentation(str(root / "presentation/portfolio_remediation_deck.pptx"))
    body = " ".join(sh.text_frame.text for sl in pr.slides for sh in sl.shapes if sh.has_text_frame)
    tbl = " ".join(c.text for sl in pr.slides for sh in sl.shapes if sh.has_table for r in sh.table.rows for c in r.cells)
    notes = " ".join(sl.notes_slide.notes_text_frame.text for sl in pr.slides if sl.has_notes_slide)
    return body, tbl, notes


def test_recommendation_is_pilot_design_not_approved_rate_everywhere(root, results):
    d = results["S24"]["decomposition"]; ret = (f"{d['retention_before']:.0%}", f"{d['retention_after']:.1%}", f"{d['policies_lost']:,.0f}")
    body, tbl, notes = _deck_text(root); paper = (root / "docs/executive_recommendation.md").read_text(); html = (root / "dashboard/portfolio_monitor.html").read_text(); readme = (root / "README.md").read_text()
    for name, txt in (("deck", body + " " + notes), ("paper", paper), ("dashboard", html), ("readme", readme)):
        assert all(x in txt for x in ret), (name, ret)
        assert "pilot" in txt.lower(), name
    for name, txt in (("deck", body + notes), ("paper", paper), ("readme", readme)):
        low = txt.lower()
        assert "approve a phased price increase" not in low and "sampling noise, not bias" not in low and "reviewed by me" not in low, name
    assert "approved" in paper.lower() and "not approved" in paper.lower() or "is not approved" in paper.lower()


def test_authorship_assertion_is_exact_and_consistent(root):
    body, tbl, notes = _deck_text(root)
    for name, txt in (("deck", body + " " + tbl + " " + notes), ("paper", (root / "docs/executive_recommendation.md").read_text()), ("readme", (root / "README.md").read_text())):
        assert ASSERTION in txt, name
    wb = load_workbook(root / "excel/portfolio_remediation_model.xlsx"); assert ASSERTION in " ".join(str(c.value) for r in wb["README"].iter_rows() for c in r if c.value)
    for name, txt in (("deck", body + tbl + notes), ("paper", (root / "docs/executive_recommendation.md").read_text()), ("readme", (root / "README.md").read_text())):
        assert "personally wrote" not in txt.lower() and "independently audited" not in txt.lower(), name


def test_adverse_bundles_survive_into_main_narrative_and_appendix(root, results):
    bt = pd.read_csv(root / "outputs/tables/s24_seg05_compound_downside.csv"); assert (bt.seg05 < 0).any()
    body, tbl, notes = _deck_text(root); paper = (root / "docs/executive_recommendation.md").read_text()
    allv = f"{results['S24']['bundles']['All three bundles']:+.0%}"
    assert allv in paper and allv in notes and all(f"{v:+.1%}" in (root / "docs/technical_appendix.md").read_text() for v in bt.seg05)
    assert "remove" in paper.lower()


def test_dashboard_carries_phase_a_findings(root):
    h = (root / "dashboard/portfolio_monitor.html").read_text(); assert "adverse assumptions" in h and "Fair-value review plan" in h


def test_fair_value_review_has_owners_evidence_gate(root):
    fv = pd.read_csv(root / "outputs/tables/s16_fair_value_review_plan.csv")
    assert {"owner", "evidence_required", "decision_gate", "decision_by"} <= set(fv.columns) and fv.notna().all().all() and len(fv) >= 3
    t = (root / "docs/surplus_segments_fair_value.md").read_text().lower(); assert "decision gate" in t and "not customer value" in t or "customer value" in t


def test_main_deck_slide_titles_match_phase_b_structure(root):
    pr, txt = _deck_texts(root)
    assert "approve validation and pilot design" in txt[6].lower() and "Targeted" in txt[4] and "Blended" in txt[4] and "Full" in txt[4]
    assert "SEG05" in txt[3] and "1,082" in pr.slides[3].notes_slide.notes_text_frame.text and "Credibility Z" in txt[3]
    assert "A/E" in txt[2] and "Held-out" in txt[2] and "SEG05_Rate_Build" in pr.slides[2].notes_slide.notes_text_frame.text


def _deck_texts(root):
    pr = Presentation(str(root / "presentation/portfolio_remediation_deck.pptx")); sl = list(pr.slides)
    return pr, [" ".join(sh.text_frame.text for sh in s.shapes if sh.has_text_frame) + " " + " ".join(c.text for sh in s.shapes if sh.has_table for r in sh.table.rows for c in r.cells) for s in sl]


def test_slide_one_defines_case_without_recommendation(root):
    pr, txt = _deck_texts(root); t = txt[0]
    for w in ["public historical French motor data", "Claims and Reserving", "Data analyst", "UW analyst", "Finance and Distribution", "continue, amend or stop"]:
        assert w.lower() in t.lower(), w
    for w in ["SEG05", "Headline recommendation", "Management question", "pilot"]:
        assert w not in t, w
    assert "Main message" in pr.slides[0].notes_slide.notes_text_frame.text
    assert "management question" in pr.slides[0].notes_slide.notes_text_frame.text.lower()


def test_main_slide_titles_are_neutral_and_carry_no_badges(root):
    pr, txt = _deck_texts(root); main = " ".join(txt[:7]).lower()
    for t in ["scenario (synthetic)", "= required premium"]:
        assert t not in main, t


def test_main_slides_carry_required_distinctions(root):
    pr, txt = _deck_texts(root); main = " ".join(txt[:7])
    for w in ["not earned", "paid to date", "not an actuarial fact", "retention falls to 71.5%", "415 fewer", "loss-making", "not an approved rate", "hypothetical", "Fair-value assessment is separate", "no UK travel experience", "not the probability", "does not prove adequate risk differentiation"]:
        assert w.lower() in main.lower() or w.lower() in " ".join(x.notes_slide.notes_text_frame.text for x in list(pr.slides)[:7]).lower(), w


def test_premium_reconciliation_and_credibility_in_appendix(root):
    import json
    app = (root / "docs/technical_appendix.md").read_text()
    pc = pd.read_csv(root / "outputs/tables/s10_premium_components.csv").set_index("component").premium
    total = float(pc.sum()) if "Total" not in pc.index else float(pc["Total"])
    assert "13,544,253" in app and "10,629,252" in app and "9,034,864" in app and "not earned premium" in app
    assert "Z = min(1, sqrt(claims / 1,082))" in app and "(1.645 / 0.05)^2" in app and "Z = sqrt(406 / 1,082) = 0.613" in app and "not the probability" in app


def test_retention_wording_and_regulatory_scope(root):
    pr, txt = _deck_texts(root); main = " ".join(txt[:7]); notes = " ".join(s.notes_slide.notes_text_frame.text for s in list(pr.slides)[:7])
    assert "additionally sensitive to retention and adverse selection" in main
    assert "ENBP" not in main and "equivalent new business" not in main.lower() and "ICOBS" not in main
    assert "any breach of applicable pricing, fair-value, product-governance or other regulatory requirements" in main.lower()
    assert "home and motor" in notes
    doc = (root / "docs/executive_recommendation.md").read_text(); assert "additionally sensitive to retention and adverse selection" in doc and "Case context" in doc
    assert "additionally sensitive to retention and adverse selection" in (root / "README.md").read_text()
    assert "retention assumptions. Individually" not in doc


def test_roadmap_has_four_stages_with_design_before_approval(root):
    plan = pd.read_csv(root / "outputs/tables/s16_implementation_plan.csv")
    assert len(plan) == 4 and plan.stage[1].startswith("Stage 2: Design the pilot") and plan.stage[2].startswith("Stage 3: Run a controlled pilot, only if authorised")
    assert "then" in plan.activities[1].lower()


def test_live_demo_sheet_is_formula_driven_and_matches_python(root, results):
    import zipfile, re
    wb = load_workbook(root / "excel/portfolio_remediation_model.xlsx"); ws = wb["Live_Demo"]
    assert all(str(ws.cell(r, 2).value).startswith("=") for r in list(range(6, 10)) + list(range(12, 28)))
    assert all(not str(ws.cell(r, 3).value).startswith("=") and ws.cell(r, 3).value is not None for r in list(range(6, 10)) + list(range(12, 28)))
    cp = re.findall(r"<calcPr[^>]*>", zipfile.ZipFile(root / "excel/portfolio_remediation_model.xlsx").read("xl/workbook.xml").decode())[0]
    assert 'calcMode="auto"' in cp and 'fullCalcOnLoad="1"' in cp
    assert wb["Assumptions"]["A4"].value.startswith("Elasticity") and wb["Assumptions"]["B4"].value == 1
    oat = pd.read_csv(root / "outputs/tables/s15_one_at_a_time.csv").set_index("sensitivity")
    e15 = results["S19"]["demo_elasticity_1_5"]
    assert abs(e15["incremental"] - oat.loc["Retention: high elasticity (1.5)", "delta_Targeted repricing"]) < 0.01
    assert abs(e15["retention"] - 0.6475) < 1e-9 and e15["margin"] < 0
    assert results["S19"]["demo_combined"]["incremental"] > 0


def test_demo_guide_names_exact_cells_and_reset(root):
    g = (root / "docs/excel_demo_guide.md").read_text()
    for w in ["Assumptions!B4", "Live_Demo", "1.50", "Reset to baseline", "Backup demonstration", "AT PUBLISHED BASELINE", "64.75", "approved price action"]:
        assert w in g, w
