"""Excel underwriting model with LIVE formulas that mirror src/commercial_scenarios/engine.py. Verified by LibreOffice recalculation against the Python engine."""
import subprocess, shutil, sys
import pandas as pd, numpy as np
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.comments import Comment
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from src.common import *
from src.commercial_scenarios.step14_scenarios import load_cells, scenario_defs
from src.commercial_scenarios.engine import params

STEP = "S19"
meta = {}
F = "Arial"; BLUE = Font(name=F, color="0000FF"); BLK = Font(name=F); GRN = Font(name=F, color="008000"); BOLD = Font(name=F, bold=True); HDR = Font(name=F, bold=True, color="FFFFFF")
HFILL = PatternFill("solid", fgColor="1F3864"); YEL = PatternFill("solid", fgColor="FFFF00"); GREY = PatternFill("solid", fgColor="EDEDED")
NUM = '#,##0;(#,##0);-'; PCT = '0.0%;(0.0%);-'; DEC = '0.000'
SC = ["1 No action", "2 Full technical repricing", "3 Targeted repricing", "4 Blended remediation"]
COLS = ["p_intended", "p_eff", "retention", "claims_uplift", "premium", "claims", "savings", "comm_rate", "commission", "variable", "fixed", "margin", "required", "br_volume", "br_price", "br_adverse", "br_commission"]
NC = len(COLS)



def hdr(ws, row, vals, col=1):
    for i, v in enumerate(vals):
        c = ws.cell(row, col + i, v); c.font = HDR; c.fill = HFILL; c.alignment = Alignment(wrap_text=True, vertical="center")


