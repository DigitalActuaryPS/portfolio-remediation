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
    wb = Workbook()
    # ---------------- README ----------------
    ws = wb.active; ws.title = "README"
    lines = ["Portfolio remediation: underwriting scenario model", "",
             "WHAT THIS IS: a forecast model for one renewal cycle on the 2003 French motor book (public CASdatasets extract). Every scenario result is a FORECAST UNDER SYNTHETIC ASSUMPTIONS, not observed performance and not a fact about Allianz.",
             "HOW TO USE: edit the BLUE cells with yellow fill on 'Assumptions' and the blue intended-change cells on 'Scenario_Inputs'. Summary, Cells, Ladder and Checks recalculate. Black = formula, blue = input, green = link to another sheet.",
             "LIVE QUESTION, 'what if retention is 10 points worse?': set Assumptions 'What-if shift in base renewal rate' to -10%. Summary row 'Margin change vs no action' and the Checks sheet update immediately.",
             "LIVE DEMO SHEET: 'Live_Demo' shows the SEG05 Targeted chain (retention, retained policies, premium, claims, expenses, margin, incremental improvement, bridge) as live formulas beside a static copy of the published baseline. Edit one input on 'Assumptions' (elasticity, cell B4), read 'Live_Demo', then reset. A status line says whether you are at the published baseline.",
             "TABS: five are visible (Live_Demo, Assumptions, SEG05_Rate_Build, Summary, README). The calculation engine and audit sheets (Cells, Scenario_Inputs, Ladder, Checks, Segments, Sensitivities, Simulation, Ladder_Stress, Phase_A_Validation, Fair_Value_Plan, Limitations) are hidden, not deleted, and still drive the visible tabs: right-click any tab > Unhide to audit.",
             "TAB COLOURS: green = live formulas; grey = STATIC Python output (does not recalculate); red = controls.",
             "UNITS: currency units of the source data (unspecified). Premium is the claims-testable annual premium, not earned premium. Claims are paid-to-date capped at 30,000 plus large-loss load and development, not ultimate.",
             "CELL DATA: 'Cells' columns A to F (segment, channel, policies, premium, expected claims, large-loss part) come from the Python pipeline (S11 blended claims). They are hardcoded inputs from that step and are not re-estimated here.",
             "RECONCILIATION: 'Summary' shows the formula result next to the Python engine result and their difference. A difference other than zero means the workbook and engine disagree.",
             "STATIC SHEETS (grey tabs): 'Segments', 'Sensitivities', 'Simulation', 'Ladder_Stress', 'Phase_A_Validation', 'Fair_Value_Plan' are Python outputs pasted as values. They do NOT change when you edit assumptions here. To refresh them: edit config/assumptions.yaml and run `make phaseC phaseD phaseF` (or `make all`). Items that need a refit (claims development, model specification, credibility) can only change that way.",
             "DATA TYPES: OBSERVED = policy counts, annual premium, paid claims. MODELLED = expected claims (GLM and credibility blend). SYNTHETIC = every rate, expense, retention, elasticity, adverse-selection and realisation value. HYPOTHETICAL = channel commission terms. Nothing here is a measured elasticity, an earned premium or an ultimate loss ratio.",
             "CONTROLS: the 'Checks' sheet flags cap breaches, impossible assumption values, reconciliation breaks and bridge residuals. Summary row 2 shows the overall status.",
             "NOT INCLUDED: new business, growth, multi-year phasing, reserves, tax, investment income, reinsurance.",
             "HYPOTHETICAL: channel B commission target and success weight are placeholders, not contract terms.",
             "RECOMMENDATION STATUS: SEG05 is a priority candidate for further validation and controlled pilot design. The +15% step is a proposed first-step ceiling, not an approved or implementation decision. No pilot has been run.",
             "RETENTION: the Targeted scenario assumes SEG05 retention falls from 85% to about 71.5% (about 415 fewer policies, -16%). This is a synthetic assumption, not evidence about customer behaviour. Sheet 'Phase_A_Validation' (static) shows what drives the gain and how combined adverse assumptions can remove the SEG05 deficiency.",
             "AUTHORSHIP: AI-assisted analytical work directed through iterative business and technical review. I set the questions, scope and assumptions and reviewed the outputs and conclusions. The code was written by the AI and checked through automated tests and cross-checks."]
    for i, t in enumerate(lines, 1):
        c = ws.cell(i, 1, t); c.font = BOLD if i == 1 else BLK; c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.column_dimensions["A"].width = 130
    # ---------------- Assumptions ----------------
    wa = wb.create_sheet("Assumptions"); hdr(wa, 1, ["Parameter", "Value", "Type", "Note"])
    items = [("r0", "Base renewal rate at zero price change", P["r0"], PCT, "synthetic"), ("shift", "What-if: shift in base renewal rate (percentage points; -10% = 10 points worse)", 0.0, PCT, "what-if lever; default 0"), ("elasticity", "Elasticity: retention points lost per 1.0 price change", P["elasticity"], DEC, "synthetic; low 0.5, high 1.5"),
             ("adv", "Adverse selection: claims uplift per unit of extra lapse", P["adverse_selection"], DEC, "synthetic; low 0, high 0.5"), ("max_ret", "Maximum retention", P["max_ret"], PCT, "synthetic"),
             ("min_ret", "Minimum retention", P["min_ret"], PCT, "synthetic floor"), ("var", "Variable expense rate", P["var"], PCT, "synthetic, from brief"),
             ("margin", "Target underwriting margin", P["margin"], PCT, "synthetic, from brief"), ("fixed", "Fixed expense per policy (currency units)", P["fixed"], NUM, "synthetic"),
             ("stranded", "Share of fixed expense stranded on lapsed policies", P["stranded"], PCT, "synthetic"), ("level", "Claims level multiplier (1.00 = model)", 1.0, DEC, "stress lever"),
             ("sr", "Claims saving rate on large-loss part (base 0)", P["savings_rate"], PCT, "no saving assumed; upside sensitivity only"), ("delay", "Implementation delay (months)", P["delay_months"], '0', "synthetic"),
             ("cap", "Proposed commercial guardrail on price change per renewal cycle (flagged on Checks and Scenario_Inputs, not enforced)", AS["fairness"]["max_annual_increase"], PCT, "proposed guardrail, management judgement; not an actuarial optimum"),
             ("real1", "Realisation, scenario 1 No action", 1.0, PCT, "fixed at 100%"), ("real2", "Realisation, scenario 2 Full technical", AS["implementation"]["full_realisation"], PCT, "synthetic"),
             ("real3", "Realisation, scenario 3 Targeted", AS["implementation"]["targeted_realisation"], PCT, "synthetic"), ("real4", "Realisation, scenario 4 Blended", AS["implementation"]["blended_realisation"], PCT, "synthetic"),
             ("succ", "HYPOTHETICAL: probability channel commission renegotiation succeeds", AS["channels_hypothetical"]["commission_cut_success"], PCT, "hypothetical")]
    ref = {}
    for i, (k, lab, v, fmt, note) in enumerate(items, 2):
        wa.cell(i, 1, lab).font = BLK; c = wa.cell(i, 2, v); c.font = BLUE; c.fill = YEL; c.number_format = fmt; wa.cell(i, 3, "assumption").font = BLK; wa.cell(i, 4, note).font = BLK; ref[k] = f"Assumptions!$B${i}"
    er = len(items) + 2; wa.cell(er, 1, "Effective base renewal rate (r0 + shift), used by all formulas").font = BOLD
    c = wa.cell(er, 2, f"={ref['r0']}+{ref['shift']}"); c.font = BLK; c.number_format = PCT; wa.cell(er, 3, "formula").font = BLK; ref["r0e"] = f"Assumptions!$B${er}"
    r0 = len(items) + 5; wa.cell(r0 - 1, 1, "Commission by channel (HYPOTHETICAL: channel codes are not contract evidence)").font = BOLD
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
            f["retention"] = f"=MIN({ref['max_ret']},MAX({ref['min_ret']},{ref['r0e']}-{ref['elasticity']}*{col('p_eff')}))"
            f["claims_uplift"] = f"={ref['adv']}*MAX(0,{ref['r0e']}-{col('retention')})"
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
    # ================= controls, ladder and static-sheet labelling (added after senior actuarial review) =================
    cap_ref = ref["cap"]
    # input validation (stops impossible values at entry)
    def dv(ws, cell, lo, hi, msg):
        d = DataValidation(type="decimal", operator="between", formula1=str(lo), formula2=str(hi), showErrorMessage=True, errorTitle="Invalid value", error=msg); ws.add_data_validation(d); d.add(cell)
    lim = {"r0": (0, 1), "shift": (-0.5, 0.5), "elasticity": (0, 10), "adv": (0, 5), "max_ret": (0, 1), "min_ret": (0, 1), "var": (0, 0.5), "margin": (-0.2, 0.5), "fixed": (0, 500), "stranded": (0, 1),
           "level": (0.5, 2.5), "sr": (0, 0.5), "delay": (0, 12), "cap": (0, 1), "real1": (0, 1), "real2": (0, 1), "real3": (0, 1), "real4": (0, 1), "succ": (0, 1)}
    for k, (lo, hi) in lim.items(): dv(wa, ref[k].split("!")[1].replace("$", ""), lo, hi, f"{k} must be between {lo} and {hi}")
    for j in range(r0 + 1, r0 + 4):
        for col in "BC": dv(wa, f"{col}{j}", 0, 0.5, "Commission must be between 0% and 50%")
    di = DataValidation(type="decimal", operator="between", formula1="-1", formula2="3", showErrorMessage=True, errorTitle="Invalid price change", error="Price change must be between -100% and +300%"); wi.add_data_validation(di); di.add("B2:E13")
    # cap flag on every intended-change cell and a per-row status
    red = PatternFill("solid", bgColor="FFC7CE", fgColor="FFC7CE")
    wi.conditional_formatting.add("B2:E13", CellIsRule(operator="notBetween", formula=["-" + cap_ref, cap_ref], fill=red))
    wi.cell(1, 8, "Guardrail status (scenarios 3 and 4)").font = HDR; wi.cell(1, 8).fill = HFILL
    for i in range(2, 14): wi.cell(i, 8, f'=IF(MAX(MAX(D{i}:E{i}),-MIN(D{i}:E{i}))>{cap_ref},"BEYOND GUARDRAIL","within guardrail")').font = BLK
    wi.cell(16, 1, "Red cells are beyond the proposed guardrail (an increase or a decrease larger than the guardrail). Scenario 2 (full technical repricing) is a benchmark and is expected to exceed it. The guardrail is flagged, not enforced: nothing stops you typing a larger number.").font = BLK
    wi.column_dimensions["H"].width = 30

    # ---------------- Ladder (live) ----------------
    SEGID = seg[seg.recommended_action == "Priority candidate: validate, then pilot"].segment.iloc[0] if (seg.recommended_action == "Priority candidate: validate, then pilot").any() else None
    lad_static = pd.read_csv(TAB / "s23_rate_action_ladder.csv") if (TAB / "s23_rate_action_ladder.csv").exists() else None
    if SEGID is not None and lad_static is not None:
        wl = wb.create_sheet("Ladder"); wl.cell(1, 1, f"Rate-action ladder for {SEGID} (LIVE formulas, same engine as Cells). Forecast under synthetic assumptions. The +15% step is a proposed first-step ceiling for pilot design, not an approved rate and not an optimum. The scenario assumes a large retention loss.").font = BOLD
        steps = [("No change", 0.0), ("+5%", 0.05), ("+10%", 0.10), ("+15% (proposed first-step ceiling)", 0.15), ("+20%", 0.20), ("Full indicated", float(lad_static.intended_change.iloc[-1]))]
        hdr(wl, 3, ["Step", "Intended change (input)"]); 
        for j, (lab, pv) in enumerate(steps, 4):
            wl.cell(j, 1, lab).font = BLK; c = wl.cell(j, 2, pv); c.font = BLUE; c.fill = YEL; c.number_format = PCT
        sc3 = cells[cells.segment == SEGID].reset_index(drop=True); hdr(wl, 12, ["Step", "Channel", "Policies", "Premium", "Expected claims", "Intended", "Effective", "Retention", "Claims uplift", "Premium out", "Claims out", "Comm rate", "Commission", "Variable", "Fixed", "Margin", "Required"])
        row = 13
        for j, (lab, pv) in enumerate(steps):
            for r in sc3.itertuples():
                wl.cell(row, 1, lab).font = BLK; wl.cell(row, 2, r.Channel).font = BLK
                for col, v in ((3, int(r.n)), (4, float(r.A)), (5, float(r.C))): c = wl.cell(row, col, v); c.font = BLUE; c.number_format = NUM
                f = {6: f"=$B${4+j}", 7: f"=F{row}*{ref['real3']}*(12-{ref['delay']})/12", 8: f"=MIN({ref['max_ret']},MAX({ref['min_ret']},{ref['r0e']}-{ref['elasticity']}*G{row}))",
                     9: f"={ref['adv']}*MAX(0,{ref['r0e']}-H{row})", 10: f"=D{row}*(1+G{row})*H{row}", 11: f"=E{row}*H{row}*(1+I{row})*{ref['level']}",
                     12: f"=INDEX({comm_rng['base']},MATCH(B{row},{comm_rng['ch']},0))", 13: f"=L{row}*J{row}", 14: f"={ref['var']}*J{row}",
                     15: f"={ref['fixed']}*C{row}*(H{row}+{ref['stranded']}*(1-H{row}))", 16: f"=J{row}-K{row}-M{row}-N{row}-O{row}",
                     17: f"=(K{row}+O{row})/(1-L{row}-{ref['var']}-{ref['margin']})"}
                for col, fx in f.items():
                    c = wl.cell(row, col, fx); c.font = BLK; c.number_format = PCT if col in (6, 7, 8, 9, 12) else NUM
                row += 1
        last = row - 1
        hdr(wl, 31, ["Step", "Intended", "Policies retained", "Retention", "Premium", "Claims", "Margin", "Margin change vs no change", "Residual deficiency (required - premium)", "Residual as % of premium", "Average increase per policy", "Guardrail check"])
        for j, (lab, pv) in enumerate(steps):
            r_ = 32 + j; rr = lambda col: f"${col}$13:${col}${last}"
            wl.cell(r_, 1, lab).font = BLK; c = wl.cell(r_, 2, f"=B{4+j}"); c.number_format = PCT
            wl.cell(r_, 3, f'=SUMPRODUCT(({rr("A")}=$A{r_})*{rr("C")}*{rr("H")})').number_format = NUM
            wl.cell(r_, 4, f"=C{r_}/SUMIFS({rr('C')},{rr('A')},$A{r_})").number_format = PCT
            for col, src in ((5, "J"), (6, "K"), (7, "P")): wl.cell(r_, col, f'=SUMIFS({rr(src)},{rr("A")},$A{r_})').number_format = NUM
            wl.cell(r_, 8, f"=G{r_}-$G$32").number_format = NUM
            wl.cell(r_, 9, f'=SUMIFS({rr("Q")},{rr("A")},$A{r_})-E{r_}').number_format = NUM; wl.cell(r_, 10, f"=I{r_}/E{r_}").number_format = PCT
            wl.cell(r_, 11, f'=SUMIFS({rr("D")},{rr("A")},$A{r_})/SUMIFS({rr("C")},{rr("A")},$A{r_})*{ref["real3"]}*(12-{ref["delay"]})/12*B{r_}').number_format = NUM
            wl.cell(r_, 12, f'=IF(B{r_}>{cap_ref},"ABOVE GUARDRAIL","within guardrail")')
        wl.cell(39, 1, "Stress columns for this ladder (downside, severe, retention 10 points worse) are in the static sheet 'Ladder_Stress'. To test retention live, change the what-if shift on Assumptions.").font = BLK
        wl.column_dimensions["A"].width = 22
        for cl_ in "BCDEFGHIJKLMNOPQ": wl.column_dimensions[cl_].width = 17
        wl.sheet_properties.tabColor = "1BAF7A"
        wst = wb.create_sheet("Ladder_Stress"); wst.cell(1, 1, f"STATIC: Python output (S23). {SEGID} margin change vs no action under stress, same shock applied to no action. Does not recalculate.").font = BOLD
        cols_ = [c_ for c_ in lad_static.columns if c_.startswith("incremental_margin") or c_ in ("rate_action", "intended_change", "retention", "residual_deficiency_pct_of_premium")]
        hdr(wst, 2, cols_)
        for i, r in enumerate(lad_static[cols_].itertuples(index=False), 3):
            for j, v in enumerate(r, 1):
                c = wst.cell(i, j, float(v) if isinstance(v, (float, np.floating)) else v); c.font = BLK; c.number_format = PCT if cols_[j - 1] in ("intended_change", "retention", "residual_deficiency_pct_of_premium") else NUM
        wst.column_dimensions["A"].width = 34
        for cl_ in "BCDEFGHI": wst.column_dimensions[cl_].width = 24
        wst.sheet_properties.tabColor = "9A9993"; wst.cell(1, 1).fill = GREY

    # ---------------- Checks (controls) ----------------
    wk = wb.create_sheet("Checks"); wk.cell(1, 1, "Controls and exception checks. REVIEW = needs attention. INFO = expected or informational.").font = BOLD
    hdr(wk, 3, ["Control", "Result", "Limit", "Status", "Meaning"])
    n_tot = int(cells.n.sum()); A_tot = float(cells.A.sum())
    chk = [
        ("Scenario 2 segments beyond the guardrail, up or down (benchmark scenario)", f'=COUNTIF(Scenario_Inputs!C2:C13,">"&{cap_ref})+COUNTIF(Scenario_Inputs!C2:C13,"<"&-{cap_ref})', "n/a", lambda r: f'=IF(B{r}=0,"PASS","INFO")', "Full technical repricing is a benchmark and is expected to breach."),
        ("Scenario 3 (Targeted) segments beyond the guardrail", f'=COUNTIF(Scenario_Inputs!D2:D13,">"&{cap_ref})+COUNTIF(Scenario_Inputs!D2:D13,"<"&-{cap_ref})', 0, lambda r: f'=IF(B{r}<=C{r},"PASS","REVIEW")', "A recommended scenario must not breach the proposed guardrail."),
        ("Scenario 4 (Blended) segments beyond the guardrail", f'=COUNTIF(Scenario_Inputs!E2:E13,">"&{cap_ref})+COUNTIF(Scenario_Inputs!E2:E13,"<"&-{cap_ref})', 0, lambda r: f'=IF(B{r}<=C{r},"PASS","REVIEW")', "A recommended scenario must not breach the proposed guardrail."),
        ("Smallest expense-and-margin denominator (1 - commission - variable - margin), base and blended commission", f"=1-MAX(MAX(Assumptions!B{r0+1}:B{r0+3}),MAX(Assumptions!D{r0+1}:D{r0+3}))-{ref['var']}-{ref['margin']}", 0.05, lambda r: f'=IF(B{r}>C{r},"PASS","REVIEW")', "Required premium divides by this. Near zero or negative is invalid."),
        ("Effective base renewal rate between 0% and 100%", f"={ref['r0e']}", 1, lambda r: f'=IF(AND(B{r}>=0,B{r}<=C{r}),"PASS","REVIEW")', "Retention cannot be outside 0 to 100%."),
        ("Minimum retention not above maximum retention", f"={ref['max_ret']}-{ref['min_ret']}", 0, lambda r: f'=IF(B{r}>=C{r},"PASS","REVIEW")', "Floor must not exceed ceiling."),
        ("Elasticity, adverse selection and stranded share are non-negative", f"=MIN({ref['elasticity']},{ref['adv']},{ref['stranded']})", 0, lambda r: f'=IF(B{r}>=C{r},"PASS","REVIEW")', "Negative values reverse the direction of the response."),
        ("Policies in Cells equal the validated 2003 cohort", f"=SUM(Cells!C{r1}:C{rN})", n_tot, lambda r: f'=IF(B{r}=C{r},"PASS","REVIEW")', "Cell data must partition the cohort."),
        ("Premium in Cells equals the claims-testable premium total", f"=SUM(Cells!D{r1}:D{rN})", A_tot, lambda r: f'=IF(ABS(B{r}-C{r})<1,"PASS","REVIEW")', "Premium reconciliation to the Python pipeline."),
        ("Lowest retention in any cell, any scenario", "=MIN(" + ",".join(rng(k, "retention") for k in range(4)) + ")", f"={ref['min_ret']}", lambda r: f'=IF(B{r}>=C{r}-0.000001,"PASS","REVIEW")', "Retention must respect the floor."),
        ("Largest bridge residual (must be zero)", f"=MAX(ABS(Summary!D{rs+3}),ABS(Summary!E{rs+3}),ABS(Summary!C{rs+3}))", 0.001, lambda r: f'=IF(B{r}<C{r},"PASS","REVIEW")', "Components must add to the margin change."),
        ("Largest difference to the Python engine (margin, premium, retained)", f"=MAX(ABS(Summary!B{pr+5}),ABS(Summary!C{pr+5}),ABS(Summary!D{pr+5}),ABS(Summary!E{pr+5}),ABS(Summary!B{pr+2}),ABS(Summary!E{pr+2}))", 1, lambda r: f'=IF(B{r}<C{r},"PASS","INFO")', "Zero at the published assumptions. A non-zero value after you edit inputs is expected: the Python results are static."),
    ]
    for i, (lab, f_, lim_, st, note) in enumerate(chk, 4):
        wk.cell(i, 1, lab).font = BLK; wk.cell(i, 2, f_).font = BLK; c = wk.cell(i, 3, lim_); c.font = BLUE if not isinstance(lim_, str) else BLK; wk.cell(i, 4, st(i)).font = BOLD; wk.cell(i, 5, note).font = BLK
        wk.cell(i, 2).number_format = '#,##0.000;(#,##0.000);0'; wk.cell(i, 3).number_format = '#,##0.000;(#,##0.000);0'
    last_chk = 3 + len(chk)
    wk.conditional_formatting.add(f"D4:D{last_chk}", CellIsRule(operator="equal", formula=['"REVIEW"'], fill=red))
    wk.column_dimensions["A"].width = 78; wk.column_dimensions["B"].width = 16; wk.column_dimensions["C"].width = 14; wk.column_dimensions["D"].width = 10; wk.column_dimensions["E"].width = 90
    wk.sheet_properties.tabColor = "E34948"
    wsu["A2"] = f'=IF(COUNTIF(Checks!D4:D{last_chk},"REVIEW")=0,"CONTROLS: all pass (see Checks)","CONTROLS: "&COUNTIF(Checks!D4:D{last_chk},"REVIEW")&" item(s) need review (see Checks)")'; wsu["A2"].font = BOLD

    # live recommendation tests on Summary
    t0 = wsu.max_row + 2; wsu.cell(t0, 1, "Live recommendation tests (change any blue input and read these)").font = BOLD
    tests = [("Targeted repricing beats no action?", '=IF(D15>0,"Yes","No")'), ("Blended remediation beats no action?", '=IF(E15>0,"Yes","No")'), ("Full technical repricing beats no action?", '=IF(C15>0,"Yes","No")'),
             ("Highest point-estimate margin change among scenarios 2 to 4", '=INDEX(C3:E3,MATCH(MAX(C15:E15),C15:E15,0))'), ("Scenario 3 guardrail breaches", "=Checks!B5"), ("Scenario 4 guardrail breaches", "=Checks!B6")]
    for i, (lab, f_) in enumerate(tests, t0 + 1): wsu.cell(i, 1, lab).font = BLK; wsu.cell(i, 2, f_).font = BOLD
    wsu.cell(t0 + 8, 1, "Point estimates only. Selection in the pipeline uses the pre-set Gate G4 rule on simulated outcomes, not the largest point estimate; this workbook does not rerun the simulation.").font = BLK

    # ---------------- static sheets: banners, tab colours, extra columns ----------------
    for nm in ("Segments", "Sensitivities"):
        w_ = wb[nm]; w_.cell(1, 1).value = "STATIC (Python output, does not recalculate). " + str(w_.cell(1, 1).value); w_.cell(1, 1).fill = GREY; w_.sheet_properties.tabColor = "9A9993"
    s22s = pd.read_csv(TAB / "s22_segment_robustness.csv").set_index("segment") if (TAB / "s22_segment_robustness.csv").exists() else None
    oos = pd.read_csv(TAB / "s22_repeated_split_ae_by_segment.csv").set_index("segment") if (TAB / "s22_repeated_split_ae_by_segment.csv").exists() else None
    if s22s is not None:
        wg = wb["Segments"]; base_c = wg.max_column + 1
        for j, h in enumerate(["S22 min indication across scenarios", "S22 max indication across scenarios", "Out-of-sample model A/E relative to portfolio (24 splits)"]): 
            c = wg.cell(2, base_c + j, h); c.font = HDR; c.fill = HFILL; c.alignment = Alignment(wrap_text=True)
        for i in range(3, wg.max_row + 1):
            sg_ = wg.cell(i, 2).value
            if sg_ in s22s.index:
                for j, v in enumerate([s22s.loc[sg_, "min"], s22s.loc[sg_, "max"], oos.loc[sg_, "relative_to_portfolio"]]):
                    c = wg.cell(i, base_c + j, float(v)); c.font = BLK; c.number_format = PCT if j < 2 else '0.00'
        for j in range(3): wg.column_dimensions[L(base_c + j)].width = 22
    mcs = pd.read_csv(TAB / "s15_monte_carlo_summary.csv"); wm = wb.create_sheet("Simulation")
    wm.cell(1, 1, "STATIC (Python output, S15). Conditional simulation: outcomes under synthetic distributions, NOT real-world probabilities of success.").font = BOLD; wm.cell(1, 1).fill = GREY
    mcs2 = mcs.rename(columns={"prob_positive": "share_of_draws_improving (conditional)"}); hdr(wm, 3, list(mcs2.columns))
    for i, r in enumerate(mcs2.itertuples(index=False), 4):
        for j, v in enumerate(r, 1): c = wm.cell(i, j, float(v) if isinstance(v, (float, np.floating)) else v); c.font = BLK; c.number_format = '0.0%' if "share" in mcs2.columns[j - 1] or "prob" in mcs2.columns[j - 1] else NUM
    nm_ = ["Risks the distributions do NOT capture:", "- model-form error beyond the segment-level cost shocks (e.g. a wrong factor structure)", "- competitor reaction and market-wide price moves", "- regulatory or fair-value intervention",
           "- claims inflation and social-inflation shocks, correlated with lapse behaviour", "- new business, mix drift and multi-year effects", "- reserving surprises on a paid-to-date basis (no ultimate claims in the data)", "- operational failure in implementing the change"]
    for i, t_ in enumerate(nm_, 9): wm.cell(i, 1, t_).font = BOLD if i == 9 else BLK
    wm.column_dimensions["A"].width = 34
    for cl_ in "BCDEFGHI": wm.column_dimensions[cl_].width = 18
    wm.sheet_properties.tabColor = "9A9993"
    # ---------------- Phase A validation (static) and fair-value plan ----------------
    S24 = get_results()["S24"]; dcm = S24["decomposition"]; brg = dcm["bridge"]; wv = wb.create_sheet("Phase_A_Validation")
    wv.cell(1, 1, "STATIC (Python output, S24). SEG05 validation, adverse assumption bundles and what drives the Targeted gain. Synthetic scenario values; does not recalculate.").font = BOLD; wv.cell(1, 1).fill = GREY
    r_ = 3; hdr(wv, r_, ["Targeted action on SEG05", "Before", "After"]); r_ += 1
    for a_, b_, c_ in [("Retention", dcm["retention_before"], dcm["retention_after"]), ("Policies retained", dcm["retained_before"], dcm["retained_after"]), ("Premium", dcm["premium_before"], dcm["premium_after"]), ("Claims", dcm["claims_before"], dcm["claims_after"]), ("Margin (still loss-making)", dcm["margin_before"], dcm["margin_after"])]:
        wv.cell(r_, 1, a_).font = BLK
        for j, v in enumerate([b_, c_], 2): c = wv.cell(r_, j, float(v)); c.font = BLK; c.number_format = PCT if a_ == "Retention" else NUM
        r_ += 1
    for a_, v in [("Gain: higher premium on retained policies", brg["price"]), ("Gain: fewer loss-making policies (volume)", brg["volume"]), ("Adverse selection assumption", brg["adverse_selection"]), ("Total change in margin", dcm["delta_margin"])]:
        wv.cell(r_, 1, a_).font = BLK; c = wv.cell(r_, 3, float(v)); c.font = BLK; c.number_format = NUM; r_ += 1
    wv.cell(r_, 1, "Retention and adverse selection are synthetic assumptions, not evidence about customer behaviour. The volume gain exists only because SEG05 is modelled as loss-making.").font = BLK; r_ += 2
    bt_ = pd.read_csv(TAB / "s24_seg05_compound_downside.csv"); hdr(wv, r_, ["SEG05 adverse assumption bundle", "Blended indication", "Bootstrap P5", "Bootstrap P95"]); r_ += 1
    for x in bt_.itertuples():
        wv.cell(r_, 1, x.scenario).font = BLK
        for j, v in enumerate([x.seg05, x.boot_p5, x.boot_p95], 2): c = wv.cell(r_, j, float(v)); c.font = BLK; c.number_format = PCT
        r_ += 1
    wv.cell(r_, 1, f"Uniform cost level at which the SEG05 point indication reaches zero: {S24['breakeven_claims_level']:.2f} of modelled and observed cost. Bundles are a stress, not a forecast.").font = BLK; r_ += 2
    ev_ = S24["rules"]; rp_ = S24["repeats"]; hdr(wv, r_, ["Honest-split validation (70/30 by policyholder)", "Result"]); r_ += 1
    for a_, b_ in [("Repeats", rp_["n"]), ("Validation cost slope, mean", f"{rp_['slope_V_mean']:.2f}"), ("Validation A/E bottom three / top three deciles", f"{rp_['ae_bottom3']:.2f} / {rp_['ae_top3']:.2f}"), ("P1 slope adjustment as base-case change", f"fails: improves {ev_['p1_improve_share_all']:.0%} of splits (needs 70%)"),
                   ("P2 SEG05 recovered", f"{round(ev_['p2a_recovered_B']*rp_['n'])} of {rp_['n']}"), ("Validation observed gap: median / P10 / minimum", f"{ev_['p2b_median_B']:+.0%} / {ev_['p2b_p10_B']:+.0%} / {ev_['p2b_min_B']:+.0%}"), ("Independence", "one year, overlapping splits: not future-year evidence")]:
        wv.cell(r_, 1, a_).font = BLK; wv.cell(r_, 2, b_).font = BLK; r_ += 1
    wv.column_dimensions["A"].width = 62
    for cl_ in "BCD": wv.column_dimensions[cl_].width = 26
    wv.sheet_properties.tabColor = "9A9993"
    fvp_ = pd.read_csv(TAB / "s16_fair_value_review_plan.csv"); wf = wb.create_sheet("Fair_Value_Plan")
    wf.cell(1, 1, "STATIC (Python output, S16). Proposed fair-value review: owners, evidence and decision gate. Premium adequacy and customer value are assessed separately. Nobody has been engaged.").font = BOLD; wf.cell(1, 1).fill = GREY
    hdr(wf, 3, list(fvp_.columns))
    for i, rr in enumerate(fvp_.itertuples(index=False), 4):
        for j, v in enumerate(rr, 1): c = wf.cell(i, j, v); c.font = BLK; c.alignment = Alignment(wrap_text=True, vertical="top")
    for cl_, w_ in zip("ABCDE", (44, 28, 70, 24, 28)): wf.column_dimensions[cl_].width = w_
    wf.sheet_properties.tabColor = "9A9993"
    wlm = wb.create_sheet("Limitations"); lims = ["Limitations (visible by design)", "No exposure period: premium is an annual-basis figure, not earned premium.", "No reserves or ultimate claims: all claims are paid to date; development factors are synthetic.",
            "No actual commission or expense data: every loading is a synthetic assumption.", "Retention response, adverse selection and realisation are synthetic, not measured.", "One renewal cycle on the 2003 cohort; no new business or growth.",
            "The original held-out cost A/E of 0.88 over-predicted; repeated splits average close to 1, so sampling variability is material. Calibration uncertainty remains and bias is not excluded: validation shows compressed risk spread (S24). Nothing is corrected for here.", "Stability of SEG05 across repeated splits is not adequacy: the splits come from one year, and combined adverse assumptions can remove the deficiency (sheet Phase_A_Validation).", "No pilot has been run and no stakeholder has approved anything.", "The 2004 data are partial and are used as a diagnostic only.",
            "French motor is a method demonstration and says nothing about Allianz travel experience."]
    for i, t_ in enumerate(lims, 1): wlm.cell(i, 1, t_).font = BOLD if i == 1 else BLK
    wlm.column_dimensions["A"].width = 130
    # ---------------- Live_Demo: SEG05 Targeted chain, all live formulas ----------------
    wd = wb.create_sheet("Live_Demo"); AR = lambda k: ref[k]
    wd["A1"] = "LIVE DEMO: SEG05 Targeted scenario. Change ONE input on 'Assumptions' and watch this page recalculate."; wd["A1"].font = Font(name=F, bold=True, size=13)
    wd["A2"] = "Column B is a LIVE FORMULA. Column C is a STATIC copy of the published baseline (pasted values, never recalculates). Column D = B minus C. FORECAST under synthetic assumptions, not observed results."; wd["A2"].font = BLK
    wd["A3"] = '=IF(ABS(B24-C24)+1000*ABS(B14-C14)<0.5,"STATUS: AT PUBLISHED BASELINE","STATUS: ASSUMPTIONS CHANGED. Reset Assumptions!" & "'+AR("elasticity").split("!")[1].replace("$","")+'" & " to its starting value to return to baseline.")'; wd["A3"].font = Font(name=F, bold=True, color="C00000")
    hdr(wd, 5, ["Input in force (live link, edit it on Assumptions)", "Live value", "Published baseline (static)", "Change", "What it means"])
    inp = [("Elasticity: retention points lost per 1.0 of price change  [EDIT Assumptions!" + AR("elasticity").split("!")[1].replace("$", "") + "]", "=" + AR("elasticity"), DEC, "Price response: retention points lost per 1.0 (100%) of achieved rate change. At +13.5% achieved, 1.0 loses 13.5 points, 1.5 loses 20.25 points"),
           ("Base renewal rate (with what-if shift)", "=" + AR("r0e"), PCT, "Renewal rate if price is unchanged"),
           ("Adverse selection: claims uplift per unit of extra lapse", "=" + AR("adv"), DEC, "Leavers are assumed to be better risks, so stayers cost more"),
           ("Realisation of intended rate (Targeted)", "=" + AR("real3"), PCT, "Share of the intended change actually achieved")]
    for i, (lab, f_, fmt, note) in enumerate(inp, 6):
        wd.cell(i, 1, lab).font = BLK; c = wd.cell(i, 2, f_); c.font = GRN; c.number_format = fmt; wd.cell(i, 5, note).font = BLK
    hdr(wd, 11, ["SEG05 Targeted chain (all three channels of SEG05)", "Live (formula)", "Published baseline (static)", "Change", "Formula logic"])
    chain = [("Intended rate change", "=Scenario_Inputs!$D$6", PCT, "Proposed first-step ceiling, not an approved rate"),
             ("Achieved rate change (intended x realisation)", "=Cells!$AP$15", PCT, "+15% x 90%"),
             ("Expected SEG05 retention", "=SUMPRODUCT(Cells!$C$15:$C$17,Cells!$AQ$15:$AQ$17)/SUM(Cells!$C$15:$C$17)", PCT, "Base renewal - elasticity x achieved rate change"),
             ("Retained policies", "=SUMPRODUCT(Cells!$C$15:$C$17,Cells!$AQ$15:$AQ$17)", NUM, "Policies x retention"),
             ("Retained policies if no action", "=SUMPRODUCT(Cells!$C$15:$C$17,Cells!$I$15:$I$17)", NUM, "Policies x base renewal"),
             ("Fewer retained policies vs no action", "=B16-B15", NUM, "Volume given up"),
             ("Adverse-selection claims uplift", "=Cells!$AR$15", PCT, "Adverse-selection factor x retention shortfall"),
             ("Premium", "=SUM(Cells!$AS$15:$AS$17)", NUM, "Premium x (1 + achieved rate) x retention"),
             ("Claims (net of any saving)", "=SUM(Cells!$AT$15:$AT$17)-SUM(Cells!$AU$15:$AU$17)", NUM, "Expected claims x retention x (1 + uplift)"),
             ("Commission, variable and fixed expense", "=SUM(Cells!$AW$15:$AW$17)+SUM(Cells!$AX$15:$AX$17)+SUM(Cells!$AY$15:$AY$17)", NUM, "Fixed expense is partly stranded on leavers"),
             ("SEG05 underwriting margin, Targeted", "=B19-B20-B21", NUM, "Premium - claims - expenses (still loss-making if negative)"),
             ("SEG05 underwriting margin, no action", "=SUM(Cells!$R$15:$R$17)", NUM, "Same chain at zero rate change"),
             ("INCREMENTAL IMPROVEMENT vs no action", "=B22-B23", NUM, "The headline figure"),
             ("  of which higher price on retained policies", "=SUM(Cells!$BC$15:$BC$17)", NUM, "Bridge component"),
             ("  of which volume change", "=SUM(Cells!$BB$15:$BB$17)", NUM, "Bridge component (positive because SEG05 is modelled loss-making)"),
             ("  of which adverse selection", "=SUM(Cells!$BD$15:$BD$17)", NUM, "Bridge component"),
             ("Portfolio incremental margin, Targeted (Summary)", "=Summary!$D$15", NUM, "Only SEG05 is repriced, so this equals the SEG05 improvement"),
             ("Targeted beats no action?", "=Summary!$B$42", "General", "Live recommendation test"),
             ("Best point estimate among scenarios 2 to 4", "=Summary!$B$45", "General", "Highest point estimate is not the recommendation: see evidence rule"),
             ("Controls", "=Summary!$A$2", "General", "From the Checks sheet")]
    for i, (lab, f_, fmt, note) in enumerate(chain, 12):
        bold = lab.startswith("INCREMENTAL"); wd.cell(i, 1, lab).font = BOLD if bold else BLK; c = wd.cell(i, 2, f_); c.font = BOLD if bold else BLK; c.number_format = fmt; wd.cell(i, 5, note).font = BLK
        if fmt != "General": d_ = wd.cell(i, 4, f"=B{i}-C{i}"); d_.number_format = fmt; d_.font = BLK
    for i in range(6, 10):
        d_ = wd.cell(i, 4, f"=B{i}-C{i}"); d_.number_format = wd.cell(i, 2).number_format
    if demo_base:
        for r_, v_ in demo_base.items():
            c = wd.cell(r_, 3, v_); c.font = BLK; c.fill = GREY; c.number_format = wd.cell(r_, 2).number_format
    wd.column_dimensions["A"].width = 74; wd.column_dimensions["B"].width = 18; wd.column_dimensions["C"].width = 24; wd.column_dimensions["D"].width = 14; wd.column_dimensions["E"].width = 78
    wd.sheet_properties.tabColor = "1BAF7A"; wd.freeze_panes = "A5"
    for nm_, col_ in (("Summary", "1BAF7A"), ("Cells", "1BAF7A"), ("Assumptions", "2A78D6"), ("Scenario_Inputs", "2A78D6")): wb[nm_].sheet_properties.tabColor = col_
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
    VISIBLE = ["Live_Demo", "Assumptions", "SEG05_Rate_Build", "Summary", "README"]
    HIDDEN = ["Scenario_Inputs", "Ladder", "Checks", "Cells", "Segments", "Sensitivities", "Simulation", "Ladder_Stress", "Phase_A_Validation", "Fair_Value_Plan", "Limitations"]
    wb._sheets = [wb[n] for n in VISIBLE + HIDDEN if n in wb.sheetnames]
    for n_ in HIDDEN:
        if n_ in wb.sheetnames: wb[n_].sheet_state = "hidden"
    wb.active = 0
    meta["checks_rows"] = (4, last_chk); meta["ladder_rows"] = (32, 37); meta["seg"] = SEGID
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
    from openpyxl import load_workbook as _lw
    _w = _lw(path, data_only=True)["Live_Demo"]; base = {r: _w.cell(r, 2).value for r in list(range(6, 10)) + list(range(12, 29))}
    build(path, base); res = recalc(path)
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
    # ---- controls, ladder and what-if tests added after review ----------------------------------------------------------------
    import tempfile, os
    from openpyxl import load_workbook as lw
    c0, c1 = meta["checks_rows"]; wk = wb["Checks"]
    stat = [wk.cell(r, 4).value for r in range(c0, c1 + 1)]
    ck.add("no control shows REVIEW at the published assumptions", "REVIEW" not in stat, str(stat))
    ck.add("Summary row 2 reports controls passing", str(s["A2"].value).startswith("CONTROLS: all pass"), str(s["A2"].value))
    ladp = pd.read_csv(TAB / "s23_rate_action_ladder.csv"); wl = wb["Ladder"]; ld = 0.0
    for j in range(len(ladp)): ld = max(ld, abs(wl.cell(32 + j, 8).value - ladp.incremental_margin.iloc[j]), abs(wl.cell(32 + j, 7).value - ladp.margin.iloc[j]))
    ck.add("live ladder reproduces the Python ladder (margin and margin change) within 0.01", ld < 0.01, f"max abs diff {ld:.6f}")
    sens = pd.read_csv(TAB / "s15_one_at_a_time.csv").set_index("sensitivity")

    def variant(edits):
        with tempfile.TemporaryDirectory() as td:
            vp = os.path.join(td, "v.xlsx"); w2 = lw(path)
            for (sh, addr), val in edits.items(): w2[sh][addr] = val
            w2.save(vp); recalc(vp); w3 = lw(vp, data_only=True); return w3
    wa_ = lw(path); shift_cell = [f"B{r}" for r in range(2, 40) if str(wa_["Assumptions"].cell(r, 1).value).startswith("What-if: shift")][0]
    v = variant({("Assumptions", shift_cell): -0.10}); sv = v["Summary"]
    row = sens.loc["Base retention 10 points worse (75%)"]; dd = max(abs(sv["C15"].value - row["delta_Full technical repricing"]), abs(sv["D15"].value - row["delta_Targeted repricing"]), abs(sv["E15"].value - row["delta_Blended remediation"]))
    ck.add("what-if 'retention 10 points worse' in Excel equals the Python engine at base retention 75% (all three strategies) within 0.01", dd < 0.01, f"max abs diff {dd:.6f}")
    v2 = variant({("Scenario_Inputs", "D2"): 0.30}); a2 = v2["Summary"]["A2"].value
    ck.add("a Targeted price change above the guardrail turns the control to REVIEW", str(a2).startswith("CONTROLS: 1") or "need review" in str(a2), str(a2))
    mrow = [r for r in range(2, 40) if wa_["Assumptions"].cell(r, 1).value == "Target underwriting margin"][0]
    v3 = variant({("Assumptions", f"B{mrow}"): 0.68}); st3 = [v3["Checks"].cell(r, 4).value for r in range(c0, c1 + 1)]
    ck.add("an impossible expense-and-margin combination is flagged REVIEW", "REVIEW" in st3, str(st3))
    ck.add("static sheets are labelled STATIC", all(str(wb[n].cell(1, 1).value).startswith("STATIC") for n in ("Segments", "Sensitivities", "Simulation", "Ladder_Stress", "Phase_A_Validation", "Fair_Value_Plan")))
    # ---- live demo checks: elasticity 1.0 -> 1.5, adverse selection 0.25 -> 0.50, and reset ----------------------------------------------------
    ld_ = wb["Live_Demo"]; ck.add("Live_Demo incremental improvement equals Summary Targeted margin change at baseline", abs(ld_["B24"].value - s["D15"].value) < 0.01 and abs(ld_["B28"].value - s["D15"].value) < 0.01, f"{ld_['B24'].value:,.1f}")
    rbw = wb["SEG05_Rate_Build"]; ck.add("SEG05_Rate_Build formula chain reproduces the Python rate indication", abs(rbw["B24"].value) < 1e-9 and abs(rbw["B22"].value - rbw["B23"].value) < 1e-9, f"{rbw['B22'].value:+.4%}")
    ck.add("Live_Demo shows baseline status and zero change", str(ld_["A3"].value).startswith("STATUS: AT PUBLISHED BASELINE") and abs(ld_["D24"].value) < 1e-6)
    ck.add("Live_Demo bridge components add to the incremental improvement", abs(ld_["B25"].value + ld_["B26"].value + ld_["B27"].value - ld_["B24"].value) < 0.01)
    el_row = [f"B{r}" for r in range(2, 40) if str(wa_["Assumptions"].cell(r, 1).value).startswith("Elasticity")][0]; ad_row = [f"B{r}" for r in range(2, 40) if str(wa_["Assumptions"].cell(r, 1).value).startswith("Adverse selection")][0]
    vd = variant({("Assumptions", el_row): 1.5}); ld2 = vd["Live_Demo"]
    meta["demo_elast15"] = {k_: ld2[c_].value for k_, c_ in dict(retention="B14", retained="B15", fewer="B17", uplift="B18", premium="B19", claims="B20", expense="B21", margin="B22", incremental="B24", price="B25", volume="B26", adverse="B27", portfolio="B28").items()}
    ck.add("elasticity 1.5 recalculates retention, premium, claims, expenses, margin and improvement", abs(ld2["B14"].value - (0.85 - 1.5 * 0.135)) < 1e-9 and ld2["B19"].value != ld_["B19"].value and ld2["B20"].value != ld_["B20"].value and ld2["B21"].value != ld_["B21"].value and ld2["B24"].value != ld_["B24"].value and str(ld2["A3"].value).startswith("STATUS: ASSUMPTIONS CHANGED"), str(meta["demo_elast15"]))
    wi_row = [f"B{r}" for r in range(2, 40) if str(wa_["Assumptions"].cell(r, 1).value).startswith("What-if")][0]
    v10 = variant({("Assumptions", wi_row): -0.10}); l10 = v10["Live_Demo"]
    meta["demo_ret10"] = {k_: l10[c_].value for k_, c_ in dict(retention="B14", retained="B15", fewer="B17", uplift="B18", premium="B19", claims="B20", expense="B21", margin="B22", incremental="B24", price="B25", volume="B26", adverse="B27", portfolio="B28").items()}
    ck.add("retention shift of -10 points recalculates SEG05 retention to 61.5% and keeps Targeted positive", abs(l10["B14"].value - 0.615) < 1e-9 and l10["B24"].value > 0 and str(l10["A3"].value).startswith("STATUS: ASSUMPTIONS CHANGED"), f"{l10['B14'].value:.4f}, {l10['B24'].value:,.0f}")
    vd2 = variant({("Assumptions", el_row): 1.5, ("Assumptions", ad_row): 0.5}); meta["demo_combo"] = dict(incremental=vd2["Live_Demo"]["B24"].value, retention=vd2["Live_Demo"]["B14"].value, best=vd2["Live_Demo"]["B30"].value)
    vr = variant({("Assumptions", el_row): 1.5}); vr_ = lw(path)  # reset test: restore original value in a changed copy
    with tempfile.TemporaryDirectory() as td_:
        vp_ = os.path.join(td_, "r.xlsx"); w4 = lw(path); w4["Assumptions"][el_row] = 1.5; w4["Assumptions"][el_row] = 1.0; w4.save(vp_); recalc(vp_); w5 = lw(vp_, data_only=True)["Live_Demo"]
        ck.add("restoring elasticity to 1.0 returns Live_Demo to the published baseline", str(w5["A3"].value).startswith("STATUS: AT PUBLISHED BASELINE") and abs(w5["B24"].value - ld_["B24"].value) < 1e-6)
    save_result(STEP, dict(demo_retention_minus10=meta["demo_ret10"], demo_elasticity_1_5=meta["demo_elast15"], demo_combined=meta["demo_combo"], file="excel/portfolio_remediation_model.xlsx", formulas=res.get("total_formulas"), max_diff=worst, ladder_max_diff=ld, whatif_max_diff=dd))
    log_evidence("S19", "Give underwriters an editable model that recalculates and agrees with the Python engine.", "openpyxl workbook with assumptions, scenario inputs, 36-cell engine for four scenarios, summary, bridge and reconciliation; recalculated in LibreOffice and compared with Python output.",
                 "src/reporting/step19_excel.py; excel/portfolio_remediation_model.xlsx", f"{ck.summary()}. {res.get('total_formulas')} formulas, {res.get('total_errors')} errors; max difference to Python {worst:.6f}.",
                 "Editable levers (retention, adverse selection, commission, expense, claims level, realisation, intended price change) flow through live formulas.", "Lets a pricing or finance reviewer test the recommendation without Python.", "Static sheets (Segments, Sensitivities) do not recalculate. Cell inputs come from the Python pipeline.", "Done", "n/a", "Deck and papers")
    ck.finish(); print("S19 done", ck.summary())


if __name__ == "__main__":
    run()
