"""STEP 17: portfolio monitoring dashboard (self-contained static HTML with Plotly). Not a Power BI file.
Every panel carries a badge: OBSERVED (2003 history), MODEL (fitted), SCENARIO (synthetic forecast), PROPOSED (needs a future data feed)."""
import html
import pandas as pd, numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from src.common import *

STEP = "S17"
BADGE = {"OBSERVED": "#1a56a0", "MODEL": "#6250d6", "SCENARIO": "#b25a00", "PROPOSED": "#52514e"}
FONT = dict(family="Inter, system-ui, sans-serif", size=12, color=INK)


def lay(fig, h=340, legend=True, title=None, xt=None, yt=None, margin=None):
    fig.update_layout(height=h, paper_bgcolor=SURF, plot_bgcolor=SURF, font=FONT, margin=margin or dict(l=60, r=20, t=30, b=50), showlegend=legend,
                      legend=dict(orientation="h", y=-0.22, x=0), title=dict(text=title, x=0, font=dict(size=13)) if title else None)
    fig.update_xaxes(gridcolor=GRID, linecolor=GRID, title=xt, zeroline=False); fig.update_yaxes(gridcolor=GRID, linecolor=GRID, title=yt, zeroline=False)
    return fig


def panel(title, badge, fig=None, body=None, note=None, wide=False):
    div = fig.to_html(full_html=False, include_plotlyjs=False, config=dict(displaylogo=False, responsive=True)) if fig is not None else ""
    return (f'<section class="card{" wide" if wide else ""}"><div class="ph"><h3>{html.escape(title)}</h3><span class="badge" style="background:{BADGE[badge]}">{badge}</span></div>'
            f'{div}{body or ""}{f"<p class=note>{html.escape(note)}</p>" if note else ""}</section>')


def table_html(df, fmt=None, cls="tbl"):
    fmt = fmt or {}
    th = "".join(f"<th>{html.escape(str(c))}</th>" for c in df.columns)
    rows = ""
    for r in df.itertuples(index=False):
        rows += "<tr>" + "".join(f"<td>{html.escape(fmt[c](v) if c in fmt else (f'{v:,.2f}' if isinstance(v, float) else str(v)))}</td>" for c, v in zip(df.columns, r)) + "</tr>"
    return f'<div class="scroll"><table class="{cls}"><thead><tr>{th}</tr></thead><tbody>{rows}</tbody></table></div>'