def build(path, demo_base=None):
    AS = assumptions(); P = params(AS); pol, cells = load_cells(); seg = pd.read_csv(TAB / "s12_segment_priorities.csv"); defs = scenario_defs(AS, seg)
    SEGID = seg[seg.recommended_action == "Priority candidate: validate, then pilot"].segment.iloc[0]
    intended = float(defs[SC[2]]["intended"].get(SEGID, 0.0))
    wb = Workbook()
    # ---------------- README ----------------
    ws = wb.active; ws.title = "README"
    lines = ["Portfolio remediation: SEG05 retention demo model", "",
             "WHAT THIS IS: a small forecast model for ONE renewal cycle of ONE segment (SEG05) on the 2003 French motor book (public CASdatasets extract). Every result is a FORECAST UNDER SYNTHETIC ASSUMPTIONS, not observed performance and not a fact about Allianz.",
             "THE FOUR TABS: Live_Demo (the answer, live formulas) | Assumptions (the only place you type) | SEG05_Rate_Build (how the +31.5% technical indication is built) | README (this page).",
             "HOW TO USE: go to Assumptions, change ONE blue cell with yellow fill (for the demo: B3, the what-if shift in base renewal, from 0% to -10%), then look at Live_Demo. Reset the cell afterwards. Black = formula, blue = input, green = link to another sheet.",
             "READING LIVE_DEMO: column B is a live formula. Column C is a pasted copy of the published baseline and never recalculates. Column D is B minus C. Row 3 says whether you are back at the baseline.",
             "WORKINGS: the calculation sits at the bottom of Live_Demo (rows 34 to 38), one row per sales channel (A, B, L), because commission differs by channel. The numbers in rows 12 to 27 are totals of those rows.",
             "UNITS: currency units of the source data (unspecified). Premium is the claims-testable annual premium, not earned premium. Claims are paid-to-date capped at 30,000 plus large-loss load and development, not ultimate.",
             "INPUT DATA: policies, premium and expected claims per channel (Live_Demo rows 35 to 37, columns B to D) are pasted from the Python pipeline and are not re-estimated here.",
             "DATA TYPES: OBSERVED = policy counts, annual premium, paid claims. MODELLED = expected claims (GLM and credibility blend). SYNTHETIC = every rate, expense, retention, elasticity, adverse-selection and realisation value. HYPOTHETICAL = channel commission rates. Nothing here is a measured elasticity, an earned premium or an ultimate loss ratio.",
             "NOT INCLUDED: other segments, new business, growth, multi-year phasing, reserves, tax, investment income, reinsurance. The four-strategy comparison on slide 5 is produced by the Python engine, not by this workbook.",
             "RECOMMENDATION STATUS: SEG05 is a priority candidate for further validation and controlled pilot design. The +15% step is a proposed first-step ceiling, not an approved or implementation decision. No pilot has been run.",
             "RETENTION: the Targeted scenario assumes SEG05 retention falls from 85% to about 71.5% (about 415 fewer policies). This is a synthetic assumption, not evidence about customer behaviour.",
             "AUTHORSHIP: AI-assisted analytical work directed through iterative business and technical review. I set the questions, scope and assumptions and reviewed the outputs and conclusions. The code was written by the AI and checked through automated tests and cross-checks."]
    for i, t in enumerate(lines, 1):
        c = ws.cell(i, 1, t); c.font = BOLD if i == 1 else BLK; c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.column_dimensions["A"].width = 130
    # ---------------- Assumptions (only inputs that feed Live_Demo) ----------------
    wa = wb.create_sheet("Assumptions"); hdr(wa, 1, ["Parameter", "Value", "Type", "Note", "Where it is used"])
    items = [("r0", "Base renewal rate at zero price change", P["r0"], PCT, "synthetic", "Starting retention before any price effect"),
             ("shift", "What-if: shift in base renewal rate (percentage points; -10% = 10 points worse)", 0.0, PCT, "DEMO LEVER; default 0", "Added to the base renewal rate"),
             ("elasticity", "Elasticity: retention points lost per 1.0 price change", P["elasticity"], DEC, "synthetic; low 0.5, high 1.5", "Retention = base renewal - elasticity x achieved rate change"),
             ("adv", "Adverse selection: claims uplift per unit of extra lapse", P["adverse_selection"], DEC, "synthetic; low 0, high 0.5", "Claims of the policies that stay are uplifted when more lapse"),
             ("intended", f"Intended rate change for {SEGID} (Targeted)", intended, PCT, "proposed first-step ceiling, not an approved rate", "Starting point of the price effect"),
             ("real3", "Realisation of the intended rate change (Targeted)", AS["implementation"]["targeted_realisation"], PCT, "synthetic", "Achieved rate = intended x realisation"),
             ("delay", "Implementation delay (months)", P["delay_months"], '0', "synthetic", "Reduces the part of the year the new price applies"),
             ("max_ret", "Maximum retention", P["max_ret"], PCT, "synthetic cap", "Retention cannot exceed this"),
             ("min_ret", "Minimum retention", P["min_ret"], PCT, "synthetic floor", "Retention cannot fall below this"),
             ("var", "Variable expense rate", P["var"], PCT, "synthetic, from brief", "Share of premium"),
             ("fixed", "Fixed expense per policy (currency units)", P["fixed"], NUM, "synthetic", "Cost per policy record"),
             ("stranded", "Share of fixed expense stranded on lapsed policies", P["stranded"], PCT, "synthetic", "Part of the fixed cost that does not go away when a policy lapses"),
             ("level", "Claims level multiplier (1.00 = model)", 1.0, DEC, "stress lever", "Multiplies expected claims")]
    ref = {}
    for i, (k, lab, v, fmt, note, used) in enumerate(items, 2):
        wa.cell(i, 1, lab).font = BLK; c = wa.cell(i, 2, v); c.font = BLUE; c.fill = YEL; c.number_format = fmt; wa.cell(i, 3, "assumption").font = BLK; wa.cell(i, 4, note).font = BLK; wa.cell(i, 5, used).font = BLK; ref[k] = f"Assumptions!$B${i}"
    er = len(items) + 2; wa.cell(er, 1, "Effective base renewal rate (base + shift), used by all formulas").font = BOLD
    c = wa.cell(er, 2, f"={ref['r0']}+{ref['shift']}"); c.font = BLK; c.number_format = PCT; wa.cell(er, 3, "formula").font = BLK; ref["r0e"] = f"Assumptions!$B${er}"
    r0 = len(items) + 5; wa.cell(r0 - 1, 1, "Commission by channel (HYPOTHETICAL: channel codes are not contract evidence)").font = BOLD
    hdr(wa, r0, ["Channel", "Commission rate"])
    for j, ch in enumerate(["A", "B", "L"], r0 + 1):
        wa.cell(j, 1, ch).font = BLK; c = wa.cell(j, 2, AS["channels_hypothetical"]["commission"][ch]); c.font = BLUE; c.fill = YEL; c.number_format = PCT
    comm_rng = {"ch": f"Assumptions!$A${r0+1}:$A${r0+3}", "base": f"Assumptions!$B${r0+1}:$B${r0+3}"}
    wa.column_dimensions["A"].width = 70; wa.column_dimensions["B"].width = 16; wa.column_dimensions["C"].width = 14; wa.column_dimensions["D"].width = 44; wa.column_dimensions["E"].width = 62
    def dv(ws_, cell, lo, hi, msg):
        d = DataValidation(type="decimal", operator="between", formula1=str(lo), formula2=str(hi), showErrorMessage=True, errorTitle="Invalid value", error=msg); ws_.add_data_validation(d); d.add(cell)
    lim = {"r0": (0, 1), "shift": (-0.5, 0.5), "elasticity": (0, 10), "adv": (0, 5), "intended": (-1, 3), "real3": (0, 1), "delay": (0, 12), "max_ret": (0, 1), "min_ret": (0, 1), "var": (0, 0.5), "fixed": (0, 500), "stranded": (0, 1), "level": (0.5, 2.5)}
    for k, (lo, hi) in lim.items(): dv(wa, ref[k].split("!")[1].replace("$", ""), lo, hi, f"{k} must be between {lo} and {hi}")
    for j in range(r0 + 1, r0 + 4): dv(wa, f"B{j}", 0, 0.5, "Commission must be between 0% and 50%")
    # ---------------- Live_Demo ----------------
    wd = wb.create_sheet("Live_Demo"); AR = lambda k: ref[k]
    wd["A1"] = "LIVE DEMO: SEG05 Targeted scenario. Change ONE input on 'Assumptions' and watch this page recalculate."; wd["A1"].font = Font(name=F, bold=True, size=13)
    wd["A2"] = "Column B is a LIVE FORMULA. Column C is a STATIC copy of the published baseline (pasted values, never recalculates). Column D = B minus C. FORECAST under synthetic assumptions, not observed results."; wd["A2"].font = BLK
    wd["A3"] = '=IF(ABS(B24-C24)+1000*ABS(B14-C14)<0.5,"STATUS: AT PUBLISHED BASELINE","STATUS: ASSUMPTIONS CHANGED. Reset the Assumptions inputs you edited to return to baseline.")'; wd["A3"].font = Font(name=F, bold=True, color="C00000")
    hdr(wd, 5, ["Input in force (live link, edit it on Assumptions)", "Live value", "Published baseline (static)", "Change", "What it means"])
    inp = [("Elasticity: retention points lost per 1.0 of price change  [EDIT Assumptions!B4]", "=" + AR("elasticity"), DEC, "Price response: retention points lost per 1.0 (100%) of achieved rate change. At +13.5% achieved, 1.0 loses 13.5 points, 1.5 loses 20.25 points"),
           ("Base renewal rate (with what-if shift)  [EDIT Assumptions!B3]", "=" + AR("r0e"), PCT, "Renewal rate if price is unchanged"),
           ("Adverse selection: claims uplift per unit of extra lapse  [EDIT Assumptions!B5]", "=" + AR("adv"), DEC, "Leavers are assumed to be better risks, so stayers cost more"),
           ("Realisation of intended rate (Targeted)", "=" + AR("real3"), PCT, "Share of the intended change actually achieved")]
    for i, (lab, f_, fmt, note) in enumerate(inp, 6):
        wd.cell(i, 1, lab).font = BLK; c = wd.cell(i, 2, f_); c.font = GRN; c.number_format = fmt; wd.cell(i, 5, note).font = BLK
    # workings block (rows 34 to 39): one row per channel, columns grouped No action | Targeted
    W0 = 34; wd.cell(W0 - 1, 1, "WORKINGS (all live formulas). Read across: inputs pasted from Python, then the No action calculation, then the Targeted calculation.").font = BOLD
    wh = ["Channel", "Policies", "Premium (claims-testable)", "Expected claims (dev-adjusted)", "Commission rate",
          "NO ACTION retention", "NO ACTION premium", "NO ACTION claims", "NO ACTION commission", "NO ACTION variable expense", "NO ACTION fixed expense", "NO ACTION margin",
          "TARGETED achieved rate", "TARGETED retention", "TARGETED claims uplift", "TARGETED premium", "TARGETED claims", "TARGETED commission", "TARGETED variable expense", "TARGETED fixed expense", "TARGETED margin",
          "Bridge: price", "Bridge: volume", "Bridge: adverse selection"]
    hdr(wd, W0, wh)
    x5 = cells[cells.segment == SEGID].sort_values("Channel").reset_index(drop=True)
    assert len(x5) == 3
    R1, RN = W0 + 1, W0 + len(x5)
    for n_, r in enumerate(x5.itertuples()):
        i = R1 + n_
        for j, v in enumerate([r.Channel, int(r.n), float(r.A), float(r.C)], 1):
            c = wd.cell(i, j, v); c.font = BLUE if j > 1 else BLK
            if j > 1: c.number_format = NUM
        f = {5: f"=INDEX({comm_rng['base']},MATCH($A{i},{comm_rng['ch']},0))",
             6: f"=MIN({ref['max_ret']},MAX({ref['min_ret']},{ref['r0e']}))",
             7: f"=$C{i}*F{i}",
             8: f"=$D{i}*F{i}*(1+{ref['adv']}*MAX(0,{ref['r0e']}-F{i}))*{ref['level']}",
             9: f"=$E{i}*G{i}", 10: f"={ref['var']}*G{i}", 11: f"={ref['fixed']}*$B{i}*(F{i}+{ref['stranded']}*(1-F{i}))",
             12: f"=G{i}-H{i}-I{i}-J{i}-K{i}",
             13: f"={ref['intended']}*{ref['real3']}*(12-{ref['delay']})/12",
             14: f"=MIN({ref['max_ret']},MAX({ref['min_ret']},{ref['r0e']}-{ref['elasticity']}*M{i}))",
             15: f"={ref['adv']}*MAX(0,{ref['r0e']}-N{i})",
             16: f"=$C{i}*(1+M{i})*N{i}", 17: f"=$D{i}*N{i}*(1+O{i})*{ref['level']}",
             18: f"=$E{i}*P{i}", 19: f"={ref['var']}*P{i}", 20: f"={ref['fixed']}*$B{i}*(N{i}+{ref['stranded']}*(1-N{i}))",
             21: f"=P{i}-Q{i}-R{i}-S{i}-T{i}",
             22: f"=$C{i}*N{i}*M{i}*(1-$E{i}-{ref['var']})",
             23: f"=($C{i}*N{i}*(1-$E{i}-{ref['var']})-$D{i}*N{i}*{ref['level']}-{ref['fixed']}*$B{i}*(N{i}+{ref['stranded']}*(1-N{i})))-L{i}",
             24: f"=-$D{i}*N{i}*O{i}*{ref['level']}"}
        for col, fx in f.items():
            c = wd.cell(i, col, fx); c.font = BLK; c.number_format = PCT if col in (5, 6, 13, 14, 15) else NUM
    tr = RN + 1; wd.cell(tr, 1, "Total").font = BOLD
    for col in (2, 3, 4, 7, 8, 9, 10, 11, 12, 16, 17, 18, 19, 20, 21, 22, 23, 24):
        c = wd.cell(tr, col, f"=SUM({L(col)}{R1}:{L(col)}{RN})"); c.font = BOLD; c.number_format = NUM
    rr = lambda col: f"{col}{R1}:{col}{RN}"
    chain = [("Intended rate change", f"={AR('intended')}", PCT, "Proposed first-step ceiling, not an approved rate"),
             ("Achieved rate change (intended x realisation)", f"=M{R1}", PCT, "+15% x 90%"),
             ("Expected SEG05 retention", f"=SUMPRODUCT({rr('B')},{rr('N')})/B{tr}", PCT, "Base renewal - elasticity x achieved rate change"),
             ("Retained policies", f"=SUMPRODUCT({rr('B')},{rr('N')})", NUM, "Policies x retention"),
             ("Retained policies if no action", f"=SUMPRODUCT({rr('B')},{rr('F')})", NUM, "Policies x base renewal"),
             ("Fewer retained policies vs no action", "=B16-B15", NUM, "Volume given up"),
             ("Adverse-selection claims uplift", f"=O{R1}", PCT, "Adverse-selection factor x retention shortfall"),
             ("Premium", f"=P{tr}", NUM, "Premium x (1 + achieved rate) x retention"),
             ("Claims", f"=Q{tr}", NUM, "Expected claims x retention x (1 + uplift)"),
             ("Commission, variable and fixed expense", f"=R{tr}+S{tr}+T{tr}", NUM, "Fixed expense is partly stranded on leavers"),
             ("SEG05 underwriting margin, Targeted", "=B19-B20-B21", NUM, "Premium - claims - expenses (still loss-making if negative)"),
             ("SEG05 underwriting margin, no action", f"=L{tr}", NUM, "Same chain at zero rate change"),
             ("INCREMENTAL IMPROVEMENT vs no action", "=B22-B23", NUM, "The headline figure"),
             ("  of which higher price on retained policies", f"=V{tr}", NUM, "Bridge component"),
             ("  of which volume change", f"=W{tr}", NUM, "Bridge component (positive because SEG05 is modelled loss-making)"),
             ("  of which adverse selection", f"=X{tr}", NUM, "Bridge component")]
    hdr(wd, 11, ["SEG05 Targeted chain (all three channels of SEG05)", "Live (formula)", "Published baseline (static)", "Change", "Formula logic"])
    for i, (lab, f_, fmt, note) in enumerate(chain, 12):
        bold = lab.startswith("INCREMENTAL"); wd.cell(i, 1, lab).font = BOLD if bold else BLK; c = wd.cell(i, 2, f_); c.font = BOLD if bold else BLK; c.number_format = fmt; wd.cell(i, 5, note).font = BLK
        d_ = wd.cell(i, 4, f"=B{i}-C{i}"); d_.number_format = fmt; d_.font = BLK
    for i in range(6, 10):
        d_ = wd.cell(i, 4, f"=B{i}-C{i}"); d_.number_format = wd.cell(i, 2).number_format
    if demo_base:
        for r_, v_ in demo_base.items():
            c = wd.cell(r_, 3, v_); c.font = BLK; c.fill = GREY; c.number_format = wd.cell(r_, 2).number_format
    wd.column_dimensions["A"].width = 74; wd.column_dimensions["B"].width = 18; wd.column_dimensions["C"].width = 24; wd.column_dimensions["D"].width = 18; wd.column_dimensions["E"].width = 78
    for col in range(6, 25): wd.column_dimensions[L(col)].width = 16
    wd.sheet_properties.tabColor = "1BAF7A"; wd.freeze_panes = "A5"; wb["Assumptions"].sheet_properties.tabColor = "2A78D6"

    # ---------------- SEG05_Rate_Build: step-by-step technical rate indication, live formulas (moved out of the slides) ----------------
    tp_ = pd.read_parquet(ROOT / "data/processed/technical_pricing_2003.parquet"); sc_ = pd.read_parquet(ROOT / "data/processed/scored_2003.parquet"); sc_ = sc_[sc_.Year == 2003]
    x_ = tp_[tp_.segment == SEGID].merge(sc_, on="IDpol"); mf_ = [c for c in sc_.columns if c.startswith("mu_f_")]
    nn_ = len(x_); fr_ = float(x_[mf_].sum(axis=1).mean()); capc_ = float(x_.cost_capped_total.sum()); sev_ = capc_ / float(x_[mf_].sum().sum()); devc_ = float(x_.claims_dev_model.sum()); obs_ = float(x_.claims_dev_observed.sum())
    clm_ = int(seg.set_index("segment").loc[SEGID, "claims"]) if "claims" in seg.columns else int(pd.read_csv(TAB / "s11_segment_indications.csv").set_index("segment").loc[SEGID, "claims"])
    PP_ = AS["pricing"]; wr = wb.create_sheet("SEG05_Rate_Build")
    wr["A1"] = f"{SEGID} technical rate indication, built step by step (LIVE formulas on the blue inputs). Conditional on synthetic loadings and assumed development. Not an approved rate."; wr["A1"].font = Font(name=F, bold=True, size=13)
    hdr(wr, 3, ["Step", "Value", "Type", "Logic"])
    rb = [("Policy records in segment", nn_, "Input (Python)", "Claims-testable 2003 records", NUM), ("Claims in segment", clm_, "Input (Python)", "Observed claim count", NUM),
          ("Frequency: expected claims per policy record", fr_, "Input (Python GLM)", "Mean of summed frequency-model predictions", "0.0000"), ("Severity: mean capped cost per claim", sev_, "Input (Python GLM)", "Capped at 30,000", NUM),
          ("Capped expected cost", "=B4*B6*B7", "Formula", "Policies x frequency x severity", NUM), ("Large-loss load and development factor", devc_ / capc_, "Input (assumed)", "Synthetic development and large-loss load", "0.0000"),
          ("Modelled claims cost (developed)", "=B8*B9", "Formula", "Capped cost x factor", NUM), ("Observed claims cost (developed)", obs_, "Input (Python)", "Segment's own experience, same development", NUM),
          ("Full-credibility claim count", 1082, "Input (judgement)", "(1.645 / 0.05)^2, conventional benchmark", NUM), ("Credibility Z", "=MIN(1,SQRT(B5/B12))", "Formula", "min(1, sqrt(claims / benchmark))", "0.000"),
          ("Blended claims cost", "=B13*B11+(1-B13)*B10", "Formula", "Z x observed + (1 - Z) x modelled", NUM), ("Fixed expense per policy", float(PP_["fixed_expense_per_policy"]), "Input (synthetic)", "", NUM),
          ("Claims plus fixed expense", "=B14+B15*B4", "Formula", "", NUM), ("Commission rate", float(PP_["commission_rate"]), "Input (synthetic)", "", PCT), ("Variable expense rate", float(PP_["variable_expense_rate"]), "Input (synthetic)", "", PCT),
          ("Target margin", float(PP_["target_margin"]), "Input (synthetic)", "", PCT), ("Required premium", "=B16/(1-B17-B18-B19)", "Formula", "Divide by (1 - commission - variable expense - margin)", NUM),
          ("Current premium (annual basis, not earned)", float(x_.basis_premium.sum()), "Input (Python)", "Claims-testable basis", NUM), ("RATE INDICATION", "=B20/B21-1", "Formula", "Required / current - 1", "+0.0%;-0.0%"),
          ("Python result (static)", float(seg.set_index("segment").loc[SEGID, "ind_blended"]) if "ind_blended" in seg.columns else float(pd.read_csv(TAB / "s11_segment_indications.csv").set_index("segment").loc[SEGID, "ind_blended"]), "Static", "Published value for reconciliation", "+0.0%;-0.0%"), ("Difference (should be zero)", "=B22-B23", "Check", "", "0.0000%")]
    for i, (a_, v_, t_, n_, f2) in enumerate(rb, 4):
        wr.cell(i, 1, a_).font = BOLD if a_ in ("RATE INDICATION", "Required premium") else BLK; c = wr.cell(i, 2, v_); c.number_format = f2; c.font = GRN if t_.startswith("Input") else BLK; wr.cell(i, 3, t_).font = BLK; wr.cell(i, 4, n_).font = BLK
    wr.column_dimensions["A"].width = 52; wr.column_dimensions["B"].width = 16; wr.column_dimensions["C"].width = 20; wr.column_dimensions["D"].width = 60; wr.sheet_properties.tabColor = "1BAF7A"
    VISIBLE = ["Live_Demo", "Assumptions", "SEG05_Rate_Build", "README"]
    wb._sheets = [wb[n] for n in VISIBLE]
    wb.active = 0
    meta["seg"] = SEGID
    wb.save(path)


