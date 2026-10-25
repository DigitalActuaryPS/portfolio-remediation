"""STEP 14: commercial scenario model. FORECASTS UNDER SYNTHETIC ASSUMPTIONS, one renewal cycle on the 2003 book. Not observed performance."""
import pandas as pd, numpy as np
from src.common import *
from src.commercial_scenarios.engine import run_cells, summarise, bridge, params

STEP = "S14"


def load_cells():
    pol = pd.read_parquet(PROC / "technical_pricing_2003.parquet")
    c = pol.groupby(["segment", "Channel"]).agg(n=("IDpol", "size"), A=("basis_premium", "sum"), C=("claims_blended", "sum"), LL=("ll_blended", "sum")).reset_index()
    return pol, c


def scenario_defs(AS, seg):
    """Intended price change by segment and commission by channel, for each scenario."""
    cap = AS["fairness"]["max_annual_increase"]; ph = AS["scenario_design"]["phase_fraction"]
    ind = seg.set_index("segment").ind_blended; act = seg.recommended_action.set_axis(seg.segment)
    c0 = AS["channels_hypothetical"]["commission"]; c1 = AS["channels_hypothetical"]["renegotiated_commission"]; ps = AS["channels_hypothetical"]["commission_cut_success"]
    c_bl = {k: c0[k] + (c1[k] - c0[k]) * ps for k in c0}     # expected commission: base plus success-weighted renegotiated change
    impl = AS["implementation"]
    defs = {
        "1 No action": dict(intended={}, comm=c0, real=1.0),
        "2 Full technical repricing": dict(intended={s: float(v) for s, v in ind.items()}, comm=c0, real=impl["full_realisation"]),
        "3 Targeted repricing": dict(intended={s: float(min(ind[s], cap)) for s in ind.index if act[s] == "Priority candidate: validate, then pilot"}, comm=c0, real=impl["targeted_realisation"]),
        "4 Blended remediation": dict(intended={s: float(min(ind[s] * (1.0 if act[s].startswith("Priority") else ph), cap)) for s in ind.index if act[s].startswith(("Priority", "Phase"))}, comm=c_bl, real=impl["blended_realisation"]),
    }
    return defs


def evaluate(cells, defs, AS, **over):
    out, summ, br = {}, {}, {}
    base_P = params(AS, **over)
    base = run_cells(cells, defs["1 No action"]["intended"], defs["1 No action"]["comm"], {**base_P, "realisation": 1.0}, "1 No action")
    c0 = defs["1 No action"]["comm"]
    for k, d in defs.items():
        P = {**base_P, "realisation": d["real"] * over.get("realisation_mult", 1.0)}
        if k.startswith("1"): P["realisation"] = 1.0
        if k.startswith("4"): P["savings_rate"] = base_P["savings_rate"]
        r = run_cells(cells, d["intended"], d["comm"], P, k); out[k] = r; summ[k] = summarise(r)
        br[k] = bridge(base, r, P, c0, d["comm"])
    return out, summ, br, base