def run():
    ck = Checks(STEP); R = get_results(); AS = assumptions()
    T = lambda n: pd.read_csv(TAB / f"{n}.csv")
    s5, s11, s12, s14, s15, s16 = R["S05"], R["S11"], R["S12"], R["S14"], R["S15"], R["S16"]
    port = s5["portfolio_2003"]; pm = s11["portfolio"]
    seg = T("s12_segment_priorities"); dec = T("s10_premium_decile_test"); dec = dec[dec.basis.str.startswith("headline")]
    gt = T("s06_by_guarantee_2003"); ae = T("s09_test_decile_ae_cost"); chp = T("s08_channel_profile"); chae = T("s08_channel_actual_vs_expected")
    fac = T("s10_paid_to_premium_by_factor"); smm = T("s14_scenario_summary"); sens = T("s15_one_at_a_time"); mcs = T("s15_monte_carlo_summary"); mcd = T("s15_monte_carlo_draws")
    risk = T("s16_risk_register"); ws = T("s16_workstream_tracker"); dep = T("s16_dependencies"); iv = T("s13_interventions"); comp = T("s10_premium_components")
    n = int(port["policy_years"]) if "policy_years" in port else 32111
    sel = s15["selected_strategy"][2:]

    # ---------------- KPI definitions with thresholds and credibility (proposed measures) ----------------
    kpi = pd.DataFrame([
        ("Segment actual / expected cost", "Observed capped cost / model expected cost, per segment", 1.0, "Amber above 1.10, red above 1.15 for two quarters", "At least 270 paying claims in the window (Z about 0.5) or report 'insufficient evidence'", "Policy-year exposure, claims paid and reserved"),
        ("Renewal rate versus plan", "Renewed / due, per repriced segment", f"{AS['retention']['base_retention']:.0%} base (assumption)", "Amber 5 points below plan, red 10 points below", "At least 1,000 policies due in the segment", "Renewal and lapse file"),
        ("Realised versus planned price change", "Average written rate change / planned", "100%", "Amber below 90%, red below 75%", "Whole segment, no sampling", "Written premium by policy"),
        ("TPL large losses (above 30,000)", "Count and cost per rolling 12 months", f"{R['S07']['claims_above_cap_all']} over the full extract", "Amber at 1.5x, red at 2x baseline rate", "Poisson interval; one event is not a trend", "Claim file with payment dates"),
        ("Claims-testable paid-to-premium", "Capped paid / claims-testable premium, per segment", f"{port['paid_to_premium_claims_basis']:.2f} (2003 uncapped, paid basis)", "Outside baseline 90% interval for two quarters", "Cluster bootstrap by policyholder", "Earned premium, claims on accident-date basis"),
        ("Share of claims on zero-premium cover", "Claims with no mapped premium / all claims", "About 1% (2003)", "Amber 2%, red 5%", "Count of claims, by year", "Cover history"),
        ("Claim-file attribute completeness", "Share of claims with cause, injury, litigation flag, dates", "Not measurable today (fields absent)", "Amber below 95%, red below 85%", "Whole population", "Claims system extract"),
        ("Complaints per 1,000 policies in repriced segments", "Complaints / policies", "Not available", "Set from pre-change rate", "Poisson interval", "Complaints log"),
    ], columns=["KPI", "Definition", "Baseline", "Escalation threshold", "Statistical credibility requirement", "Data feed needed"])
    kpi.to_csv(TAB / "s17_kpi_thresholds.csv", index=False)

    # ================= EXECUTIVE =================
    ex = []
    tiles = [("Policies (2003 validated cohort)", f"{n:,}", "OBSERVED"), ("Premium, claims-testable basis", f"{pm['basis_premium']/1e6:.2f}m", "OBSERVED"),
             ("Paid-to-date claims / claims-testable premium (not an ultimate loss ratio)", f"{port['paid_to_premium_claims_basis']:.0%}", "OBSERVED"),
             ("Modelled combined ratio, no action (synthetic loadings)", f"{s14['summary']['1 No action']['combined_ratio']:.0%}", "SCENARIO"),
             ("Portfolio indication (average)", f"{pm['indication_model']:+.1%}", "MODEL"), ("Segment indication range", f"{s11['spread_indication'][0]:+.0%} to {s11['spread_indication'][1]:+.0%}", "MODEL"),
             (f"Targeted scenario for the SEG05 pilot candidate: margin vs no action (illustrative, one renewal cycle)", f"{s14['margin_vs_no_action']['3 Targeted repricing']/1000:+.0f}k", "SCENARIO"),
             ("Assumed SEG05 retention under the +15% first-step ceiling (synthetic; about 415 fewer policies)", f"{R['S24']['decomposition']['retention_before']:.0%} to {R['S24']['decomposition']['retention_after']:.1%}", "SCENARIO"),
             (f"SEG05 recovered in development/validation splits (one year, not future-year evidence)", f"{round(R['S24']['rules']['p2a_recovered_B']*R['S24']['repeats']['n'])} of {R['S24']['repeats']['n']}", "MODEL")]
    DEF = {"OBSERVED": "Observed in the 2003 extract: counts, annual-basis premium, paid claims. No exposure period, no reserves.", "MODEL": "Fitted or estimated from the data. Conditional on the model and the synthetic loadings.", "SCENARIO": "Forecast under synthetic assumptions. Not observed, not a probability of success."}
    tl = "".join(f'<div class="tile" title="{html.escape(DEF[b])}"><div class="tv">{v}</div><div class="tl">{l}</div><span class="badge sm" style="background:{BADGE[b]}">{b}</span></div>' for l, v, b in tiles)
    ex.append(f'<div class="tiles">{tl}</div>')
    o = seg.sort_values("ind_blended"); fig = go.Figure(go.Bar(y=[f"{s} ({v*100:+.0f}%)" for s, v in zip(o.segment, o.ind_blended)], x=o.ind_blended * 100, orientation="h", marker_color=[PAL[0] if r else NEUT for r in o.reliable_decision],
        error_x=dict(type="data", symmetric=False, array=(o.ci_high_90 - o.ind_blended) * 100, arrayminus=(o.ind_blended - o.ci_low_90) * 100, color=INK2), hovertemplate="%{y}: %{x:.1f}%<extra></extra>"))
    lay(fig, 380, False, xt="Indicated premium change, % (90% interval). Blue = reliable, grey = not", margin=dict(l=110, r=30, t=10, b=50)); ex.append(panel("Remediation opportunities: indicated change by segment", "MODEL", fig, note=f"Conditional on synthetic loadings (commission 20%, variable expense 10%, margin 5%, fixed expense 25 per policy). SEG05 = {SEG05_LABEL.lower()}: {SEG05_DEF}. A priority candidate for validation and pilot design, not an approved rate change."))
    r5 = risk.head(6).iloc[::-1]; fig = go.Figure(go.Bar(y=[f"{a}: {b[:62]}" for a, b in zip(r5.id, r5.risk)], x=r5.score, orientation="h", marker_color=[BAD if s >= 15 else WARN if s >= 8 else NEUT for s in r5.score], text=r5.score, textposition="outside", cliponaxis=False))
    fig.update_xaxes(range=[0, 24]); lay(fig, 330, False, xt="Risk score (likelihood x impact, 1 to 25)", margin=dict(l=420, r=30, t=10, b=50)); ex.append(panel("Major risks", "PROPOSED", fig, note="Risk scores are judgement from the case study, not measured."))
    st = ["1 No action", "2 Full technical repricing", "3 Targeted repricing", "4 Blended remediation"]
    fig = go.Figure(go.Bar(x=[s[2:] for s in st[1:]], y=[s14["margin_vs_no_action"][s] / 1000 for s in st[1:]], marker_color=[PAL[1], PAL[0], PAL[2]], text=[f"{s14['margin_vs_no_action'][s]/1000:+.0f}k" for s in st[1:]], textposition="outside"))
    lay(fig, 330, False, yt="Margin change vs no action (thousand)", margin=dict(l=60, r=20, t=10, b=50)); ex.append(panel("Modelled profitability: change versus no action", "SCENARIO", fig, note="One renewal cycle on the 2003 book, synthetic retention, adverse-selection and expense assumptions. A forecast, not a result."))
    ex.append(panel("What this dashboard cannot tell you", "OBSERVED", None, wide=True, body="<ul><li>Paid claims are not ultimate claims. No reserves or development exist in the extract.</li><li>Premium is annual basis. Earned premium and exposure periods are not in the data, so frequencies are per policy record.</li><li>Claims occurrence dates exist. Policy exposure dates and claim development dates do not.</li><li>Adverse selection and profitability results are conditional scenarios under synthetic assumptions, not observations.</li><li>Commission, expenses, margin and retention are assumptions. Elasticity is not measured.</li></ul>"))

    # ================= TECHNICAL =================
    te = []
    gt2 = gt.copy(); gt2["claims_per_100"] = gt2.claims / n * 100
    fig = make_subplots(rows=1, cols=2, subplot_titles=("Paying claims per 100 policy records", "Mean payment per claim (units)")); gg = gt2.sort_values("claims_per_100", ascending=False)
    fig.add_trace(go.Bar(x=gg.Guarantee, y=gg.claims_per_100, marker_color=PAL[0], showlegend=False, text=[f"{v:.1f}" for v in gg.claims_per_100], textposition="outside"), 1, 1)
    fig.add_trace(go.Bar(x=gg.Guarantee, y=gg["mean"], marker_color=PAL[1], showlegend=False, text=[f"{v:,.0f}" for v in gg["mean"]], textposition="outside"), 1, 2)
    lay(fig, 340, False); te.append(panel("Claim frequency proxy and payment severity by guarantee", "OBSERVED", fig, note="Frequency is claims per policy record, not per exposure year: the data has no exposure field, so it is a proxy."))
    cm = comp.copy(); cm["pct_policies"] = cm.policies_paying / n * 100; cm = cm.sort_values("pct_policies")
    fig = go.Figure(go.Bar(y=cm.component, x=cm.pct_policies, orientation="h", marker_color=[PAL[0] if b else NEUT for b in cm.in_claims_testable_basis], text=[f"{v:.0f}%" for v in cm.pct_policies], textposition="outside"))
    lay(fig, 340, False, xt="% of policies paying. Blue = in claims-testable basis", margin=dict(l=110, r=30, t=10, b=50)); te.append(panel("Coverage mix", "OBSERVED", fig))
    fig = go.Figure(); fig.add_trace(go.Scatter(x=ae.dec, y=ae.ae, mode="lines+markers", name="Actual / expected cost", line=dict(color=PAL[0], width=2), error_y=dict(type="data", symmetric=False, array=ae.ae_hi - ae.ae, arrayminus=ae.ae - ae.ae_lo, color=INK2)))
    fig.add_hline(y=1, line_dash="dash", line_color=NEUT); lay(fig, 340, False, xt="Predicted-cost decile (held-out 30%)", yt="Actual / expected"); te.append(panel("Actual versus expected by decile (held-out test)", "MODEL", fig, note=f"Overall test A/E {R['S09']['test_cost']['ae']:.2f} (interval {R['S09']['test_cost']['ci'][0]:.2f} to {R['S09']['test_cost']['ci'][1]:.2f}). Gini {R['S09']['test_cost']['gini']:.2f}."))
    fig = go.Figure()
    for v, col in [("BMBand", PAL[0]), ("VehClassGrp", PAL[1])]:
        d = fac[fac.variable == v]; fig.add_trace(go.Bar(x=d.level, y=d.paid_to_premium, name=v, marker_color=col, error_y=dict(type="data", symmetric=False, array=d.ci_high - d.paid_to_premium, arrayminus=d.paid_to_premium - d.ci_low, color=INK2)))
    lay(fig, 340, True, yt="Capped paid / claims-testable premium"); te.append(panel("Rating-factor segmentation: cost per unit of premium", "OBSERVED", fig, note="Cluster-bootstrap 95% intervals (policyholder level). Capped at 30,000 per claim."))
    fig = go.Figure(); fig.add_trace(go.Scatter(x=dec.decile, y=dec.avg_premium, name="Average premium", mode="lines+markers", line=dict(color=PAL[0], width=2)))
    fig.add_trace(go.Scatter(x=dec.decile, y=dec.avg_expected_cost, name="Model expected cost", mode="lines+markers", line=dict(color=PAL[1], width=2)))
    fig.add_trace(go.Scatter(x=dec.decile, y=dec.avg_capped_paid, name="Actual capped paid", mode="lines+markers", line=dict(color=PAL[2], width=2)))
    lay(fig, 340, True, xt="Premium decile", yt="Per policy"); te.append(panel("Tariff test: premium versus cost by premium decile", "OBSERVED", fig, note="Model-free comparison. The tariff rises more steeply than cost does."))
    sg = seg.sort_values("rank")[["segment", "rule", "policies", "avg_premium", "avg_required", "ind_blended", "ci_low_90", "ci_high_90", "Z", "recommended_action"]]
    rp = R["S24"]["repeats"]; e24 = R["S24"]["rules"]
    hv = pd.DataFrame([("Validation cost slope (1.0 = calibrated)", f"mean {rp['slope_V_mean']:.2f}, range {rp['slope_V_min']:.2f} to {rp['slope_V_max']:.2f}"), ("Validation A/E, bottom three / top three predicted-cost deciles", f"{rp['ae_bottom3']:.2f} / {rp['ae_top3']:.2f}"),
                       ("Slope adjustment as a base-case change (P1)", f"fails: improves {e24['p1_improve_share_all']:.0%} of splits, needs 70%"), ("SEG05 recovered; validation observed gap (P2)", f"{round(e24['p2a_recovered_B']*rp['n'])} of {rp['n']}; median {e24['p2b_median_B']:+.0%}, 10th percentile {e24['p2b_p10_B']:+.0%}")], columns=["Honest-split test (S24)", "Result"])
    te.append(panel("Calibration slope and SEG05 stability on untouched validation policyholders", "MODEL", None, body=table_html(hv), wide=True, note="Models and tree fitted on 70% of policyholders, evaluated on the other 30%, repeated. One year, overlapping splits: stability, not future-year evidence. Calibration bias is not excluded."))
    te.append(panel("Technical rate adequacy by segment (conditional on synthetic loadings)", "MODEL", None, body=table_html(sg, {"ind_blended": lambda v: f"{v:+.1%}", "ci_low_90": lambda v: f"{v:+.1%}", "ci_high_90": lambda v: f"{v:+.1%}", "policies": lambda v: f"{int(v):,}", "avg_premium": lambda v: f"{v:,.0f}", "avg_required": lambda v: f"{v:,.0f}", "Z": lambda v: f"{v:.2f}"}), wide=True))

    # ================= COMMERCIAL =================
    co = []
    fig = make_subplots(rows=1, cols=3, subplot_titles=("Avg premium", "Paid / premium", "A/E cost"))
    c10 = fac[fac.variable == "Channel"]
    fig.add_trace(go.Bar(x=c10.level, y=c10.avg_premium, marker_color=PAL[0], showlegend=False), 1, 1)
    fig.add_trace(go.Bar(x=c10.level, y=c10.paid_to_premium, marker_color=PAL[1], showlegend=False, error_y=dict(type="data", symmetric=False, array=c10.ci_high - c10.paid_to_premium, arrayminus=c10.paid_to_premium - c10.ci_low, color=INK2)), 1, 2)
    fig.add_trace(go.Bar(x=chae.channel, y=chae.ae_cost, marker_color=PAL[2], showlegend=False, error_y=dict(type="data", symmetric=False, array=chae.ae_cost_hi - chae.ae_cost, arrayminus=chae.ae_cost - chae.ae_cost_lo, color=INK2)), 1, 3)
    lay(fig, 340, False); co.append(panel("Channel comparison (codes A, B, L)", "OBSERVED", fig, note="Channel B sells only in one region, so channel and region cannot be separated. Codes are not evidence of distinct contracts."))
    cols = ["policies_retained", "premium", "claims", "commission", "variable", "fixed", "margin", "combined_ratio", "retention"]
    sm2 = smm.copy(); sm2 = sm2[["scenario"] + cols + ["margin_vs_no_action"]]
    fm = {c: (lambda v: f"{v:,.0f}") for c in cols + ["margin_vs_no_action"]}; fm["combined_ratio"] = lambda v: f"{v:.1%}"; fm["retention"] = lambda v: f"{v:.1%}"
    co.append(panel("Repricing scenarios: projected underwriting result (one renewal cycle)", "SCENARIO", None, body=table_html(sm2, fm), wide=True, note="Hypothetical accounting: commission and variable expense as % of premium, fixed expense per policy with half stranded on lapses. Claims recalculated on the retained book."))
    ra = pd.DataFrame([("Base renewal rate at zero price change", f"{AS['retention']['base_retention']:.0%}"), ("Elasticity (retention points lost per 1.0 price change): low / base / high", "0.5 / 1.0 / 1.5"), ("Adverse selection (claims-cost uplift per unit of extra lapse): low / base / high", "0 / 0.25 / 0.5"),
                       ("Implementation realisation: full / targeted / blended", f"{AS['implementation']['full_realisation']:.0%} / {AS['implementation']['targeted_realisation']:.0%} / {AS['implementation']['blended_realisation']:.0%}"), ("Fixed expense stranded on lapses", f"{AS['scenario_design']['fixed_expense_stranded_share']:.0%}"),
                       ("Channel B commission (HYPOTHETICAL) now / target / success weight", f"{AS['channels_hypothetical']['commission']['B']:.0%} / {AS['channels_hypothetical']['renegotiated_commission']['B']:.0%} / {AS['channels_hypothetical']['commission_cut_success']:.0%}")], columns=["Retention and execution assumptions (all synthetic)", "Value"])
    co.append(panel("Retention assumptions", "SCENARIO", None, body=table_html(ra)))
    s_ = sens.iloc[1:].iloc[::-1]; fig = go.Figure()
    for k, col in [("Targeted repricing", PAL[0]), ("Blended remediation", PAL[2]), ("Full technical repricing", PAL[1])]:
        fig.add_trace(go.Bar(y=s_.sensitivity, x=s_[f"delta_{k}"] / 1000, name=k, orientation="h", marker_color=col))
    lay(fig, 640, True, xt="Margin change vs no action under the same shock (thousand)", margin=dict(l=250, r=20, t=10, b=70)); fig.update_layout(barmode="group"); co.append(panel("Financial sensitivities", "SCENARIO", fig, wide=True))
    fig = go.Figure()
    for k, col in zip(["2 Full technical repricing", "3 Targeted repricing", "4 Blended remediation"], [PAL[1], PAL[0], PAL[2]]):
        fig.add_trace(go.Box(x=mcd[f"delta_{k[2:]}"] / 1000, name=k[2:], marker_color=col, boxpoints=False, orientation="h"))
    lay(fig, 320, True, xt="Margin change vs no action (thousand)"); co.append(panel(f"Conditional outcomes: {s15['mc_draws']:,} draws from assumed ranges", "SCENARIO", fig, note="Outcomes conditional on the assumed ranges for elasticity, adverse selection, base retention, realisation, claims level and segment cost shocks. They are not probabilities of real-world success. Unmodelled: reserve development, competitor response, regulatory action, claims-inflation trend."))
    mcs = T("s15_monte_carlo_summary").copy(); mcs["strategy"] = mcs.strategy.str[2:]
    mcs = mcs[["strategy", "mean", "p05", "p10", "p50", "p90", "prob_positive"]].rename(columns={"p05": "P5 (adverse)", "p10": "P10", "p50": "Median", "p90": "P90", "mean": "Mean", "prob_positive": "Share of draws above zero"})
    fmm = {c: (lambda v: f"{v/1000:+,.1f}k") for c in ["Mean", "P5 (adverse)", "P10", "Median", "P90"]}; fmm["Share of draws above zero"] = lambda v: f"{v:.0%}"
    co.append(panel("Base, adverse and P10 margin change by strategy (conditional)", "SCENARIO", None, body=table_html(mcs, fmm), note="Share of draws above zero is conditional on the assumptions, not a probability of success."))
    S24 = R["S24"]; dcm = S24["decomposition"]; brg = dcm["bridge"]
    gd = pd.DataFrame([("Retention", f"{dcm['retention_before']:.1%}", f"{dcm['retention_after']:.1%}"), ("Policies retained", f"{dcm['retained_before']:,.0f}", f"{dcm['retained_after']:,.0f} ({dcm['policies_lost']:,.0f} fewer)"), ("Margin (still loss-making)", f"{dcm['margin_before']:,.0f}", f"{dcm['margin_after']:,.0f}"),
                       ("Gain from higher premium on retained policies", "", f"{brg['price']:+,.0f}"), ("Gain from fewer loss-making policies", "", f"{brg['volume']:+,.0f}"), ("Adverse selection assumption", "", f"{brg['adverse_selection']:+,.0f}"), ("Total change in margin", "", f"{dcm['delta_margin']:+,.0f}")], columns=["Targeted action on SEG05", "Before", "After"])
    co.append(panel("What drives the Targeted gain, and the retention it assumes", "SCENARIO", None, body=table_html(gd), note="Synthetic assumptions, not empirical evidence about customer behaviour. The volume gain exists only because SEG05 is modelled as loss-making.", wide=True))
    bt24 = T("s24_seg05_compound_downside"); bb = bt24.iloc[::-1]
    fig = go.Figure(go.Bar(y=bb.scenario, x=bb.seg05 * 100, orientation="h", marker_color=[PAL[1] if v < 0 else PAL[0] for v in bb.seg05], error_x=dict(type="data", symmetric=False, array=(bb.boot_p95 - bb.seg05) * 100, arrayminus=(bb.seg05 - bb.boot_p5) * 100, color=INK2), hovertemplate="%{y}: %{x:.1f}%<extra></extra>"))
    lay(fig, 380, False, xt="SEG05 blended indication, % (bars: bootstrap 5th to 95th percentile)", margin=dict(l=330, r=30, t=10, b=50)); co.append(panel("SEG05 under combined adverse assumptions", "MODEL", fig, wide=True, note="Plausible combined changes to reserving, expense and level assumptions can remove the deficiency. A stress, not a forecast; no probability attached."))
    ld = T("s23_rate_action_ladder")
    fig = go.Figure(); fig.add_trace(go.Bar(x=ld.rate_action, y=ld.incremental_margin / 1000, name="Base", marker_color=PAL[0]))
    for c_, col in [("incremental_margin__Retention 10 points worse", PAL[1]), ("incremental_margin__Severe adverse", NEUT)]:
        fig.add_trace(go.Bar(x=ld.rate_action, y=ld[c_] / 1000, name=c_.split("__")[1], marker_color=col))
    fig.update_layout(barmode="group"); lay(fig, 340, True, yt="Incremental margin vs no change (thousand)"); co.append(panel("Rate-action ladder for SEG05: synthetic scenarios; +15% is a proposed first-step ceiling, not an approved rate", "SCENARIO", fig, wide=True, note="Margin improves at every step because the segment is modelled as loss-making; retention loss is the offsetting cost. A stress, not a forecast. Full detail in the workbook Ladder sheet."))

    # ================= REMEDIATION =================
    re_ = []
    re_.append(panel("Actions, owners and monitoring KPIs", "PROPOSED", None, body=table_html(iv[["action", "owner", "required_approval", "implementation_dependency", "monitoring_kpi"]]), wide=True))
    re_.append(panel("Fair-value review plan: owners, evidence, decision gate", "PROPOSED", None, body=table_html(T("s16_fair_value_review_plan")), wide=True, note="Premium adequacy and customer value are assessed separately for the three credible surplus segments and for the SEG05 change. Proposed owners; nobody has been engaged."))
    re_.append(panel("Workstream progress", "PROPOSED", None, body=table_html(ws), wide=True, note="Status reflects what the case study has done. No remediation has been implemented and no stakeholder has approved anything."))
    re_.append(panel("Dependencies and exceptions", "PROPOSED", None, body=table_html(dep)))
    exc = T("s03_exception_register")[["exception_id", "issue", "records_affected", "treatment"]]
    re_.append(panel("Data exceptions carried into monitoring", "OBSERVED", None, body=table_html(exc.head(10)), wide=True))
    re_.append(panel("KPI escalation thresholds and credibility requirements", "PROPOSED", None, body=table_html(kpi), wide=True, note="These are proposed measures. Each needs a future data feed; none is populated from the 2003 extract except where a baseline is shown."))
    re_.append(panel("Expected versus subsequently realised results", "PROPOSED", None, body='<p class="empty">No post-implementation data exist. This panel stays empty until the first renewals after any approved change are available. No realised result is shown or implied.</p>', wide=True))

    css = f"""
:root{{--bg:{SURF};--ink:{INK};--ink2:{INK2};--grid:{GRID};--card:#ffffff}}
@media (prefers-color-scheme: dark){{:root{{--bg:#16171a;--ink:#f1f1ef;--ink2:#b5b4af;--grid:#34353a;--card:#1d1e22}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font-family:Inter,system-ui,sans-serif;line-height:1.45}}
header{{padding:20px 16px 8px;max-width:1280px;margin:auto}}h1{{font-size:22px;margin:0 0 4px}}.sub{{color:var(--ink2);font-size:13px;margin:0}}
.warn{{background:#fff4d6;color:#4a3500;border-left:4px solid #eda100;padding:8px 12px;margin:12px 0;font-size:13px;border-radius:2px}}
nav{{max-width:1280px;margin:8px auto 0;padding:0 16px;display:flex;gap:6px;flex-wrap:wrap;border-bottom:1px solid var(--grid)}}
nav button{{background:none;border:0;padding:10px 14px;font:inherit;color:var(--ink2);cursor:pointer;border-bottom:3px solid transparent}}nav button.on{{color:var(--ink);border-bottom-color:{PAL[0]};font-weight:600}}
main{{max-width:1280px;margin:auto;padding:16px}}.view{{display:none}}.view.on{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,520px),1fr));gap:16px}}
.card{{background:var(--card);border:1px solid var(--grid);border-radius:6px;padding:12px 14px;min-width:0}}.card.wide,.tiles{{grid-column:1/-1}}.card .js-plotly-plot{{width:100%}}
.ph{{display:flex;justify-content:space-between;align-items:center;gap:8px}}h3{{font-size:14px;margin:0 0 6px}}
.badge{{color:#fff;font-size:10px;letter-spacing:.04em;padding:2px 7px;border-radius:3px;white-space:nowrap}}.badge.sm{{font-size:9px}}
.tiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px}}.tile{{background:var(--card);border:1px solid var(--grid);border-radius:6px;padding:12px}}
.tv{{font-size:24px;font-weight:650}}.tl{{font-size:12px;color:var(--ink2);margin:2px 0 6px}}.note{{font-size:12px;color:var(--ink2);margin:6px 0 0}}
.scroll{{overflow-x:auto}}table{{border-collapse:collapse;width:100%;font-size:12px}}th,td{{border-bottom:1px solid var(--grid);padding:6px 8px;text-align:left;vertical-align:top}}th{{color:var(--ink2);font-weight:600;white-space:nowrap}}
.empty{{color:var(--ink2);font-size:13px}}
"""
    views = [("Executive", ex), ("Technical", te), ("Commercial", co), ("Remediation", re_)]
    navh = "".join(f'<button data-v="{i}" class="{"on" if i == 0 else ""}">{t}</button>' for i, (t, _) in enumerate(views))
    body = "".join(f'<div class="view{" on" if i == 0 else ""}" id="v{i}">{"".join(p)}</div>' for i, (_, p) in enumerate(views))
    js = "document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>{document.querySelectorAll('nav button').forEach(x=>x.classList.remove('on'));b.classList.add('on');document.querySelectorAll('.view').forEach(v=>v.classList.remove('on'));const v=document.getElementById('v'+b.dataset.v);v.classList.add('on');setTimeout(()=>{v.querySelectorAll('.js-plotly-plot').forEach(p=>Plotly.Plots.resize(p));},50);});"
    from plotly.offline import get_plotlyjs
    page = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Portfolio Remediation Monitor</title><style>{css}</style><script>{get_plotlyjs()}</script></head><body>'
            f'<header><h1>Portfolio remediation monitor</h1><p class="sub">French motor case study, 2003 validated cohort. Public CASdatasets extract. Static report generated by the pipeline; no live data feed.</p>'
            f'<div class="warn"><b>Read the badges.</b> OBSERVED = 2003 history (paid to date, no exposure, no reserves). MODEL = fitted on that history. SCENARIO = forecast under synthetic assumptions. PROPOSED = monitoring measure that needs a future data feed. Nothing here is a fact about Allianz.</div></header>'
            f'<nav>{navh}</nav><main>{body}</main><script>{js}</script></body></html>')
    (ROOT / "dashboard" / "portfolio_monitor.html").write_text(page)
    size = (ROOT / "dashboard" / "portfolio_monitor.html").stat().st_size
    ck.add("dashboard file written and self-contained", size > 1_000_000 and "<script src=" not in page and "<link " not in page)
    ck.add("dashboard has four views", page.count('class="view') == 4)
    ck.add("every panel is badged", page.count('<section class="card') == page.count('class="badge"'))
    ck.add("dashboard headline numbers match key results", f"{pm['indication_model']:+.1%}" in page and f"{s14['margin_vs_no_action']['3 Targeted repricing']/1000:+.0f}k" in page)
    ck.add("dashboard discloses retention assumption and pilot framing", "71.5%" in page and "pilot" in page.lower())
    ck.add("no realised-result claim in remediation view", "No post-implementation data exist" in page)
    save_result(STEP, dict(file="dashboard/portfolio_monitor.html", size_mb=round(size / 1e6, 2), views=[v for v, _ in views], kpis=len(kpi)))
    log_evidence("S17", "Define how the portfolio would be monitored and how decisions would be escalated.", "Static Plotly HTML report with Executive, Technical, Commercial and Remediation views; every panel badged observed, model, scenario or proposed; KPI thresholds and credibility rules.",
                 "src/reporting/step17_dashboard.py; dashboard/portfolio_monitor.html; outputs/tables/s17_kpi_thresholds.csv", f"{ck.summary()}. Headline figures reconcile to key_results.json.",
                 f"Self-contained {size/1e6:.1f} MB page with four views and {len(kpi)} KPIs with thresholds. The expected-versus-realised panel is intentionally empty.",
                 "Separates what the data show from what a future feed must supply, so no one reads a forecast as a result.", "Static snapshot, not a live dashboard. No Power BI file exists.", "Done", "n/a", "S18 UK travel transfer")
    ck.finish(); print("S17 done", ck.summary(), size)


if __name__ == "__main__":
    run()