def _force_auto_calc(path):
    """LibreOffice omits calcMode; set automatic calculation and full recalculation on open so Excel never shows stale values."""
    import zipfile, re, os, tempfile
    tmp = str(path) + ".tmp"
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for it in zin.infolist():
            data = zin.read(it.filename)
            if it.filename == "xl/workbook.xml":
                x = data.decode("utf-8"); x = re.sub(r"<calcPr[^>]*/>", '<calcPr calcMode="auto" fullCalcOnLoad="1" iterate="false" refMode="A1"/>', x); data = x.encode("utf-8")
            zout.writestr(it, data)
    os.replace(tmp, path)


def recalc(path):
    """Recalculate with LibreOffice (headless convert), rewrite in place, and count formula errors."""
    import tempfile, os
    from openpyxl import load_workbook
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice: raise RuntimeError("LibreOffice not found: cannot verify workbook")
    with tempfile.TemporaryDirectory() as td:
        subprocess.run([soffice, "--headless", "--calc", "--convert-to", "xlsx:Calc MS Excel 2007 XML", "--outdir", td, str(path)], capture_output=True, text=True, timeout=180, check=True)
        shutil.copy(os.path.join(td, os.path.basename(path)), path)
    _force_auto_calc(path)
    wbv = load_workbook(path, data_only=True); wbf = load_workbook(path)
    nform = sum(1 for ws in wbf for row in ws.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("="))
    errs = sum(1 for ws in wbv for row in ws.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("#"))
    return dict(status="success", total_formulas=nform, total_errors=errs)


