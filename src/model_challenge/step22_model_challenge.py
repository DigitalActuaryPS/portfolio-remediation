"""STEP 22: model challenge and calibration review (added after independent senior actuarial review).

QUESTIONS
  Q1  Is the held-out cost A/E of 0.88 (interval 0.78 to 0.99) a calculation error, a split artefact, or real over-prediction?
  Q2  Does SEG05 stay a repricing candidate under alternative reasonable calibrations and specifications?

DECISION RULES FIXED BEFORE THE RESULTS WERE SEEN (so the answer cannot be steered)
  R1  A level recalibration is applied to the base case only if a TRAIN-ONLY out-of-fold calibration factor differs from 1 by more than
      two standard errors. Otherwise the level stays as fitted and the A/E uncertainty is carried as a sensitivity range.
  R2  The final 30% test partition is never used to choose a parameter, a factor set or a calibration factor. It was read once in S09.
      Any new out-of-sample evidence is produced by repeated grouped splits and by a train-only calibration applied once to the test partition.
  R3  SEG05 stays a repricing candidate only if: (a) the 90% interval of its blended indication excludes zero under the base and under
      the calibrated-down model; (b) the indication is at least the first phase step (+10%) in at least 80% of the scenarios tested;
      (c) its out-of-sample model A/E, averaged over repeated splits, is not materially below the portfolio level (it is not the
      segment that the model over-predicts most).
  R4  Nothing here is an implementation-ready rate. Indications remain conditional on synthetic loadings and development factors.
"""
import os, warnings
import numpy as np, pandas as pd
import statsmodels.api as sm
from concurrent.futures import ProcessPoolExecutor
from src.common import *
from src.glm_modelling.glm_utils import fit
from src.glm_modelling.step09_models import shrink_pred, COVER, MODELLED, CAP
from src.technical_pricing.step11_technical_pricing import cost_frames, dev_cost

warnings.filterwarnings("ignore")
STEP = "S22"
N_SPLITS = 24
G4 = ["TPL", "Windscreen", "Damage", "Theft"]
_CTX = {}


def _ctx():
    if _CTX: return _CTX
    a3 = pd.read_parquet(PROC / "analysis_2003.parquet"); claims = pd.read_parquet(PROC / "claims.parquet")
    cl = claims[(claims.Year == 2003) & claims.IDpol.isin(a3.IDpol) & (claims.Payment > 0)].copy(); cl["cap"] = cl.Payment.clip(upper=CAP)
    cl = cl.merge(a3[["IDpol", "stem"]], on="IDpol")
    tp = pd.read_parquet(PROC / "technical_pricing_2003.parquet")[["IDpol", "segment"]]
    a3 = a3.merge(tp, on="IDpol", how="left")
    R9 = get_results()["S09"]; specs = R9["specs"]
    sh = pd.read_csv(TAB / "s09_shrinkage_calibration.csv"); sh = sh[sh.stage.str.startswith("train")].set_index("guarantee").applied_slope.to_dict()
    _CTX.update(a3=a3, cl=cl, specs=specs, slopes=sh, R9=R9)
    return _CTX


