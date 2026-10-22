"""Excel underwriting model with LIVE formulas that mirror src/commercial_scenarios/engine.py. Verified by LibreOffice recalculation against the Python engine."""
import subprocess, shutil, sys
import pandas as pd, numpy as np
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.comments import Comment
from src.common import *
from src.commercial_scenarios.step14_scenarios import load_cells, scenario_defs
from src.commercial_scenarios.engine import params

STEP = "S19"
F = "Arial"; BLUE = Font(name=F, color="0000FF"); BLK = Font(name=F); GRN = Font(name=F, color="008000"); BOLD = Font(name=F, bold=True); HDR = Font(name=F, bold=True, color="FFFFFF")
HFILL = PatternFill("solid", fgColor="1F3864"); YEL = PatternFill("solid", fgColor="FFFF00"); GREY = PatternFill("solid", fgColor="EDEDED")
NUM = '#,##0;(#,##0);-'; PCT = '0.0%;(0.0%);-'; DEC = '0.000'
SC = ["1 No action", "2 Full technical repricing", "3 Targeted repricing", "4 Blended remediation"]
COLS = ["p_intended", "p_eff", "retention", "claims_uplift", "premium", "claims", "savings", "comm_rate", "commission", "variable", "fixed", "margin", "required", "br_volume", "br_price", "br_adverse", "br_commission"]
NC = len(COLS)


def hdr(ws, row, vals, col=1):
    for i, v in enumerate(vals):
        c = ws.cell(row, col + i, v); c.font = HDR; c.fill = HFILL; c.alignment = Alignment(wrap_text=True, vertical="center")