def run():
    ck = Checks(STEP); path = ROOT / "excel" / "portfolio_remediation_model.xlsx"; build(path)
    res = recalc(path)
    from openpyxl import load_workbook as lw
    import tempfile, os
    ROWS = list(range(6, 10)) + list(range(12, 28))
    _w = lw(path, data_only=True)["Live_Demo"]; base = {r: _w.cell(r, 2).value for r in ROWS}
    build(path, base); res = recalc(path)
    ck.add("recalculation succeeded with zero formula errors", res.get("status") == "success" and res.get("total_errors", 1) == 0, str({k: res.get(k) for k in ("status", "total_formulas", "total_errors")}))
    wb = lw(path, data_only=True); ld_ = wb["Live_Demo"]
    ck.add("workbook has exactly four tabs and none hidden", wb.sheetnames == ["Live_Demo", "Assumptions", "SEG05_Rate_Build", "README"] and all(w.sheet_state == "visible" for w in wb), str(wb.sheetnames))
    s14 = pd.read_csv(TAB / "s14_scenario_summary.csv").set_index("scenario"); br = pd.read_csv(TAB / "s14_profit_bridge.csv", index_col=0)
    T3 = SC[2]; inc_py = float(s14.loc[T3, "margin"] - s14.loc[SC[0], "margin"])
    ck.add("Live_Demo incremental improvement equals the Python engine Targeted margin change within 0.01", abs(ld_["B24"].value - inc_py) < 0.01, f"{ld_['B24'].value:,.2f} vs {inc_py:,.2f}")
    bd = max(abs(ld_["B25"].value - br.loc[T3, "price"]), abs(ld_["B26"].value - br.loc[T3, "volume"]), abs(ld_["B27"].value - br.loc[T3, "adverse_selection"]))
    ck.add("Live_Demo bridge components equal the Python bridge within 0.01", bd < 0.01, f"max abs diff {bd:.6f}")
    ck.add("Live_Demo bridge components add to the incremental improvement", abs(ld_["B25"].value + ld_["B26"].value + ld_["B27"].value - ld_["B24"].value) < 0.01)
    ck.add("Live_Demo retention is 71.5% at baseline", abs(ld_["B14"].value - 0.715) < 1e-9, f"{ld_['B14'].value:.4f}")
    ck.add("Live_Demo shows baseline status and zero change", str(ld_["A3"].value).startswith("STATUS: AT PUBLISHED BASELINE") and abs(ld_["D24"].value) < 1e-6)
    rbw = wb["SEG05_Rate_Build"]; ck.add("SEG05_Rate_Build formula chain reproduces the Python rate indication", abs(rbw["B24"].value) < 1e-9 and abs(rbw["B22"].value - rbw["B23"].value) < 1e-9, f"{rbw['B22'].value:+.4%}")
    wa_ = lw(path)
    lab = lambda pre: [f"B{r}" for r in range(2, 40) if str(wa_["Assumptions"].cell(r, 1).value).startswith(pre)][0]
    shift_cell, el_row, ad_row = lab("What-if"), lab("Elasticity"), lab("Adverse selection")
    ck.add("lever cells are where the guide says: B3 shift, B4 elasticity, B5 adverse selection", (shift_cell, el_row, ad_row) == ("B3", "B4", "B5"), str((shift_cell, el_row, ad_row)))

    def variant(edits):
        with tempfile.TemporaryDirectory() as td:
            vp = os.path.join(td, "v.xlsx"); w2 = lw(path)
            for (sh, addr), val in edits.items(): w2[sh][addr] = val
            w2.save(vp); recalc(vp); return lw(vp, data_only=True)
    pick = lambda l_: {k_: l_[c_].value for k_, c_ in dict(retention="B14", retained="B15", fewer="B17", uplift="B18", premium="B19", claims="B20", expense="B21", margin="B22", incremental="B24", price="B25", volume="B26", adverse="B27").items()}
    sens = pd.read_csv(TAB / "s15_one_at_a_time.csv").set_index("sensitivity")
    vd = variant({("Assumptions", el_row): 1.5}); ld2 = vd["Live_Demo"]; meta["demo_elast15"] = pick(ld2)
    py_e = float(sens.loc["Retention: high elasticity (1.5)", "delta_Targeted repricing"])
    ck.add("elasticity 1.5 recalculates the chain and equals the Python high-elasticity scenario within 0.01", abs(ld2["B14"].value - (0.85 - 1.5 * 0.135)) < 1e-9 and abs(ld2["B24"].value - py_e) < 0.01 and str(ld2["A3"].value).startswith("STATUS: ASSUMPTIONS CHANGED"), str(meta["demo_elast15"]))
    v10 = variant({("Assumptions", shift_cell): -0.10}); l10 = v10["Live_Demo"]; meta["demo_ret10"] = pick(l10)
    py_r = float(sens.loc["Base retention 10 points worse (75%)", "delta_Targeted repricing"])
    ck.add("retention shift of -10 points gives SEG05 retention 61.5% and equals the Python base-retention-75% scenario within 0.01", abs(l10["B14"].value - 0.615) < 1e-9 and abs(l10["B24"].value - py_r) < 0.01 and l10["B24"].value > 0, f"{l10['B14'].value:.4f}, {l10['B24'].value:,.0f} vs {py_r:,.0f}")
    vd2 = variant({("Assumptions", el_row): 1.5, ("Assumptions", ad_row): 0.5}); meta["demo_combo"] = dict(incremental=vd2["Live_Demo"]["B24"].value, retention=vd2["Live_Demo"]["B14"].value)
    with tempfile.TemporaryDirectory() as td_:
        vp_ = os.path.join(td_, "r.xlsx"); w4 = lw(path); w4["Assumptions"][el_row] = 1.5; w4["Assumptions"][el_row] = 1.0; w4.save(vp_); recalc(vp_); w5 = lw(vp_, data_only=True)["Live_Demo"]
        ck.add("restoring elasticity to 1.0 returns Live_Demo to the published baseline", str(w5["A3"].value).startswith("STATUS: AT PUBLISHED BASELINE") and abs(w5["B24"].value - ld_["B24"].value) < 1e-6)
    save_result(STEP, dict(demo_retention_minus10=meta["demo_ret10"], demo_elasticity_1_5=meta["demo_elast15"], demo_combined=meta["demo_combo"], file="excel/portfolio_remediation_model.xlsx", formulas=res.get("total_formulas"), max_diff=abs(ld_["B24"].value - inc_py), bridge_max_diff=bd))
    log_evidence("S19", "Give a reviewer an editable model that recalculates and agrees with the Python engine.", "openpyxl workbook with four tabs: assumptions, a live SEG05 Targeted chain with channel workings, the SEG05 rate build and a README; recalculated in LibreOffice and compared with Python output.",
                 "src/reporting/step19_excel.py; excel/portfolio_remediation_model.xlsx", f"{ck.summary()}. {res.get('total_formulas')} formulas, {res.get('total_errors')} errors; max difference to Python {abs(ld_['B24'].value - inc_py):.6f}.",
                 "Retention, elasticity, adverse selection, expenses, claims level, realisation and the intended price change flow through live formulas.", "Lets a reviewer test the SEG05 retention story without Python.", "Covers SEG05 only. The four-strategy comparison is produced by the Python engine. Channel inputs come from the Python pipeline.", "Done", "n/a", "Deck and papers")
    ck.finish(); print("S19 done", ck.summary())


if __name__ == "__main__":
    run()