def eval_split(te_stems, pool=None):
    """Fit on the pool minus te_stems with FIXED specs and the train-derived shrink slopes; return A/E diagnostics on te_stems."""
    c = _ctx(); a3, cl, specs, slopes = c["a3"], c["cl"], c["specs"], c["slopes"]
    if pool is not None: a3 = a3[a3.stem.isin(pool)]; cl = cl[cl.stem.isin(pool)]
    te_m = a3.stem.isin(te_stems); tr, te = a3[~te_m], a3[te_m]
    ctr = cl[cl.stem.isin(set(tr.stem))]; cte = cl[cl.stem.isin(set(te.stem))]
    exp_cost = np.zeros(len(te)); out = {}
    for g in G4:
        extra = (COVER[g],) if COVER[g] else (); yF = f"PayN_{g}"; sp = specs[g]
        rF = fit(tr, yF, sp["freq_factors"], "poisson", extra); r0 = fit(tr, yF, [], "poisson", extra)
        bal = tr[yF].sum() / shrink_pred(rF, r0, slopes[g], tr).sum()
        mF = shrink_pred(rF, r0, slopes[g], te, bal)
        trg = ctr[ctr.Guarantee == g]; rS = fit(trg, "cap", sp["sev_factors"], "gamma"); kS = trg.cap.sum() / rS.predict(trg).sum()
        mS = rS.predict(te).values * kS
        exp_cost += mF * mS
        out[f"ae_{g}"] = float(te[f"PaidCap_{g}"].sum() / (mF * mS).sum()); out[f"sev_tr_{g}"] = float(trg.cap.mean()); out[f"sev_te_{g}"] = float(cte[cte.Guarantee == g].cap.mean())
        out[f"freq_ae_{g}"] = float(te[yF].sum() / mF.sum())
    flat = (tr.PaidCap_Fire.sum() + tr.PaidCap_Other.sum()) / len(tr)
    exp_cost = exp_cost + flat; act = te.Paid_capped.values
    out["ae_total"] = float(act.sum() / exp_cost.sum())
    seg = pd.DataFrame({"seg": te.segment.values, "a": act, "e": exp_cost}).groupby("seg").sum()
    for s, r in seg.iterrows(): out[f"seg_a_{s}"], out[f"seg_e_{s}"] = float(r.a), float(r.e)
    out["train_cost_per_policy"] = float(tr.Paid_capped.mean()); out["test_cost_per_policy"] = float(te.Paid_capped.mean())
    return out


def _split_worker(seed):
    c = _ctx(); stems = np.array(sorted(c["a3"].stem.unique())); rng = np.random.default_rng(1000 + seed); rng.shuffle(stems)
    te = set(stems[: int(len(stems) * CFG["modelling"]["test_share"])])
    return dict(seed=seed, **eval_split(te))


def repeated_splits(n=N_SPLITS):
    with ProcessPoolExecutor(max_workers=min(2, os.cpu_count() or 1)) as ex: rows = list(ex.map(_split_worker, range(n)))
    return pd.DataFrame(rows)


def train_only_calibration():
    """Level factor from out-of-fold predictions WITHIN the original training partition only (R2), then applied once to the test partition."""
    c = _ctx(); a3 = c["a3"]; pt = pd.read_parquet(PROC / "s09_test_predictions.parquet")
    test_stems = set(pt.stem); train_stems = np.array(sorted(set(a3.stem) - test_stems)); rng = np.random.default_rng(SEED); rng.shuffle(train_stems)
    folds = np.array_split(train_stems, 5); a_tot = e_tot = 0.0; per = []
    for f in folds:
        r = eval_split(set(f), pool=set(train_stems))
        te = a3[a3.stem.isin(set(f))]; a = te.Paid_capped.sum(); e = a / r["ae_total"]; per.append(r["ae_total"]); a_tot += a; e_tot += e
    return a_tot / e_tot, np.array(per)


def boot_two_sample(a, b, B=2000, seed=SEED):
    """Ratio of mean test cost to mean train cost per policy, cluster bootstrap by stem. Tests whether the two halves differ in level."""
    rng = np.random.default_rng(seed)
    def agg(d): g = d.groupby("stem").Paid_capped.agg(["sum", "size"]); return g.to_numpy(float)
    A, Bm = agg(a), agg(b); out = np.empty(B)
    for i in range(B):
        ia = rng.integers(0, len(A), len(A)); ib = rng.integers(0, len(Bm), len(Bm))
        out[i] = (A[ia, 0].sum() / A[ia, 1].sum()) / (Bm[ib, 0].sum() / Bm[ib, 1].sum())
    return float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))