def build(path):
    AS = assumptions(); P = params(AS); pol, cells = load_cells(); seg = pd.read_csv(TAB / "s12_segment_priorities.csv"); defs = scenario_defs(AS, seg)
    wb = Workbook()
    # ---------------- README ----------------
    ws = wb.active; ws.title = "README"
    lines = ["Portfolio remediation: underwriting scenario model", "",
             "WHAT THIS IS: a forecast model for one renewal cycle on the 2003 French motor book (public CASdatasets extract). Every scenario result is a FORECAST UNDER SYNTHETIC ASSUMPTIONS, not observed performance and not a fact about Allianz.",
             "HOW TO USE: edit the BLUE cells with yellow fill on 'Assumptions' and the blue intended-change cells on 'Scenario_Inputs'. Everything else recalculates. Black = formula, blue = input, green = link to another sheet.",
             "UNITS: currency units of the source data (unspecified). Premium is the claims-testable annual premium, not earned premium. Claims are paid-to-date capped at 30,000 plus large-loss load and development, not ultimate.",
             "CELL DATA: 'Cells' columns A to F (segment, channel, policies, premium, expected claims, large-loss part) come from the Python pipeline (S11 blended claims). They are hardcoded inputs from that step and are not re-estimated here.",
             "RECONCILIATION: 'Summary' shows the formula result next to the Python engine result and their difference. A difference other than zero means the workbook and engine disagree.",
             "STATIC SHEETS: 'Segments' and 'Sensitivities' are Python outputs pasted as values and do not recalculate.",
             "NOT INCLUDED: new business, growth, multi-year phasing, reserves, tax, investment income, reinsurance.",
             "HYPOTHETICAL: channel B commission target and success weight are placeholders, not contract terms."]
    for i, t in enumerate(lines, 1):
        c = ws.cell(i, 1, t); c.font = BOLD if i == 1 else BLK; c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.column_dimensions["A"].width = 130
    # ---------------- Assumptions ----------------
    wa = wb.create_sheet("Assumptions"); hdr(wa, 1, ["Parameter", "Value", "Type", "Note"])
    items = [("r0", "Base renewal rate at zero price change", P["r0"], PCT, "synthetic"), ("elasticity", "Elasticity: retention points lost per 1.0 price change", P["elasticity"], DEC, "synthetic; low 0.5, high 1.5"),
             ("adv", "Adverse selection: claims uplift per unit of extra lapse", P["adverse_selection"], DEC, "synthetic; low 0, high 0.5"), ("max_ret", "Maximum retention", P["max_ret"], PCT, "synthetic"),
             ("min_ret", "Minimum retention", P["min_ret"], PCT, "synthetic floor"), ("var", "Variable expense rate", P["var"], PCT, "synthetic, from brief"),
             ("margin", "Target underwriting margin", P["margin"], PCT, "synthetic, from brief"), ("fixed", "Fixed expense per policy (currency units)", P["fixed"], NUM, "synthetic"),
             ("stranded", "Share of fixed expense stranded on lapsed policies", P["stranded"], PCT, "synthetic"), ("level", "Claims level multiplier (1.00 = model)", 1.0, DEC, "stress lever"),
             ("sr", "Claims saving rate on large-loss part (base 0)", P["savings_rate"], PCT, "no saving assumed; upside sensitivity only"), ("delay", "Implementation delay (months)", P["delay_months"], '0', "synthetic"),
             ("cap", "Fairness cap per renewal cycle (reference, not enforced by formulas)", AS["fairness"]["max_annual_increase"], PCT, "synthetic guardrail"),
             ("real1", "Realisation, scenario 1 No action", 1.0, PCT, "fixed at 100%"), ("real2", "Realisation, scenario 2 Full technical", AS["implementation"]["full_realisation"], PCT, "synthetic"),
             ("real3", "Realisation, scenario 3 Targeted", AS["implementation"]["targeted_realisation"], PCT, "synthetic"), ("real4", "Realisation, scenario 4 Blended", AS["implementation"]["blended_realisation"], PCT, "synthetic"),
             ("succ", "HYPOTHETICAL: probability channel commission renegotiation succeeds", AS["channels_hypothetical"]["commission_cut_success"], PCT, "hypothetical")]
    ref = {}
    for i, (k, lab, v, fmt, note) in enumerate(items, 2):
        wa.cell(i, 1, lab).font = BLK; c = wa.cell(i, 2, v); c.font = BLUE; c.fill = YEL; c.number_format = fmt; wa.cell(i, 3, "assumption").font = BLK; wa.cell(i, 4, note).font = BLK; ref[k] = f"Assumptions!$B${i}"
    r0 = len(items) + 4; wa.cell(r0 - 1, 1, "Commission by channel (HYPOTHETICAL: channel codes are not contract evidence)").font = BOLD
    hdr(wa, r0, ["Channel", "Current commission", "HYPOTHETICAL target", "Expected commission if renegotiated"])
    for j, ch in enumerate(["A", "B", "L"], r0 + 1):
        wa.cell(j, 1, ch).font = BLK
        for col, v in ((2, AS["channels_hypothetical"]["commission"][ch]), (3, AS["channels_hypothetical"]["renegotiated_commission"][ch])):
            c = wa.cell(j, col, v); c.font = BLUE; c.fill = YEL; c.number_format = PCT
        c = wa.cell(j, 4, f"=B{j}+(C{j}-B{j})*{ref['succ']}"); c.font = BLK; c.number_format = PCT
    comm_rng = {"ch": f"Assumptions!$A${r0+1}:$A${r0+3}", "base": f"Assumptions!$B${r0+1}:$B${r0+3}", "bl": f"Assumptions!$D${r0+1}:$D${r0+3}"}
    wa.column_dimensions["A"].width = 70; wa.column_dimensions["B"].width = 16; wa.column_dimensions["C"].width = 24; wa.column_dimensions["D"].width = 48
    # ---------------- Scenario_Inputs ----------------
    wi = wb.create_sheet("Scenario_Inputs"); hdr(wi, 1, ["Segment"] + SC + ["Rule", "Recommended action (S12)"])
    segs = seg.sort_values("segment")
    for i, r in enumerate(segs.itertuples(), 2):
        wi.cell(i, 1, r.segment).font = BLK
        for j, s in enumerate(SC):
            c = wi.cell(i, 2 + j, float(defs[s]["intended"].get(r.segment, 0.0))); c.font = BLUE; c.number_format = PCT
        wi.cell(i, 6, r.rule).font = BLK; wi.cell(i, 7, r.recommended_action).font = BLK
    wi.cell(15, 1, "Intended price change by segment and scenario. Edit blue cells. Scenario 2 equals the S11 blended indication (uncapped). Scenarios 3 and 4 follow S12 actions and the 15% cap.").font = BLK
    wi.column_dimensions["A"].width = 12
    for c_ in "BCDE": wi.column_dimensions[c_].width = 18
    wi.column_dimensions["F"].width = 70; wi.column_dimensions["G"].width = 40
    # ---------------- Cells ----------------
    wc = wb.create_sheet("Cells"); base_cols = ["segment", "channel", "policies", "premium (claims-testable)", "expected claims (dev-adjusted)", "of which large-loss part"]
    hdr(wc, 2, base_cols)
    for k, s in enumerate(SC):
        c0 = 7 + k * NC; wc.cell(1, c0, s).font = BOLD; hdr(wc, 2, COLS, c0)
    n_rows = len(cells); r1, rN = 3, 2 + n_rows
    cc = lambda k, name: L(7 + k * NC + COLS.index(name))
    for i, r in enumerate(cells.itertuples(), 3):
        for j, v in enumerate([r.segment, r.Channel, int(r.n), float(r.A), float(r.C), float(r.LL)], 1):
            c = wc.cell(i, j, v); c.font = BLUE if j > 2 else BLK
            if j > 2: c.number_format = NUM
        for k in range(4):
            col = lambda name, k=k: f"{cc(k, name)}{i}"
            real = ref[f"real{k+1}"]
            f = {}
            f["p_intended"] = f"=INDEX(Scenario_Inputs!${L(2+k)}$2:${L(2+k)}$13,MATCH($A{i},Scenario_Inputs!$A$2:$A$13,0))"
            f["p_eff"] = f"={col('p_intended')}*{real}*(12-{ref['delay']})/12"
            f["retention"] = f"=MIN({ref['max_ret']},MAX({ref['min_ret']},{ref['r0']}-{ref['elasticity']}*{col('p_eff')}))"
            f["claims_uplift"] = f"={ref['adv']}*MAX(0,{ref['r0']}-{col('retention')})"
            f["premium"] = f"=$D{i}*(1+{col('p_eff')})*{col('retention')}"
            f["claims"] = f"=$E{i}*{col('retention')}*(1+{col('claims_uplift')})*{ref['level']}"
            f["savings"] = f"={ref['sr']}*$F{i}*{col('retention')}*{ref['level']}"
            rng = comm_rng["bl"] if k == 3 else comm_rng["base"]
            f["comm_rate"] = f"=INDEX({rng},MATCH($B{i},{comm_rng['ch']},0))"
            f["commission"] = f"={col('comm_rate')}*{col('premium')}"; f["variable"] = f"={ref['var']}*{col('premium')}"
            f["fixed"] = f"={ref['fixed']}*$C{i}*({col('retention')}+{ref['stranded']}*(1-{col('retention')}))"
            f["margin"] = f"={col('premium')}-({col('claims')}-{col('savings')})-{col('commission')}-{col('variable')}-{col('fixed')}"
            f["required"] = f"=(({col('claims')}-{col('savings')})+{col('fixed')})/(1-{col('comm_rate')}-{ref['var']}-{ref['margin']})"
            if k > 0:
                c0r = f"{cc(0, 'comm_rate')}{i}"; m0 = f"{cc(0, 'margin')}{i}"; rr = col("retention")
                f["br_volume"] = f"=($D{i}*{rr}*(1-{c0r}-{ref['var']})-$E{i}*{rr}*{ref['level']}-{ref['fixed']}*$C{i}*({rr}+{ref['stranded']}*(1-{rr})))-{m0}"
                f["br_price"] = f"=$D{i}*{rr}*{col('p_eff')}*(1-{c0r}-{ref['var']})"
                f["br_adverse"] = f"=-$E{i}*{rr}*{col('claims_uplift')}*{ref['level']}"
                f["br_commission"] = f"=-$D{i}*(1+{col('p_eff')})*{rr}*({col('comm_rate')}-{c0r})"
            for name, v in f.items():
                c = wc.cell(i, 7 + k * NC + COLS.index(name), v); c.font = GRN if name == "p_intended" else BLK
                c.number_format = PCT if name in ("p_intended", "p_eff", "retention", "claims_uplift", "comm_rate") else NUM
    wc.cell(rN + 2, 1, "Columns D to F are hardcoded from the Python pipeline (S11 credibility-blended expected claims). Source: outputs/tables and data/processed/technical_pricing_2003.parquet.").font = BLK
    wc.freeze_panes = "C3"; wc.column_dimensions["A"].width = 10
    # ---------------- Summary ----------------
    wsu = wb.create_sheet("Summary"); wsu.cell(1, 1, "Scenario summary. FORECAST under synthetic assumptions, one renewal cycle. Not observed performance.").font = BOLD
    hdr(wsu, 3, ["Measure"] + SC)
    rng = lambda k, name: f"Cells!${cc(k, name)}${r1}:${cc(k, name)}${rN}"
    nrng = f"Cells!$C${r1}:$C${rN}"
    meas = [("Policies retained", lambda k: f"=SUMPRODUCT({nrng},{rng(k,'retention')})", NUM), ("Retention", lambda k: f"=B4/SUM({nrng})".replace("B", L(2 + k), 1), PCT),
            ("Premium", lambda k: f"=SUM({rng(k,'premium')})", NUM), ("Expected claims (net of any saving)", lambda k: f"=SUM({rng(k,'claims')})-SUM({rng(k,'savings')})", NUM),
            ("Commission", lambda k: f"=SUM({rng(k,'commission')})", NUM), ("Variable expense", lambda k: f"=SUM({rng(k,'variable')})", NUM), ("Fixed expense", lambda k: f"=SUM({rng(k,'fixed')})", NUM),
            ("Underwriting margin", lambda k: f"={L(2+k)}6-{L(2+k)}7-{L(2+k)}8-{L(2+k)}9-{L(2+k)}10", NUM), ("Margin % of premium", lambda k: f"={L(2+k)}11/{L(2+k)}6", PCT),
            ("Loss ratio", lambda k: f"={L(2+k)}7/{L(2+k)}6", PCT), ("Combined ratio (hypothetical accounting)", lambda k: f"=({L(2+k)}7+{L(2+k)}8+{L(2+k)}9+{L(2+k)}10)/{L(2+k)}6", PCT),
            ("Margin change vs no action", lambda k: f"={L(2+k)}11-$B$11", NUM),
            ("Residual technical shortfall (cells below required)", lambda k: f"=SUMPRODUCT(({rng(k,'required')}>{rng(k,'premium')})*({rng(k,'required')}-{rng(k,'premium')}))", NUM),
            ("Residual surplus (cells above required)", lambda k: f"=SUMPRODUCT(({rng(k,'premium')}>{rng(k,'required')})*({rng(k,'premium')}-{rng(k,'required')}))", NUM)]
    for i, (lab, fn, fmt) in enumerate(meas, 4):
        wsu.cell(i, 1, lab).font = BLK
        for k in range(4):
            c = wsu.cell(i, 2 + k, fn(k)); c.number_format = fmt; c.font = BLK
    b0 = 4 + len(meas) + 1; wsu.cell(b0, 1, "Profit bridge vs no action").font = BOLD; hdr(wsu, b0 + 1, ["Component"] + SC)
    comps = [("Volume", "br_volume"), ("Price", "br_price"), ("Adverse selection", "br_adverse"), ("Commission", "br_commission")]
    for i, (lab, name) in enumerate(comps, b0 + 2):
        wsu.cell(i, 1, lab).font = BLK
        for k in range(1, 4): c = wsu.cell(i, 2 + k, f"=SUM({rng(k,name)})"); c.number_format = NUM
    rs = b0 + 2 + len(comps); wsu.cell(rs, 1, "Claims savings").font = BLK
    for k in range(1, 4): c = wsu.cell(rs, 2 + k, f"=SUM({rng(k,'savings')})"); c.number_format = NUM
    wsu.cell(rs + 1, 1, "Total of components").font = BOLD; wsu.cell(rs + 2, 1, "Margin change per summary").font = BLK; wsu.cell(rs + 3, 1, "Bridge residual (must be zero)").font = BOLD
    for k in range(1, 4):
        col = L(2 + k)
        wsu.cell(rs + 1, 2 + k, f"=SUM({col}{b0+2}:{col}{rs})").number_format = NUM; wsu.cell(rs + 2, 2 + k, f"={col}15").number_format = NUM; wsu.cell(rs + 3, 2 + k, f"=ROUND({col}{rs+1}-{col}{rs+2},4)").number_format = '0.0000'
    # reconciliation with python
    pr = rs + 6; wsu.cell(pr - 1, 1, "Reconciliation to Python engine (values pasted from outputs/tables/s14_scenario_summary.csv)").font = BOLD; hdr(wsu, pr, ["Measure"] + SC)
    s14 = pd.read_csv(TAB / "s14_scenario_summary.csv").set_index("scenario")
    for i, (lab, key, row) in enumerate([("Premium", "premium", 6), ("Underwriting margin", "margin", 11), ("Policies retained", "policies_retained", 4)]):
        wsu.cell(pr + 1 + 3 * i, 1, f"{lab}: Python").font = BLK; wsu.cell(pr + 2 + 3 * i, 1, f"{lab}: difference (workbook - Python)").font = BOLD
        for k, s in enumerate(SC):
            c = wsu.cell(pr + 1 + 3 * i, 2 + k, float(s14.loc[s, key])); c.font = BLUE; c.number_format = NUM
            d = wsu.cell(pr + 2 + 3 * i, 2 + k, f"=ROUND({L(2+k)}{row}-{L(2+k)}{pr+1+3*i},2)"); d.number_format = '0.00'
    wsu.column_dimensions["A"].width = 52
    for k in range(4): wsu.column_dimensions[L(2 + k)].width = 24
    wsu.freeze_panes = "B4"
    # ---------------- static sheets ----------------
    wg = wb.create_sheet("Segments"); wg.cell(1, 1, "Python output (S11/S12), values only, conditional on synthetic loadings").font = BOLD
    sg = seg.sort_values("rank")[["rank", "segment", "rule", "policies", "avg_premium", "avg_required", "ind_blended", "ci_low_90", "ci_high_90", "Z", "priority_score", "recommended_action"]]
    hdr(wg, 2, list(sg.columns))
    for i, r in enumerate(sg.itertuples(index=False), 3):
        for j, v in enumerate(r, 1):
            c = wg.cell(i, j, (float(v) if isinstance(v, (float, np.floating)) else (int(v) if isinstance(v, (np.integer,)) else v))); c.font = BLK
            if sg.columns[j - 1] in ("ind_blended", "ci_low_90", "ci_high_90"): c.number_format = PCT
    wg.column_dimensions["C"].width = 60; wg.column_dimensions["L"].width = 38
    wsn = wb.create_sheet("Sensitivities"); wsn.cell(1, 1, "Python output (S15 one-at-a-time), margin change vs no action under the same shock. Values only.").font = BOLD
    sn = pd.read_csv(TAB / "s15_one_at_a_time.csv"); hdr(wsn, 2, list(sn.columns))
    for i, r in enumerate(sn.itertuples(index=False), 3):
        for j, v in enumerate(r, 1):
            c = wsn.cell(i, j, float(v) if isinstance(v, (float, np.floating)) else v); c.font = BLK; c.number_format = NUM if j > 1 else "General"
    wsn.column_dimensions["A"].width = 44
    for c_ in "BCDEF": wsn.column_dimensions[c_].width = 22
    wb.save(path)