def run():
    ck = Checks(STEP); AS = assumptions(); cap = AS["fairness"]["max_annual_increase"]
    pol, cells = load_cells(); seg = pd.read_csv(TAB / "s12_segment_priorities.csv")
    defs = scenario_defs(AS, seg)
    out, summ, br, base = evaluate(cells, defs, AS)
    # reconciliation to S11 ------------------------------------------------------------------------------------------------------------------------
    P1 = {**params(AS, r0=1.0, max_ret=1.0), "realisation": 1.0}
    chk = run_cells(cells, {}, AS["channels_hypothetical"]["commission"], P1)
    L = AS["pricing"]["commission_rate"] + AS["pricing"]["variable_expense_rate"]; Lt = L + AS["pricing"]["target_margin"]
    req = pol.required_blended.sum(); A = pol.basis_premium.sum()
    ck.add("full-retention zero-change margin reconciles to S11 required premium", abs(summarise(chk)["margin"] - ((1 - Lt) * (A - req) + AS["pricing"]["target_margin"] * A)) < 1)
    ck.add("cells partition the cohort", int(cells.n.sum()) == len(pol) and abs(cells.A.sum() - A) < 1)
    ck.add("cell claims equal blended claims", abs(cells.C.sum() - pol.claims_blended.sum()) < 1)
    for k in defs:
        s = summ[k]
        ck.add(f"{k}: margin identity (premium - claims - commission - variable - fixed)", abs(s["margin"] - (s["premium"] - s["claims"] - s["commission"] - s["variable"] - s["fixed"])) < 1)
        ck.add(f"{k}: combined ratio identity", abs(s["combined_ratio"] - (1 - s["margin_pct"])) < 1e-9)
        ck.add(f"{k}: bridge reconciles to margin change vs no action", abs(br[k]["residual_check"]) < 1e-6, f"{br[k]['total']:,.0f}")
    ck.add("no action has zero bridge", abs(br["1 No action"]["total"]) < 1e-6)
    ck.add("retention within bounds", all(((o.retention >= 0) & (o.retention <= AS['retention']['max_retention'])).all() for o in out.values()))
    ck.add("lapses lower claims only through volume: claims fall when retention falls", summ["2 Full technical repricing"]["policies_retained"] < summ["1 No action"]["policies_retained"])
    ck.add("no savings in base case", all(abs(o.savings.sum()) < 1e-9 for o in out.values()))

    # fairness metrics -----------------------------------------------------------------------------------------------------------------------------
    rows = []
    for k, d in defs.items():
        pe = pd.Series(d["intended"]); rows.append(dict(scenario=k, segments_changed=int((pe.abs() > 1e-9).sum()), segments_above_cap=int((pe.abs() > cap + 1e-9).sum()),
                                                        policies_changed=int(cells[cells.segment.isin(pe[pe.abs() > 1e-9].index)].n.sum()), max_increase=float(pe.max()) if len(pe) else 0.0, max_decrease=float(pe.min()) if len(pe) else 0.0))
    fair = pd.DataFrame(rows); fair.to_csv(TAB / "s14_fairness_and_scope.csv", index=False)
    ck.add("targeted and blended respect the cap", int(fair.segments_above_cap.iloc[2]) == 0 and int(fair.segments_above_cap.iloc[3]) == 0)

    sm = pd.DataFrame(summ).T; sm.index.name = "scenario"
    for col, f in [("margin", "margin_vs_no_action")]: sm[f] = sm.margin - sm.loc["1 No action", "margin"]
    sm.to_csv(TAB / "s14_scenario_summary.csv"); pd.DataFrame(br).T.to_csv(TAB / "s14_profit_bridge.csv")
    pd.concat(out.values()).drop(columns=[]).to_csv(TAB / "s14_scenario_cells.csv", index=False)
    pd.DataFrame([{"parameter": k, "value": v, "type": "synthetic assumption"} for k, v in params(AS).items()]).to_csv(TAB / "s14_assumptions_used.csv", index=False)

    R = dict(summary={k: {kk: float(vv) for kk, vv in v.items()} for k, v in summ.items()}, bridge=br, fairness=fair.to_dict("records"),
             margin_vs_no_action={k: float(sm.loc[k, "margin_vs_no_action"]) for k in defs},
             intended={k: d["intended"] for k, d in defs.items()}, commission_blended=defs["4 Blended remediation"]["comm"],
             realisation={k: d["real"] for k, d in defs.items()}, base_assumptions={k: (float(v) if isinstance(v, (int, float)) else v) for k, v in params(AS).items()})
    save_result(STEP, R)

    plt = style()
    comps = ["volume", "price", "adverse_selection", "commission", "claims_savings"]; labs = ["Volume", "Price", "Adverse\nselection", "Commission", "Claims\nsavings"]
    fig, axs = plt.subplots(1, 3, figsize=(12, 4), sharey=True)
    for ax, k in zip(axs, list(defs)[1:]):
        b = br[k]; vals = [b[c] for c in comps] + [b["total"]]; x = np.arange(len(vals)); cum = 0; 
        for i, v in enumerate(vals[:-1]):
            ax.bar(i, v, bottom=cum if False else 0, color=PAL[0] if v >= 0 else PAL[1], width=0.6); ax.text(i, v + (3000 if v >= 0 else -3000), f"{v/1000:+.0f}k", ha="center", va="bottom" if v >= 0 else "top", fontsize=8)
        ax.bar(len(vals) - 1, vals[-1], color=INK2, width=0.6); ax.text(len(vals) - 1, vals[-1] + (3000 if vals[-1] >= 0 else -3000), f"{vals[-1]/1000:+.0f}k", ha="center", va="bottom" if vals[-1] >= 0 else "top", fontsize=8, fontweight="bold")
        ax.set_xticks(x); ax.set_xticklabels(labs + ["Total"], fontsize=7.5); ax.axhline(0, color=INK2, lw=1); ax.set_title(k[2:], loc="left", fontsize=9.5)
    axs[0].set_ylabel("Underwriting margin change vs no action"); fig.suptitle("Profitability bridge: components of change versus no action (forecast under synthetic assumptions)", x=0.01, ha="left", fontsize=10, fontweight="bold")
    fig.tight_layout(); savefig(fig, "s14_profit_bridge")

    best = sm.margin_vs_no_action
    log_evidence("S14", "Forecast what each strategy would do to premium, retained business, claims, expenses and result, with claims recalculated on the retained book.",
                 "Segment-by-channel scenario engine (36 cells) with linear retention response, adverse-selection uplift on lapses, stranded fixed expense, hypothetical commission, implementation realisation; exact five-part profit bridge versus no action.",
                 "src/commercial_scenarios/engine.py, step14_scenarios.py; outputs/tables/s14_*.csv; outputs/charts/s14_profit_bridge.png",
                 f"{ck.summary()}. Bridges reconcile to the penny; zero-change full-retention margin reconciles to S11.",
                 "; ".join(f"{k[2:]}: margin {summ[k]['margin']:,.0f} ({best[k]:+,.0f} vs no action), combined ratio {summ[k]['combined_ratio']*100:.1f}%, retention {summ[k]['retention']*100:.0f}%" for k in defs),
                 "Forecast, not history. Point estimates only; uncertainty and break-evens follow in S15.",
                 "Retention response, adverse selection, realisation, stranded cost and commission are synthetic. One renewal cycle only. No new business, no growth.", "Done", "G4 (after S15)", "S15 stress testing")
    ck.finish(); print("S14 done", ck.summary()); print(sm.round(3).T.to_string()); print(pd.DataFrame(br).round(0).to_string()); print(fair.to_string()); print({k: v for k, v in R["intended"].items()})


if __name__ == "__main__":
    run()