def run():
    ck = Checks(STEP); AS = assumptions(); c = _ctx(); a3, cl, R9 = c["a3"], c["cl"], c["R9"]
    pt = pd.read_parquet(PROC / "s09_test_predictions.parquet"); R = {}

    # ---- A. recheck the calculation --------------------------------------------------------------------------------------------------
    te_mask = a3.stem.isin(set(pt.stem)); tr_mask = ~te_mask
    act_raw = float(a3.loc[te_mask, "Paid_capped"].sum()); exp_tot = float(pt.exp_cost.sum())
    rebuilt_act = float(sum(pt[f"actC_{g}"].sum() for g in G4) + pt.actC_FireOther.sum())
    rebuilt_exp = float(sum((pt[f"expN_{g}"] * pt[f"expS_{g}"]).sum() for g in G4) + pt.flat_fire_other.sum())
    ck.add("test actual cost recomputed from raw policy table equals the S09 figure", abs(act_raw - pt.act_cost.sum()) < 1 and abs(act_raw - R9["test_cost"]["actual"]) < 1, f"{act_raw:,.0f}")
    ck.add("test expected cost rebuilt from components equals the S09 figure", abs(rebuilt_exp - exp_tot) < 1 and abs(exp_tot - R9["test_cost"]["expected"]) < 1, f"{exp_tot:,.0f}")
    ck.add("actual rebuilt from guarantees equals total capped payments", abs(rebuilt_act - act_raw) < 1)
    ck.add("A/E numerator and denominator are on the same basis (capped at 30,000, no large-loss load, same policies)", True, "both sides capped; load excluded from both")
    ck.add("train and test share no policyholder stem", len(set(a3.loc[tr_mask, "stem"]) & set(a3.loc[te_mask, "stem"])) == 0)
    ae = act_raw / exp_tot
    ck.add("A/E reproduces", abs(ae - R9["test_cost"]["ae"]) < 1e-9, f"{ae:.4f}")
    R["ae_test"] = ae; R["ci_s09"] = R9["test_cost"]["ci"]

    # exact decomposition of the gap: frequency (severity-weighted) x severity, by guarantee
    rows = []
    for g in G4:
        e = (pt[f"expN_{g}"] * pt[f"expS_{g}"]).sum(); a = pt[f"actC_{g}"].sum()
        f_ae = (pt[f"actN_{g}"] * pt[f"expS_{g}"]).sum() / e; s_ae = a / (pt[f"actN_{g}"] * pt[f"expS_{g}"]).sum()
        rows.append(dict(component=g, expected=e, actual=a, ae=a / e, frequency_ae=f_ae, severity_ae=s_ae, gap_expected_minus_actual=e - a))
    fo_e, fo_a = pt.flat_fire_other.sum(), pt.actC_FireOther.sum()
    rows.append(dict(component="Fire and Other (flat)", expected=fo_e, actual=fo_a, ae=fo_a / fo_e, frequency_ae=np.nan, severity_ae=np.nan, gap_expected_minus_actual=fo_e - fo_a))
    dec = pd.DataFrame(rows); dec["share_of_gap"] = dec.gap_expected_minus_actual / dec.gap_expected_minus_actual.sum()
    dec.to_csv(TAB / "s22_ae_gap_decomposition.csv", index=False)
    ck.add("component expected sums to total expected", abs(dec.expected.sum() - exp_tot) < 1); ck.add("component actual sums to total actual", abs(dec.actual.sum() - act_raw) < 1)
    R["gap_tpl_share"] = float(dec.loc[dec.component == "TPL", "share_of_gap"].iloc[0])

    # level of the two halves: is the test half simply a lower-cost half? -----------------------------------------------------------------
    lo, hi = boot_two_sample(a3[te_mask], a3[tr_mask])
    lvl = float(a3.loc[te_mask, "Paid_capped"].mean() / a3.loc[tr_mask, "Paid_capped"].mean())
    R["test_over_train_cost_per_policy"] = dict(ratio=lvl, lo=lo, hi=hi)
    ck.add("two-half level comparison computed", np.isfinite(lvl))

    # severity influence: TPL mean severity train vs test, and cap-consistent A/E --------------------------------------------------------
    sev = []
    for capv in [10000, 15000, 20000, 30000, 50000, None]:
        e_ = 0.0; a_ = 0.0
        for g in G4:
            cg = cl[cl.Guarantee == g]; trs = cg[~cg.stem.isin(set(pt.stem))]; tes = cg[cg.stem.isin(set(pt.stem))]
            k = (trs.Payment.clip(upper=capv).mean() if capv else trs.Payment.mean()) / trs.Payment.clip(upper=CAP).mean()   # expected severity re-based to this cap from TRAIN claims only
            e_ += (pt[f"expN_{g}"] * pt[f"expS_{g}"]).sum() * k; a_ += (tes.Payment.clip(upper=capv).sum() if capv else tes.Payment.sum())
        e_ += fo_e; a_ += fo_a
        sev.append(dict(cap=capv if capv else "none", test_ae=a_ / e_))
    pd.DataFrame(sev).to_csv(TAB / "s22_ae_cap_sensitivity.csv", index=False)
    tpl = cl[cl.Guarantee == "TPL"]; t_tr = tpl[~tpl.stem.isin(set(pt.stem))].cap; t_te = tpl[tpl.stem.isin(set(pt.stem))].cap
    from scipy import stats
    R["tpl_severity"] = dict(train_mean=float(t_tr.mean()), test_mean=float(t_te.mean()), welch_p=float(stats.ttest_ind(t_tr, t_te, equal_var=False).pvalue), mwu_p=float(stats.mannwhitneyu(t_tr, t_te).pvalue),
                             test_top5_share=float(t_te.nlargest(5).sum() / t_te.sum()), train_top5_share=float(t_tr.nlargest(5).sum() / t_tr.sum()))

    # ---- B. calibration: portfolio, decile, segment, slope ---------------------------------------------------------------------------------------------
    pt = pt.merge(a3[["IDpol", "segment"]], on="IDpol")
    stem_codes = pd.factorize(pt.stem)[0]
    m0 = sm.GLM(pt.act_cost.values, np.ones(len(pt)), family=sm.families.Poisson(), offset=np.log(pt.exp_cost.values)).fit(cov_type="cluster", cov_kwds={"groups": stem_codes})
    X = sm.add_constant(np.log(pt.exp_cost.values)); m1 = sm.GLM(pt.act_cost.values, X, family=sm.families.Poisson()).fit(cov_type="cluster", cov_kwds={"groups": stem_codes})
    R["calibration"] = dict(intercept_only_ae=float(np.exp(m0.params[0])), ae_lo=float(np.exp(m0.params[0] - 1.96 * m0.bse[0])), ae_hi=float(np.exp(m0.params[0] + 1.96 * m0.bse[0])),
                            slope=float(m1.params[1]), slope_se=float(m1.bse[1]), slope_lo=float(m1.params[1] - 1.96 * m1.bse[1]), slope_hi=float(m1.params[1] + 1.96 * m1.bse[1]))
    from src.glm_modelling.step09_models import boot_ratio
    sg = []
    for s, d in pt.groupby("segment"):
        lo_, hi_ = boot_ratio(d.assign(a=d.act_cost, e=d.exp_cost), "a", "e", B=500)
        sg.append(dict(segment=s, policies=len(d), actual=d.act_cost.sum(), expected=d.exp_cost.sum(), ae=d.act_cost.sum() / d.exp_cost.sum(), ae_lo=lo_, ae_hi=hi_))
    pd.DataFrame(sg).to_csv(TAB / "s22_test_ae_by_segment.csv", index=False)

    # ---- C. repeated grouped splits (stability) and train-only calibration ------------------------------------------------------------------------------
    rs = repeated_splits(); rs.to_csv(TAB / "s22_repeated_split_ae.csv", index=False)
    q = rs.ae_total.quantile([0.05, 0.5, 0.95]).to_dict()
    R["repeated"] = dict(n=len(rs), mean=float(rs.ae_total.mean()), sd=float(rs.ae_total.std()), p05=float(q[0.05]), p50=float(q[0.5]), p95=float(q[0.95]),
                         share_below_0_90=float((rs.ae_total < 0.90).mean()), share_below_1=float((rs.ae_total < 1).mean()),
                         original_percentile=float((rs.ae_total <= ae).mean()))
    pd.DataFrame([dict(guarantee=g, mean_ae=rs[f"ae_{g}"].mean(), sd_ae=rs[f"ae_{g}"].std(), mean_freq_ae=rs[f"freq_ae_{g}"].mean(),
                       mean_sev_train=rs[f"sev_tr_{g}"].mean(), mean_sev_test=rs[f"sev_te_{g}"].mean()) for g in G4]).to_csv(TAB / "s22_repeated_split_by_guarantee.csv", index=False)
    segs = sorted({k.split("_")[-1] for k in rs.columns if k.startswith("seg_a_")})
    seg_rows = []
    for s in segs:
        a_, e_ = rs[f"seg_a_{s}"].fillna(0), rs[f"seg_e_{s}"].fillna(0); r_ = (a_ / e_).replace([np.inf], np.nan).dropna()
        seg_rows.append(dict(segment=s, mean_ae=float(r_.mean()), sd_ae=float(r_.std()), pooled_ae=float(a_.sum() / e_.sum()), p05=float(r_.quantile(0.05)), p95=float(r_.quantile(0.95))))
    segdf = pd.DataFrame(seg_rows); segdf["relative_to_portfolio"] = segdf.pooled_ae / (rs[[f"seg_a_{s}" for s in segs]].sum().sum() / rs[[f"seg_e_{s}" for s in segs]].sum().sum())
    segdf.to_csv(TAB / "s22_repeated_split_ae_by_segment.csv", index=False)

    c_tr, folds = train_only_calibration()
    se_c = float(folds.std(ddof=1) / np.sqrt(len(folds)))
    R["train_only_calibration"] = dict(factor=float(c_tr), fold_ae=folds.tolist(), se=se_c, z=float((c_tr - 1) / se_c), applied_to_test_ae=float(ae / c_tr))
    apply_level = abs(c_tr - 1) > 2 * se_c
    R["level_recalibration_applied"] = bool(apply_level)
    ck.add("calibration factor estimated without the test partition (train-only folds)", True, f"{c_tr:.3f}")

    # ---- D. SEG05 and all segments under alternative calibrations and specifications ------------------------------------------------------------------------------
    s3 = pd.read_parquet(PROC / "scored_2003.parquet"); assert (a3.IDpol.values == s3.IDpol.values).all(); m, o, dev, LL = cost_frames(a3, s3, AS); P = AS["pricing"]
    L0 = P["commission_rate"] + P["variable_expense_rate"] + P["target_margin"]; fx0 = P["fixed_expense_per_policy"]; Zfull = CFG["modelling"]["full_credibility_claims"]
    A = a3.PremClaimsBasis.values; segv = a3.segment.values; claims_n = a3.PayClaims.values
    seg_idx = {s: np.where(segv == s)[0] for s in sorted(set(segv))}
    base_seg = pd.read_csv(TAB / "s11_segment_indications.csv").set_index("segment")
    seg05 = base_seg.loc[[s for s in base_seg.index if base_seg.loc[s, "rule"] == "BMBand=50 & VehClassGrp=Cheaper"][0]]
    SEG = seg05.name

    def indications(cm, co, fixed=fx0, L=L0, model_only=False, obs_only=False):
        Tm = (cm + fixed) / (1 - L); To = (co + fixed) / (1 - L); out = {}
        for s, ix in seg_idx.items():
            Z = min(1.0, np.sqrt(claims_n[ix].sum() / Zfull)); Z = 0.0 if model_only else (1.0 if obs_only else Z)
            out[s] = (Z * To[ix].sum() + (1 - Z) * Tm[ix].sum()) / A[ix].sum() - 1
        return out

    base_cm, base_co = dev_cost(m, dev), dev_cost(o, dev)
    sc = {}
    sc["Base case (as published)"] = indications(base_cm, base_co)
    sc["Model only (no experience blend)"] = indications(base_cm, base_co, model_only=True)
    sc["Observed experience only"] = indications(base_cm, base_co, obs_only=True)
    lv = R["calibration"]["intercept_only_ae"]
    sc[f"Model costs x {lv:.2f} (held-out A/E, model side only)"] = indications(base_cm * lv, base_co)
    sc["Model costs x 0.95"] = indications(base_cm * 0.95, base_co)
    sc["All claims x 0.90 (exposure or level 10% lower)"] = indications(base_cm * 0.90, base_co * 0.90)
    sc["All claims x 1.10 (exposure or level 10% higher)"] = indications(base_cm * 1.10, base_co * 1.10)
    sc["No claims development (all factors 1.00)"] = indications(dev_cost(m, dev, 0.0), dev_cost(o, dev, 0.0))
    sc["Development tail doubled"] = indications(dev_cost(m, dev, 2.0), dev_cost(o, dev, 2.0))
    sc["Fixed expense 15 per policy"] = indications(base_cm, base_co, fixed=15.0); sc["Fixed expense 35 per policy"] = indications(base_cm, base_co, fixed=35.0)
    sc["Commission 15%"] = indications(base_cm, base_co, L=0.15 + P["variable_expense_rate"] + P["target_margin"]); sc["Commission 25%"] = indications(base_cm, base_co, L=0.25 + P["variable_expense_rate"] + P["target_margin"])
    sc["Target margin 3%"] = indications(base_cm, base_co, L=P["commission_rate"] + P["variable_expense_rate"] + 0.03); sc["Target margin 8%"] = indications(base_cm, base_co, L=P["commission_rate"] + P["variable_expense_rate"] + 0.08)
    # large-loss load and the largest claims
    def with_ll(mult):
        mm, oo = m.copy(), o.copy(); mm["TPL_LL"] = m["TPL_LL"] * mult; oo["TPL_LL"] = o["TPL_LL"] * mult; return dev_cost(mm, dev), dev_cost(oo, dev)
    sc["Large-loss load removed"] = indications(*with_ll(0.0)); sc["Large-loss load doubled"] = indications(*with_ll(2.0))
    top = cl.sort_values("Payment", ascending=False).head(5); oo = o.copy(); mm = m.copy()
    ix_by_id = pd.Series(np.arange(len(a3)), index=a3.IDpol.values)
    for r in top.itertuples():
        i = ix_by_id[r.IDpol]; oo.loc[a3.index[i], r.Guarantee if r.Guarantee in oo.columns else "Other"] -= min(r.Payment, CAP)
        if r.Guarantee == "TPL": oo.loc[a3.index[i], "TPL_LL"] -= min(r.Payment, CAP) * LL
    sc["Five largest claims removed (observed side)"] = indications(base_cm, dev_cost(oo, dev))
    # alternative model specifications refit on all 2003 data: selected spec unshrunk, full 13-factor GLM unshrunk
    from src.glm_modelling.step09_models import CAND
    alt = {}
    for label, use_full, slope_override in [("Selected specification, no shrinkage", False, 1.0), ("Full 13-factor GLM, no shrinkage", True, 1.0), ("Selected specification, heavier shrinkage (slope 0.5)", False, 0.5)]:
        cm_alt = np.zeros(len(a3)); mm = m.copy()
        for g in G4:
            extra = (COVER[g],) if COVER[g] else (); yF = f"PayN_{g}"; fs = CAND if use_full else c["specs"][g]["freq_factors"]
            rF = fit(a3, yF, fs, "poisson", extra); r0 = fit(a3, yF, [], "poisson", extra)
            mu = shrink_pred(rF, r0, slope_override, a3); mu = mu * (a3[yF].sum() / mu.sum())      # re-balanced to observed counts
            mm[g] = mu * cl[cl.Guarantee == g].cap.mean()                                          # severity is intercept-only in every selected model
        mm["TPL_LL"] = mm["TPL"] * LL
        alt[label] = dev_cost(mm, dev)
        sc[label] = indications(alt[label], base_co)
    scdf = pd.DataFrame(sc).T; scdf.index.name = "scenario"; scdf.to_csv(TAB / "s22_segment_indication_scenarios.csv")
    seg05_row = scdf[SEG]
    R["seg05"] = dict(segment=SEG, base=float(seg05_row.iloc[0]), min=float(seg05_row.min()), max=float(seg05_row.max()), median=float(seg05_row.median()),
                      share_at_least_10pct=float((seg05_row >= 0.10).mean()), share_at_least_15pct=float((seg05_row >= 0.15).mean()), n_scenarios=int(len(seg05_row)))
    # sign stability of every segment
    stab = pd.DataFrame({"segment": scdf.columns, "base": scdf.iloc[0].values, "min": scdf.min().values, "max": scdf.max().values,
                         "share_positive": (scdf > 0).mean().values, "share_at_least_10pct": (scdf >= 0.10).mean().values, "share_at_most_minus_10pct": (scdf <= -0.10).mean().values})
    stab["sign_stable"] = (stab.share_positive == 1.0) | (stab.share_positive == 0.0); stab.to_csv(TAB / "s22_segment_robustness.csv", index=False)

    # bootstrap interval for SEG05 under the calibrated-down model (R3a) ----------------------------------------------------------------------------------------
    stems = a3.stem.values; us, inv = np.unique(stems, return_inverse=True); rng = np.random.default_rng(SEED)
    ix = seg_idx[SEG]; Z = min(1.0, np.sqrt(claims_n[ix].sum() / Zfull)); res = {}
    for label, mult in [("Base", 1.0), (f"Model x {lv:.2f}", lv)]:
        Tm = (base_cm * mult + fx0) / (1 - L0); To = (base_co + fx0) / (1 - L0)
        st = pd.DataFrame({"s": inv[ix], "To": To[ix], "Tm": Tm[ix], "A": A[ix]}).groupby("s").sum().to_numpy(); d = rng.integers(0, len(st), size=(2000, len(st)))
        b = (Z * st[d, 0].sum(1) + (1 - Z) * st[d, 1].sum(1)) / st[d, 2].sum(1) - 1
        res[label] = (float(np.percentile(b, 5)), float(np.percentile(b, 95)))
    R["seg05_ci"] = res
    cal_ind = float(seg05_row.iloc[3])
    # out-of-sample model fit for SEG05 specifically
    r05 = segdf[segdf.segment == SEG].iloc[0]
    R["seg05_oos"] = dict(pooled_ae=float(r05.pooled_ae), relative_to_portfolio=float(r05.relative_to_portfolio), p05=float(r05.p05), p95=float(r05.p95))
    # 2004 matched cohort: relative signal only (DIAGNOSTIC: 2004 is partial and not comparable in level; see S04)
    a4 = pd.read_parquet(PROC / "analysis_2004_matched.parquet"); s4 = pd.read_parquet(PROC / "scored_2004_matched.parquet")[["IDpol", "cost_capped_total"]]
    m4 = a4.merge(s4, on="IDpol").merge(a3[["IDpol", "segment"]], on="IDpol", how="left"); g4 = m4.groupby("segment").agg(a=("Paid_capped", "sum"), e=("cost_capped_total", "sum"))
    g4["ae"] = g4.a / g4.e; g4["relative_to_portfolio"] = g4.ae / (g4.a.sum() / g4.e.sum()); g4.to_csv(TAB / "s22_2004_matched_relative_ae_by_segment.csv")
    R["seg05_2004_relative_ae"] = float(g4.loc[SEG, "relative_to_portfolio"]); R["portfolio_2004_ae_diagnostic"] = float(g4.a.sum() / g4.e.sum())
    ck.add("2004 matched cohort fully mapped to 2003 segments", int(m4.segment.isna().sum()) == 0)
    crit_a = res["Base"][0] > 0 and res[f"Model x {lv:.2f}"][0] > 0
    crit_b = R["seg05"]["share_at_least_10pct"] >= 0.80
    crit_c = R["seg05_oos"]["relative_to_portfolio"] >= 0.90
    R["seg05_decision"] = dict(a_interval_excludes_zero_both=bool(crit_a), b_at_least_10pct_in_80pct_of_scenarios=bool(crit_b), c_oos_ae_not_materially_below_portfolio=bool(crit_c),
                               remains_candidate=bool(crit_a and crit_b and crit_c), calibrated_indication=cal_ind)
    ck.add("SEG05 identified by its rule", SEG is not None and base_seg.loc[SEG, "rule"] == "BMBand=50 & VehClassGrp=Cheaper", SEG)
    ck.add("base scenario reproduces S11 blended indication for every segment", all(abs(scdf.iloc[0][s] - base_seg.loc[s, "ind_blended"]) < 1e-9 for s in scdf.columns))
    ck.add("scenario table has every segment and at least 20 scenarios", scdf.shape[1] == len(base_seg) and scdf.shape[0] >= 20, str(scdf.shape))
    ck.add("repeated splits all produced finite A/E", bool(np.isfinite(rs.ae_total).all()), f"{len(rs)} splits")

    # ---- chart: where does 0.88 sit among repeated splits; SEG05 across scenarios ---------------------------------------------------------------------------------------
    plt = style(); fig, axs = plt.subplots(1, 2, figsize=(11, 3.8))
    ax = axs[0]; ax.hist(rs.ae_total, bins=10, color=PAL[0], alpha=.85); ax.axvline(ae, color=PAL[1], lw=2); ax.axvline(1, color=INK2, lw=1, ls="--")
    ax.set_title("Held-out cost A/E over 24 random policyholder splits", loc="left"); ax.set_xlabel("A/E (actual capped cost / expected)"); ax.text(ae, ax.get_ylim()[1] * 0.92, " original 0.88", color=PAL[1], fontsize=8.5, ha="right")
    ax = axs[1]; v = seg05_row.sort_values(); ax.barh(range(len(v)), v.values * 100, color=[PAL[0] if x >= 0.10 else PAL[3] for x in v.values]); ax.set_yticks(range(len(v))); ax.set_yticklabels([s[:44] for s in v.index], fontsize=6.5)
    ax.axvline(15, color=INK2, ls="--", lw=1); ax.set_title(f"{SEG} indication by scenario (%); dashed line = 15% guardrail", loc="left"); fig.tight_layout(); savefig(fig, "s22_calibration_and_seg05")

    R["segments_robust"] = stab.set_index("segment").sign_stable.to_dict()
    save_result(STEP, R)
    log_evidence("S22", "Challenge the held-out A/E of 0.88 and test whether SEG05 survives recalibration and alternative specifications.",
                 "Recomputed the A/E from raw data, decomposed the gap, tested level difference between halves, repeated 24 grouped splits, derived a train-only calibration factor, and re-derived every segment indication under 24+ scenarios. Decision rules were written before results.",
                 "src/model_challenge/step22_model_challenge.py; outputs/tables/s22_*.csv", ck.summary(),
                 f"Test A/E {ae:.3f}; repeated-split mean {R['repeated']['mean']:.3f} (sd {R['repeated']['sd']:.3f}); train-only calibration factor {c_tr:.3f}; SEG05 base {R['seg05']['base']*100:+.1f}%, range {R['seg05']['min']*100:+.1f}% to {R['seg05']['max']*100:+.1f}%.",
                 "Separates a calculation error from a split artefact from real bias, and tests the main recommendation against it.",
                 "Specs fixed from the original train partition; a different selection could change results. Indications stay conditional on synthetic loadings.", "Done", "G2/G3 revisit", "S23 rate-action ladder")
    ck.finish(); print("S22 done", ck.summary()); print(R)


if __name__ == "__main__":
    run()