def recalc(path):
    """Recalculate with LibreOffice (headless convert), rewrite in place, and count formula errors."""
    import tempfile, os
    from openpyxl import load_workbook
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice: raise RuntimeError("LibreOffice not found: cannot verify workbook")
    with tempfile.TemporaryDirectory() as td:
        subprocess.run([soffice, "--headless", "--calc", "--convert-to", "xlsx:Calc MS Excel 2007 XML", "--outdir", td, str(path)], capture_output=True, text=True, timeout=180, check=True)
        shutil.copy(os.path.join(td, os.path.basename(path)), path)
    wbv = load_workbook(path, data_only=True); wbf = load_workbook(path)
    nform = sum(1 for ws in wbf for row in ws.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("="))
    errs = sum(1 for ws in wbv for row in ws.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("#"))
    return dict(status="success", total_formulas=nform, total_errors=errs)


def run():
    ck = Checks(STEP); path = ROOT / "excel" / "portfolio_remediation_model.xlsx"; build(path)
    res = recalc(path)
    ck.add("recalculation succeeded with zero formula errors", res.get("status") == "success" and res.get("total_errors", 1) == 0, str({k: res.get(k) for k in ("status", "total_formulas", "total_errors")}))
    from openpyxl import load_workbook
    wb = load_workbook(path, data_only=True); s = wb["Summary"]
    s14 = pd.read_csv(TAB / "s14_scenario_summary.csv").set_index("scenario")
    worst = 0.0
    for k, name in enumerate(SC):
        for row, key in ((6, "premium"), (7, "claims"), (11, "margin"), (4, "policies_retained"), (8, "commission"), (10, "fixed")):
            worst = max(worst, abs(s.cell(row, 2 + k).value - s14.loc[name, key]))
    ck.add("workbook reproduces Python engine (premium, claims, commission, fixed, margin, retained) within 0.01", worst < 0.01, f"max abs diff {worst:.6f}")
    br = pd.read_csv(TAB / "s14_profit_bridge.csv", index_col=0)
    bd = 0.0
    for k, name in enumerate(SC[1:], 1):
        for r_, key in ((None, None),): pass
    ck.add("workbook bridge residual is zero for scenarios 2 to 4", all(abs(s.cell(r, c).value) < 1e-3 for r in range(1, 60) for c in range(3, 6) if s.cell(r, 1).value == "Bridge residual (must be zero)"))
    # bridge vs python bridge
    labs = {s.cell(r, 1).value: r for r in range(1, 60) if s.cell(r, 1).value}
    for k, name in enumerate(SC[1:], 1):
        for lab, key in (("Volume", "volume"), ("Price", "price"), ("Adverse selection", "adverse_selection"), ("Commission", "commission")):
            r_ = [r for r in range(20, 40) if s.cell(r, 1).value == lab][0]; bd = max(bd, abs(s.cell(r_, 2 + k).value - br.loc[name, key]))
    ck.add("workbook bridge components equal Python bridge within 0.01", bd < 0.01, f"max abs diff {bd:.6f}")
    save_result(STEP, dict(file="excel/portfolio_remediation_model.xlsx", formulas=res.get("total_formulas"), max_diff=worst))
    log_evidence("S19", "Give underwriters an editable model that recalculates and agrees with the Python engine.", "openpyxl workbook with assumptions, scenario inputs, 36-cell engine for four scenarios, summary, bridge and reconciliation; recalculated in LibreOffice and compared with Python output.",
                 "src/reporting/step19_excel.py; excel/portfolio_remediation_model.xlsx", f"{ck.summary()}. {res.get('total_formulas')} formulas, {res.get('total_errors')} errors; max difference to Python {worst:.6f}.",
                 "Editable levers (retention, adverse selection, commission, expense, claims level, realisation, intended price change) flow through live formulas.", "Lets a pricing or finance reviewer test the recommendation without Python.", "Static sheets (Segments, Sensitivities) do not recalculate. Cell inputs come from the Python pipeline.", "Done", "n/a", "Deck and papers")
    ck.finish(); print("S19 done", ck.summary())


if __name__ == "__main__":
    run()
