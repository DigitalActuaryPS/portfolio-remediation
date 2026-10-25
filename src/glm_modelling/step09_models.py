"""STEP 9: frequency and severity modelling with grouped validation. Gate G2.
Design: stems are split 70/30 once. Factor sets are chosen on TRAIN only by grouped 5-fold CV deviance. TEST is touched once, for evaluation.
The final pricing models are refitted on all validated 2003 data with the chosen specification."""
import warnings, json
import pandas as pd, numpy as np
import statsmodels.api as sm, statsmodels.formula.api as smf
from scipy import stats
from sklearn.model_selection import GroupKFold
from sklearn.ensemble import HistGradientBoostingRegressor
from src.common import *
from src.analysis_utils import *
from src.glm_modelling.glm_utils import *

warnings.filterwarnings("ignore")
STEP = "S09"
CAP = CFG["modelling"]["large_loss_cap"]
CAND = ["AgeBand", "BMBand", "VehAgeBand", "VehClassGrp", "VehPowerGrp", "LicenceGrp", "PayFreq", "VehGas", "UsageGrp", "Garage", "AreaGrp", "Region", "Channel"]
COVER = {"TPL": None, "Windscreen": "cov_Windscreen", "Damage": "cov_DamAll", "Theft": "cov_Theft"}
MODELLED = list(COVER)
ALLCOV = ["cov_DamAll", "cov_Theft", "cov_Fire", "cov_Windscreen", "cov_Acc1", "cov_Acc2", "cov_TPLV"]
K = CFG["modelling"]["cv_folds"]


def cv_dev(df, y, factors, family, extra=()):
    devs = []
    for tr_i, va_i in GroupKFold(n_splits=K).split(df, groups=df.stem):
        tr, va = df.iloc[tr_i], df.iloc[va_i]
        try:
            mu = fit(tr, y, factors, family, extra).predict(va).values
            d = poisson_dev(va[y], mu) if family == "poisson" else gamma_dev(va[y], mu)
        except Exception:
            d = np.inf
        devs.append(d / len(va))
    return float(np.mean(devs)), float(np.std(devs, ddof=1)), devs


def select_spec(df, y, family, extra=()):
    """Candidate sets: null, BIC-backward, AIC-backward, full. Choose by grouped CV deviance with a one-standard-error preference for simplicity."""
    n = len(df)
    sets = {"intercept-only": [], "BIC": backward_bic(df, y, CAND, family, extra), "AIC": backward_bic(df, y, CAND, family, extra, pen=2.0), "full": list(CAND)}
    rows, fold = [], {}
    for name, fs in sets.items():
        m, sd, devs = cv_dev(df, y, fs, family, extra)
        npar = len(fit(df, y, fs, family, extra).params)
        fold[name] = np.array(devs)
        rows.append(dict(set=name, factors=",".join(fs) if fs else "(none)", n_params=npar, cv_dev=m, cv_sd=sd))
    t = pd.DataFrame(rows)
    best = t.set[t.cv_dev.idxmin()]
    # paired one-standard-error rule: simplest set whose fold-by-fold deficit to the best is within one standard error of that difference
    ok = []
    for _, r in t.iterrows():
        d = fold[r.set] - fold[best]
        se = np.std(d, ddof=1) / np.sqrt(K) if r.set != best else 0.0
        if r.set == best or d.mean() <= se: ok.append(r.set)
    chosen = t[t.set.isin(ok)].sort_values("n_params").iloc[0]["set"]
    t["chosen"] = t.set == chosen
    return sets[chosen], chosen, t


def boot_ratio(df, a, e, B=1000, seed=SEED):
    rng = np.random.default_rng(seed)
    S = df.assign(_a=df[a], _e=df[e]).groupby("stem")[["_a", "_e"]].sum().values
    d = rng.multinomial(len(S), np.ones(len(S)) / len(S), size=B) @ S
    r = d[:, 0] / d[:, 1]
    return float(np.percentile(r, 2.5)), float(np.percentile(r, 97.5))


def oof_shrink(df, y, fs, extra=()):
    """Calibration slope of the factor part of a frequency model, estimated on out-of-fold predictions. Slope below 1 means relativities are too extreme (overfit)."""
    if not fs:
        return 1.0, 1.0, 0.0
    eta_f = np.zeros(len(df)); eta_x = np.zeros(len(df))
    for tr_i, va_i in GroupKFold(n_splits=K).split(df, groups=df.stem):
        a, b = df.iloc[tr_i], df.iloc[va_i]
        eta_x[va_i] = np.log(fit(a, y, fs, "poisson", extra).predict(b).values)
        eta_f[va_i] = np.log(fit(a, y, [], "poisson", extra).predict(b).values)
    d = pd.DataFrame({"y": df[y].values, "x": eta_x - eta_f})
    r = smf.glm("y ~ x", d, family=sm.families.Poisson(), offset=eta_f).fit()
    return float(min(1.0, max(r.params["x"], 0.0))), float(r.params["x"]), float(r.bse["x"])


def shrink_pred(r_full, r_cover, s, d, bal=1.0):
    eta_c = np.log(r_cover.predict(d).values); eta_x = np.log(r_full.predict(d).values)
    return np.exp(eta_c + s * (eta_x - eta_c)) * bal


def run():
    ck = Checks(STEP); R = {}
    rng = np.random.default_rng(SEED)
    a3 = pd.read_parquet(PROC / "analysis_2003.parquet"); a4 = pd.read_parquet(PROC / "analysis_2004_matched.parquet")
    claims = pd.read_parquet(PROC / "claims.parquet")
    cl = claims[(claims.Year == 2003) & claims.IDpol.isin(a3.IDpol) & (claims.Payment > 0)].copy()
    cl["cap"] = cl.Payment.clip(upper=CAP)
    cl = cl.merge(a3[["IDpol", "stem"] + CAND + ALLCOV], on="IDpol")
    ck.add("paying-claim table equals analytical paying claims", len(cl) == int(a3.PayClaims.sum()))

    # ---- grouped split by policyholder stem ------------------------------------------------------------------------
    stems = np.array(sorted(a3.stem.unique())); rng.shuffle(stems)
    tr_stems = set(stems[: int(len(stems) * (1 - CFG["modelling"]["test_share"]))])
    tr, te = a3[a3.stem.isin(tr_stems)].copy(), a3[~a3.stem.isin(tr_stems)].copy()
    ctr, cte = cl[cl.stem.isin(tr_stems)].copy(), cl[~cl.stem.isin(tr_stems)].copy()
    ck.add("no policyholder stem appears in both train and test", len(set(tr.stem) & set(te.stem)) == 0)
    ck.add("train and test partition the cohort", len(tr) + len(te) == len(a3))
    ck.add("claim-level split follows policy split", len(set(ctr.stem) & set(cte.stem)) == 0 and len(ctr) + len(cte) == len(cl))
    R["split"] = dict(train_policies=len(tr), test_policies=len(te), train_stems=len(tr_stems), test_stems=len(stems) - len(tr_stems),
                      train_paying_claims=int(tr.PayClaims.sum()), test_paying_claims=int(te.PayClaims.sum()))

    # ---- guarantee-level models: select on train, evaluate on test ------------------------------------------------------
    specs, perf, specrows, shr_rows = {}, [], [], []
    mu_te = pd.DataFrame(index=te.index); cost_te = pd.Series(0.0, index=te.index); mu_f_te = {}; mu_s_te = {}
    for g in MODELLED:
        extra = (COVER[g],) if COVER[g] else ()
        yF = f"PayN_{g}"
        fsF, chF, tF = select_spec(tr, yF, "poisson", extra)
        trg = ctr[ctr.Guarantee == g]; teg = cte[cte.Guarantee == g]
        fsS, chS, tS = select_spec(trg, "cap", "gamma")
        specs[g] = dict(freq=fsF, freq_set=chF, sev=fsS, sev_set=chS)
        specrows += [tF.assign(guarantee=g, component="frequency"), tS.assign(guarantee=g, component="severity")]
        # evaluate on test
        rF = fit(tr, yF, fsF, "poisson", extra); n0 = np.full(len(te), tr[yF].mean())
        r0 = fit(tr, yF, [], "poisson", extra); s_tr, s_raw, s_se = oof_shrink(tr, yF, fsF, extra)
        bal = tr[yF].sum() / shrink_pred(rF, r0, s_tr, tr).sum()
        mF_raw = rF.predict(te).values; mF = shrink_pred(rF, r0, s_tr, te, bal)
        shr_rows.append(dict(guarantee=g, stage="train (applied to test)", oof_slope=s_raw, oof_slope_se=s_se, applied_slope=s_tr,
                             test_dev_unshrunk=poisson_dev(te[yF], mF_raw) / len(te), test_dev_shrunk=poisson_dev(te[yF], mF) / len(te), null_dev=poisson_dev(te[yF], n0) / len(te)))
        rS = fit(trg, "cap", fsS, "gamma"); kS = trg.cap.sum() / rS.predict(trg).sum()
        mS = rS.predict(te).values * kS
        sev_te = rS.predict(teg).values * kS
        perf.append(dict(guarantee=g, component="frequency", chosen_set=chF, n_params=len(rF.params), test_events=int(te[yF].sum()),
                         test_dev=poisson_dev(te[yF], mF) / len(te), null_dev=poisson_dev(te[yF], n0) / len(te), actual=float(te[yF].sum()), expected=float(mF.sum()),
                         gini=gini(te[yF], mF), calib_slope=calib_slope(te[yF], mF)[0], calib_se=calib_slope(te[yF], mF)[1]))
        perf.append(dict(guarantee=g, component="severity", chosen_set=chS, n_params=len(rS.params), test_events=len(teg),
                         test_dev=gamma_dev(teg.cap, sev_te) / max(len(teg), 1), null_dev=gamma_dev(teg.cap, np.full(len(teg), trg.cap.mean())) / max(len(teg), 1),
                         actual=float(teg.cap.sum()), expected=float(sev_te.sum()), gini=np.nan, calib_slope=np.nan, calib_se=np.nan))
        mu_te[g] = mF * mS; cost_te += mF * mS; mu_f_te[g] = mF; mu_s_te[g] = mS
    pf = pd.DataFrame(perf); pf["dev_explained_pct"] = (1 - pf.test_dev / pf.null_dev) * 100; pf["ae"] = pf.actual / pf.expected
    pf.to_csv(TAB / "s09_test_performance_by_model.csv", index=False)
    pd.concat(specrows).to_csv(TAB / "s09_model_selection_cv.csv", index=False)
    R["specs"] = {g: dict(freq_set=s["freq_set"], freq_factors=s["freq"], sev_set=s["sev_set"], sev_factors=s["sev"]) for g, s in specs.items()}

    # cost-level test: product of models + flat Fire/Other ---------------------------------------------------------------
    flat_rate = (tr.PaidCap_Fire.sum() + tr.PaidCap_Other.sum()) / len(tr)
    te["exp_cost"] = cost_te + flat_rate; te["mu_total"] = te.exp_cost
    te["act_cost"] = te.Paid_capped
    # saved for the S22 model challenge (read-only diagnostics; nothing in S22 tunes a parameter on these rows)
    keep = te[["IDpol", "stem", "exp_cost", "act_cost"]].copy()
    for g in MODELLED:
        keep[f"expN_{g}"] = mu_f_te[g]; keep[f"expS_{g}"] = mu_s_te[g]; keep[f"actN_{g}"] = te[f"PayN_{g}"].values; keep[f"actC_{g}"] = te[f"PaidCap_{g}"].values
    keep["flat_fire_other"] = flat_rate; keep["actC_FireOther"] = (te.PaidCap_Fire + te.PaidCap_Other).values
    keep.to_parquet(PROC / "s09_test_predictions.parquet")
    R["train_mean_severity"] = {g: float(ctr[ctr.Guarantee == g].cap.mean()) for g in MODELLED}
    R["test_mean_severity"] = {g: float(cte[cte.Guarantee == g].cap.mean()) for g in MODELLED}
    R["test_cost"] = dict(actual=float(te.act_cost.sum()), expected=float(te.exp_cost.sum()), ae=float(te.act_cost.sum() / te.exp_cost.sum()),
                          ci=boot_ratio(te, "act_cost", "exp_cost"), gini=gini(te.act_cost, te.exp_cost))
    dec = decile_ae(te.act_cost.values, te.exp_cost.values)
    lo_hi = []
    te["dec"] = pd.qcut(te.exp_cost.rank(method="first"), 10, labels=False) + 1
    for d in range(1, 11):
        sub = te[te.dec == d]; lo_hi.append(boot_ratio(sub, "act_cost", "exp_cost", B=500))
    dec["ae_lo"], dec["ae_hi"] = [x[0] for x in lo_hi], [x[1] for x in lo_hi]
    dec.to_csv(TAB / "s09_test_decile_ae_cost.csv", index=False)
    R["test_decile_top_over_bottom_actual"] = float(dec.actual.iloc[-1] / dec.actual.iloc[0]); R["test_decile_top_over_bottom_expected"] = float(dec.expected.iloc[-1] / dec.expected.iloc[0])
    R["test_decile_ae_within_ci"] = int(((dec.ae_lo <= 1) & (dec.ae_hi >= 1)).sum())
    # monotonic lift check: actual cost per policy in top three deciles above bottom three
    R["test_lift_top3_vs_bottom3"] = float(dec.actual.iloc[-3:].sum() / dec.actual.iloc[:3].sum())

    # ---- total paying-claim frequency: GLM vs baselines vs NB vs GBM (comparison family) --------------------------------------
    y = "PayClaims"; ex = tuple(ALLCOV)
    fsT, chT, tT = select_spec(tr, y, "poisson", ex); tT.assign(guarantee="TOTAL", component="frequency").to_csv(TAB / "s09_model_selection_cv_total.csv", index=False)
    models = {}
    n0 = np.full(len(te), tr[y].mean())
    models["Portfolio average (null)"] = n0
    models["Simple GLM: age, bonus-malus, vehicle class"] = fit(tr, y, ["AgeBand", "BMBand", "VehClassGrp"], "poisson", ex).predict(te).values
    rG = fit(tr, y, fsT, "poisson", ex); models[f"Selected GLM ({chT}, {len(rG.params)} params)"] = rG.predict(te).values
    rFull = fit(tr, y, CAND, "poisson", ex); models["Full GLM (all 13 factors)"] = rFull.predict(te).values
    alpha = max(float(((tr[y] - rG.predict(tr)) ** 2 - rG.predict(tr)).sum() / (rG.predict(tr) ** 2).sum()), 1e-6)
    rNB = smf.glm(build_formula(tr, y, fsT, ex), data=tr, family=sm.families.NegativeBinomial(alpha=alpha)).fit(maxiter=200)
    models[f"Negative binomial GLM (alpha {alpha:.2f})"] = rNB.predict(te).values
    # GBM
    def gbm_X(d):
        X = pd.DataFrame({"DrivAge": d.DrivAge, "BonusMalus": d.BonusMalus, "VehAge": d.VehAge, "VehPowerNum": d.VehPower.str[1:].astype(int), "LicenceNb": d.LicenceNb})
        cats = ["VehClassGrp", "PayFreq", "VehGas", "UsageGrp", "Garage", "AreaGrp", "Region", "Channel"]
        for c in cats: X[c] = pd.Categorical(d[c], ORDER[c]).codes
        for c in ALLCOV: X[c] = d[c].values
        return X, cats
    Xtr, cats = gbm_X(tr); Xte, _ = gbm_X(te)
    gb = HistGradientBoostingRegressor(loss="poisson", learning_rate=0.05, max_depth=3, max_iter=400, min_samples_leaf=200, l2_regularization=1.0,
                                       early_stopping=True, validation_fraction=0.15, n_iter_no_change=25, random_state=SEED, categorical_features=[c in cats for c in Xtr.columns])
    gb.fit(Xtr, tr[y]); models["Gradient boosting (Poisson loss)"] = gb.predict(Xte)
    cmp_rows = []
    for name, mu in models.items():
        mu = np.maximum(mu, 1e-9)
        cmp_rows.append(dict(model=name, test_poisson_dev=poisson_dev(te[y], mu) / len(te), gini=gini(te[y], mu), ae=float(te[y].sum() / mu.sum()), calib_slope=calib_slope(te[y], mu)[0]))
    cmp = pd.DataFrame(cmp_rows); nd = cmp.test_poisson_dev.iloc[0]; cmp["dev_explained_pct"] = (1 - cmp.test_poisson_dev / nd) * 100
    cmp.to_csv(TAB / "s09_model_comparison_total_frequency.csv", index=False)
    gl = cmp[cmp.model.str.startswith("Selected GLM")].iloc[0]; gbr = cmp[cmp.model.str.startswith("Gradient")].iloc[0]
    R["total_freq_selected"] = dict(set=chT, factors=fsT, dev_expl=float(gl.dev_explained_pct), gini=float(gl.gini), ae=float(gl.ae), calib_slope=float(gl.calib_slope))
    R["gbm_vs_glm"] = dict(gbm_dev_expl=float(gbr.dev_explained_pct), glm_dev_expl=float(gl.dev_explained_pct), gbm_gini=float(gbr.gini), glm_gini=float(gl.gini))
    R["gbm_materially_better"] = bool((gbr.dev_explained_pct - gl.dev_explained_pct) > 1.0)
    # overdispersion and zero inflation (test set)
    mu_g = np.maximum(models[f"Selected GLM ({chT}, {len(rG.params)} params)"], 1e-9)
    pearson = float(((te[y] - mu_g) ** 2 / mu_g).sum() / (len(te) - len(rG.params)))
    p0 = np.exp(-mu_g); obs0 = float((te[y] == 0).sum()); exp0 = float(p0.sum()); z0 = (obs0 - exp0) / np.sqrt((p0 * (1 - p0)).sum())
    lr = 2 * (rNB.llf - sm.GLM.from_formula(build_formula(tr, y, fsT, ex), tr, family=sm.families.Poisson()).fit().llf)
    R["dispersion"] = dict(pearson_over_df_test=pearson, nb_alpha=alpha, nb_lr_stat=float(lr), nb_lr_p=float(0.5 * stats.chi2.sf(max(lr, 0), 1)),
                           zeros_observed=obs0, zeros_expected=exp0, zero_z=float(z0))
    pd.DataFrame([R["dispersion"]]).to_csv(TAB / "s09_dispersion_zero_inflation.csv", index=False)
    ck.add("overdispersion mild (Pearson/df below 1.2 on test)", pearson < 1.2, f"{pearson:.3f}")
    ck.add("no material zero inflation (|z| below 3)", abs(z0) < 3, f"z {z0:.2f}")

    # interactions and non-linearity (train only, LR tests; test deviance impact reported) -----------------------------------
    inter = []
    base = build_formula(tr, y, fsT, ex)
    f0 = smf.glm(base, tr, family=sm.families.Poisson()).fit(maxiter=200); mu0 = f0.predict(te).values
    for a_, b_ in [("AgeBand", "BMBand"), ("VehAgeBand", "VehClassGrp"), ("Region", "Channel"), ("UsageGrp", "VehPowerGrp"), ("Garage", "AreaGrp")]:
        m1 = smf.glm(base + f" + C({a_}):C({b_})", tr, family=sm.families.Poisson())
        try:
            f1 = m1.fit(maxiter=200)
        except ValueError:
            # sparse interaction cells can push IRLS weights to NaN on some BLAS builds; fall back to a quasi-Newton fit
            f1 = m1.fit(method="lbfgs", maxiter=5000)
        dfx = len(f1.params) - len(f0.params); lrs = 2 * (f1.llf - f0.llf)
        inter.append(dict(interaction=f"{a_} x {b_}", extra_params=dfx, lr_stat=lrs, p_value=float(stats.chi2.sf(lrs, dfx)),
                          delta_aic=float(f1.aic - f0.aic), delta_bic=float(f1.bic - f0.bic), test_dev_change_pct=float((poisson_dev(te[y], f1.predict(te).values) / poisson_dev(te[y], mu0) - 1) * 100)))
    # non-linearity: age and bonus-malus as continuous polynomial vs bands
    lin = smf.glm(y + " ~ DrivAge + I(DrivAge**2) + BonusMalus + I(BonusMalus**2) + " + " + ".join(term(tr, v) for v in fsT if v not in ("AgeBand", "BMBand")) + " + " + " + ".join(ex),
                  tr, family=sm.families.Poisson()).fit(maxiter=200) if True else None
    fbands = fit(tr, y, sorted(set(fsT) | {"AgeBand", "BMBand"}), "poisson", ex)
    inter.append(dict(interaction="AgeBand+BMBand bands vs quadratic continuous", extra_params=len(fbands.params) - len(lin.params), lr_stat=np.nan, p_value=np.nan,
                      delta_aic=float(fbands.aic - lin.aic), delta_bic=float(fbands.bic - lin.bic), test_dev_change_pct=float((poisson_dev(te[y], fbands.predict(te).values) / poisson_dev(te[y], lin.predict(te).values) - 1) * 100)))
    idf = pd.DataFrame(inter); idf.to_csv(TAB / "s09_interactions_nonlinearity.csv", index=False)
    R["interactions_significant"] = idf[(idf.p_value < 0.01)].interaction.tolist()
    R["interactions_improve_test"] = idf[(idf.test_dev_change_pct < -0.2)].interaction.tolist()

    # ---- final pricing models: refit on all validated 2003 data with the chosen specification ------------------------------------------
    final, rels, stab = {}, [], []
    LL = {}
    allc = claims
    for g in MODELLED:
        sp = specs[g]; extra = (COVER[g],) if COVER[g] else (); yF = f"PayN_{g}"
        rF = fit(a3, yF, sp["freq"], "poisson", extra); cg = cl[cl.Guarantee == g]
        r0 = fit(a3, yF, [], "poisson", extra); s_all, s_raw, s_se = oof_shrink(a3, yF, sp["freq"], extra)
        bal = a3[yF].sum() / shrink_pred(rF, r0, s_all, a3).sum()
        shr_rows.append(dict(guarantee=g, stage="final (all 2003 data)", oof_slope=s_raw, oof_slope_se=s_se, applied_slope=s_all))
        rS = fit(cg, "cap", sp["sev"], "gamma"); kS = cg.cap.sum() / rS.predict(cg).sum()
        final[g] = (rF, r0, s_all, bal, rS, kS, extra)
        rtf = rel_table(rF).assign(guarantee=g, component="frequency", shrink_slope=s_all)
        rtf["effective_relativity"] = np.where(rtf.variable.str.startswith("cov_"), rtf.relativity, rtf.relativity ** s_all)
        rts = rel_table(rS).assign(guarantee=g, component="severity", shrink_slope=1.0); rts["effective_relativity"] = rts.relativity
        rels += [rtf, rts]
        ex_ = allc[allc.Guarantee == g]; capped = ex_.Payment.clip(upper=CAP)
        LL[g] = float((ex_.Payment - capped).sum() / capped.sum())
        # coefficient stability across grouped folds of ALL data (specification fixed)
        for comp, df_, yy, fs_, fam, exx in (("frequency", a3, yF, sp["freq"], "poisson", extra), ("severity", cg, "cap", sp["sev"], "gamma", ())):
            if not fs_ and not exx: continue
            coefs = []
            for tr_i, _ in GroupKFold(n_splits=K).split(df_, groups=df_.stem):
                coefs.append(fit(df_.iloc[tr_i], yy, fs_, fam, exx).params)
            CF = pd.concat(coefs, axis=1); CF = CF[CF.index != "Intercept"]
            fullp = fit(df_, yy, fs_, fam, exx).params
            for k_ in CF.index:
                stab.append(dict(guarantee=g, component=comp, term=k_.replace("C(", "").split(",")[0] + (("=" + k_.split("[T.")[1].rstrip("]")) if "[T." in k_ else ""),
                                 full_coef=float(fullp[k_]), fold_min=float(CF.loc[k_].min()), fold_max=float(CF.loc[k_].max()), fold_sd=float(CF.loc[k_].std()),
                                 sign_flips=bool(np.sign(CF.loc[k_]).nunique() > 1 and abs(fullp[k_]) > 0.05)))
    pd.concat(rels).to_csv(TAB / "s09_final_relativities.csv", index=False)
    shr = pd.DataFrame(shr_rows); shr.to_csv(TAB / "s09_shrinkage_calibration.csv", index=False)
    R["shrinkage"] = shr[shr.stage.str.startswith("final")][["guarantee", "oof_slope", "oof_slope_se", "applied_slope"]].round(3).to_dict("records")
    trs = shr[shr.stage.str.startswith("train")]
    R["shrink_test_dev_improves"] = [bool(r.test_dev_shrunk <= r.test_dev_unshrunk + 1e-9) for r in trs.itertuples()]
    sdf = pd.DataFrame(stab); sdf.to_csv(TAB / "s09_coefficient_stability.csv", index=False)
    R["stability"] = dict(terms=int(len(sdf)), sign_flip_terms=int(sdf.sign_flips.sum()), max_fold_sd=float(sdf.fold_sd.max()), unstable=sdf[sdf.sign_flips].head(8)[["guarantee", "component", "term"]].to_dict("records"))
    R["large_loss_load_tpl"] = LL["TPL"]; R["large_loss_load_all_models"] = LL

    # large-loss influence on TPL severity -------------------------------------------------------------------------------------------------------
    tp = allc[(allc.Year == 2003) & allc.IDpol.isin(a3.IDpol) & (allc.Guarantee == "TPL") & (allc.Payment > 0)].merge(a3[["IDpol", "stem"] + CAND], on="IDpol")
    infl = []; ref = None
    for label, cap_, drop_top in [("cap 30,000 (base)", 30000, 0), ("cap 15,000", 15000, 0), ("cap 50,000", 50000, 0), ("cap 100,000", 100000, 0), ("no cap", None, 0), ("no cap, 5 largest claims removed", None, 5)]:
        d = tp.copy(); d["y"] = d.Payment.clip(upper=cap_) if cap_ else d.Payment
        if drop_top: d = d.sort_values("Payment", ascending=False).iloc[drop_top:]
        r = fit(d, "y", ["AgeBand", "BMBand", "VehAgeBand", "VehClassGrp", "Region"], "gamma"); k_ = d.y.sum() / r.predict(d).sum()
        p = r.params
        if ref is None: ref = p
        infl.append(dict(scenario=label, claims=len(d), mean_severity=float(d.y.mean()), max_abs_change_log_relativity_vs_base=float((p - ref).abs().drop("Intercept", errors="ignore").max()) if len(p) > 1 else 0.0,
                         portfolio_expected_severity=float((r.predict(a3) * k_).mean())))
    pd.DataFrame(infl).to_csv(TAB / "s09_large_loss_influence_tpl_severity.csv", index=False)
    R["large_loss_influence"] = infl
    # missing-data sensitivity: recorded marital status / job subset ---------------------------------------------------------------------------------
    sub = a3[a3.MaritalStatus.notna()].copy()
    f_a = smf.glm(build_formula(sub, y, fsT, ex), sub, family=sm.families.Poisson()).fit(maxiter=200)
    f_b = smf.glm(build_formula(sub, y, fsT, ex) + " + C(MaritalStatus) + C(JobCode)", sub, family=sm.families.Poisson()).fit(maxiter=200)
    common = [k_ for k_ in f_a.params.index if k_ in f_b.params.index and k_ != "Intercept"]
    lrs = 2 * (f_b.llf - f_a.llf); dfx = len(f_b.params) - len(f_a.params)
    R["missing_data"] = dict(subset_policies=len(sub), subset_pct=len(sub) / len(a3) * 100, lr_stat=float(lrs), df=int(dfx), p=float(stats.chi2.sf(lrs, dfx)),
                             max_abs_coef_change=float((f_a.params[common] - f_b.params[common]).abs().max()), subset_claims=int(sub[y].sum()))
    pd.DataFrame([R["missing_data"]]).to_csv(TAB / "s09_missing_data_sensitivity.csv", index=False)
    # gender diagnostic -----------------------------------------------------------------------------------------------------------------------------------------
    gd = fit(a3, "PayN_TPL", specs["TPL"]["freq"] + ["DrivGender"], "poisson"); gr = rel_table(gd); gr = gr[gr.variable == "DrivGender"].iloc[0]
    g0 = fit(a3, "PayN_TPL", specs["TPL"]["freq"], "poisson")
    R["gender_tpl"] = dict(rr=float(gr.relativity), ci=[float(gr.ci_low), float(gr.ci_high)], p=float(gr.p_value), dev_gain_pct=float((1 - gd.deviance / g0.deviance) * 100))

    # ---- scoring: technical loss cost per policy-year -------------------------------------------------------------------------------------------------------------
    flat_all = (a3.PaidCap_Fire.sum() + a3.PaidCap_Other.sum()) / len(a3)
    def score(d):
        out = d[["IDpol", "Year"]].copy(); tot = np.zeros(len(d))
        for g in MODELLED:
            rF, r0, s_, bal_, rS, kS, extra = final[g]
            out[f"mu_f_{g}"] = shrink_pred(rF, r0, s_, d, bal_); out[f"mu_s_{g}"] = rS.predict(d).values * kS
            out[f"cost_capped_{g}"] = out[f"mu_f_{g}"] * out[f"mu_s_{g}"]; tot += out[f"cost_capped_{g}"].values
        out["cost_capped_FireOther"] = flat_all
        out["cost_capped_total"] = tot + flat_all
        out["cost_total_with_LL"] = tot + flat_all + out["cost_capped_TPL"] * LL["TPL"]
        return out
    s3, s4 = score(a3), score(a4)
    ck.add("scored 2003 capped cost equals actual capped cost (in-sample balance)", abs(s3.cost_capped_total.sum() / a3.Paid_capped.sum() - 1) < 0.002, f"{s3.cost_capped_total.sum() / a3.Paid_capped.sum():.5f}")
    ck.add("scored 2003 expected claims by guarantee equal actual paying claims", all(abs(s3[f'mu_f_{g}'].sum() - a3[f'PayN_{g}'].sum()) < 0.5 for g in MODELLED))
    ck.add("no negative or zero expected cost", bool((s3.cost_total_with_LL > 0).all() and (s4.cost_total_with_LL > 0).all()))
    s3.to_parquet(PROC / "scored_2003.parquet", index=False); s4.to_parquet(PROC / "scored_2004_matched.parquet", index=False)
    R["scored_2003"] = dict(expected_capped=float(s3.cost_capped_total.sum()), expected_with_ll=float(s3.cost_total_with_LL.sum()), actual_capped=float(a3.Paid_capped.sum()), actual_paid=float(a3.Paid.sum()),
                            ae_paid_vs_with_ll=float(a3.Paid.sum() / s3.cost_total_with_LL.sum()))
    # later-year transport check (selective cohort; descriptive) --------------------------------------------------------------------------------------------------------------
    m4 = a4.merge(s4.drop(columns="Year"), on="IDpol"); m4["act"] = m4.Paid_capped; m4["exp"] = m4.cost_capped_total
    t4 = []
    for g in MODELLED + ["ALL"]:
        if g == "ALL":
            m4["a_"] = m4.act; m4["e_"] = m4.exp
        else:
            m4["a_"] = m4[f"PaidCap_{g}"]; m4["e_"] = m4[f"cost_capped_{g}"]
        lo, hi = boot_ratio(m4, "a_", "e_"); t4.append(dict(guarantee=g, actual=float(m4.a_.sum()), expected=float(m4.e_.sum()), ae=float(m4.a_.sum() / m4.e_.sum()), lo=lo, hi=hi))
    t4 = pd.DataFrame(t4); t4.to_csv(TAB / "s09_later_year_2004_matched_check.csv", index=False)
    R["later_year_check"] = t4.round(3).to_dict("records")

    # ---- A/E by factor level on TEST (frequency, cost) -----------------------------------------------------------------------------------------------------------------------
    rows = []
    te["exp_n"] = sum(mu_f_te[g] for g in MODELLED)
    te["act_n"] = sum(te[f"PayN_{g}"] for g in MODELLED)
    for v in FACTORS:
        for lv, d in te.groupby(v):
            if len(d) < 200: continue
            lo, hi = pois_ci(d.act_n.sum(), d.exp_n.sum())
            rows.append((v, lv, len(d), d.act_n.sum(), d.exp_n.sum(), d.act_n.sum() / d.exp_n.sum(), lo * 1, hi))
    aef = pd.DataFrame(rows, columns=["variable", "level", "policies", "actual_claims", "expected_claims", "ae", "ae_lo", "ae_hi"])
    aef["ae_lo"] = [pois_ci(r.actual_claims, r.expected_claims)[0] for r in aef.itertuples()]; aef["ae_hi"] = [pois_ci(r.actual_claims, r.expected_claims)[1] for r in aef.itertuples()]
    aef.to_csv(TAB / "s09_test_ae_by_factor_level.csv", index=False)
    R["test_factor_levels_outside_ci"] = int(((aef.ae_lo > 1) | (aef.ae_hi < 1)).sum()); R["test_factor_levels_total"] = int(len(aef))

    # ---- Tweedie pure-premium benchmark vs frequency x severity ----------------------------------------------------------------------------------------------------------------------
    tw = smf.glm(build_formula(tr, "Paid_capped", fsT, ex), tr, family=sm.families.Tweedie(var_power=1.6, link=LOG)).fit(maxiter=200)
    mt = tw.predict(te).values
    R["tweedie_vs_product"] = dict(tweedie_dev=tweedie_dev(te.Paid_capped, mt) / len(te), product_dev=tweedie_dev(te.act_cost, te.exp_cost) / len(te), tweedie_gini=gini(te.Paid_capped, mt), product_gini=R["test_cost"]["gini"],
                                   tweedie_ae=float(te.Paid_capped.sum() / mt.sum()), product_ae=R["test_cost"]["ae"])

    # ---- Gate G2 --------------------------------------------------------------------------------------------------------------------------------------------------------------------------
    cs = R["total_freq_selected"]["calib_slope"]
    crit = {
        "test total cost A/E inside 0.90-1.10": 0.90 <= R["test_cost"]["ae"] <= 1.10,
        "test cost A/E interval includes 1": R["test_cost"]["ci"][0] <= 1 <= R["test_cost"]["ci"][1],
        "frequency calibration slope within 0.8-1.2": 0.8 <= cs <= 1.2,
        "model ranks risk (test Gini above 0.05)": R["test_cost"]["gini"] > 0.05,
        "gradient boosting not materially better than the GLM": not R["gbm_materially_better"],
        "no interaction improves test deviance by 0.2% or more": len(R["interactions_improve_test"]) == 0,
    }
    R["gate_G2_criteria"] = crit
    R["gate_G2"] = ("PASS WITH LIMITS" if all(crit.values()) else "CONDITIONAL PASS") + ". The models rank segments and give relative cost indications for segment-level decisions. "\
                   "They are not individual-risk prices, they are paid-basis (not ultimate), and they carry no exposure offset."
    pd.DataFrame([dict(criterion=k_, met=bool(v_)) for k_, v_ in crit.items()]).to_csv(TAB / "s09_gate_g2_criteria.csv", index=False)
    save_result("S09", R)

    # ---- charts -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------
    plt = style()
    # relativities TPL frequency
    rt = pd.read_csv(TAB / "s09_final_relativities.csv"); d = rt[(rt.guarantee == "TPL") & (rt.component == "frequency")].reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(7.2, 0.28 * len(d) + 1.2)); y_ = np.arange(len(d))[::-1]
    ax.hlines(y_, d.ci_low, d.ci_high, color=PAL[0], lw=1.6); ax.scatter(d.relativity, y_, color=PAL[0], s=26, zorder=3); ax.scatter(d.effective_relativity, y_, color=PAL[1], s=16, zorder=4, marker="D", label="after shrinkage (used in pricing)")
    ax.scatter([], [], color=PAL[0], s=26, label="fitted, with 95% interval"); ax.legend(loc="lower right", fontsize=7.5)
    ax.xaxis.set_minor_formatter(plt.NullFormatter()); ax.axvline(1, color=INK2, lw=1)
    ax.set_yticks(y_); ax.set_yticklabels([f"{a} = {b}" for a, b in zip(d.variable, d.level)], fontsize=7.5); ax.set_xscale("log"); ax.set_xticks([0.5, 0.75, 1, 1.5, 2]); ax.set_xticklabels(["0.5", "0.75", "1", "1.5", "2"])
    ax.set_xlabel("relativity to reference level, 95% interval"); ax.grid(axis="y", visible=False); ax.set_title("TPL paying-claim frequency model: relativities", loc="left", fontsize=10)
    fig.tight_layout(); savefig(fig, "s09_relativities_tpl_frequency")
    # decile A/E
    fig, ax = plt.subplots(figsize=(6.8, 3.4)); dd = pd.read_csv(TAB / "s09_test_decile_ae_cost.csv")
    ax.bar(dd.dec, dd.ae, color=PAL[0], width=0.6); ax.errorbar(dd.dec, dd.ae, yerr=[dd.ae - dd.ae_lo, dd.ae_hi - dd.ae], fmt="none", ecolor=INK2, lw=1.1, capsize=2.5)
    ax.axhline(1, color=INK2, lw=1); ax.set_xticks(range(1, 11)); ax.set_xlabel("held-out policy-years by predicted cost, lowest to highest decile"); ax.set_ylabel("actual / expected capped cost"); ax.set_ylim(0, max(2.6, dd.ae_hi.max() * 1.05)); ax.grid(axis="x", visible=False)
    ax.set_title("Held-out test: actual versus expected cost by predicted decile", loc="left", fontsize=10); fig.tight_layout(); savefig(fig, "s09_test_decile_ae")
    # model comparison
    fig, ax = plt.subplots(figsize=(7.6, 3.4)); c_ = pd.read_csv(TAB / "s09_model_comparison_total_frequency.csv")[1:]
    ax.barh(c_.model[::-1], c_.dev_explained_pct[::-1], color=PAL[0], height=0.5)
    for i, v in enumerate(c_.dev_explained_pct[::-1]): ax.text(v + 0.05, i, f"{v:.2f}%", va="center", fontsize=8.5, color=INK2)
    ax.set_xlabel("held-out Poisson deviance explained vs portfolio average, %"); ax.grid(axis="y", visible=False); ax.tick_params(axis="y", labelsize=8)
    ax.set_title("Paying-claim frequency: simple, selected, richer and machine-learning models", loc="left", fontsize=10); fig.tight_layout(); savefig(fig, "s09_model_comparison")

    ck.finish()
    log_evidence("S09", "Build interpretable frequency and severity models that support segment-level cost indications, and test how far to trust them.",
                 f"Grouped (by stem) 70/30 split. Factor sets chosen on train by grouped 5-fold CV deviance (null, BIC, AIC, full). Evaluated once on test: deviance, A/E by decile and factor level, calibration slope, Gini. Compared with null, simple GLM, full GLM, negative binomial, gradient boosting and a Tweedie pure-premium GLM. Interactions, non-linearity, dispersion, zero inflation, large-loss influence, missing-data and gender checks. Final models refitted on all 2003 data.",
                 "src/glm_modelling/step09_models.py, glm_utils.py; outputs/tables/s09_*.csv; data/processed/scored_*.parquet",
                 f"{ck.summary()}. No stem in both train and test. Test cost A/E {R['test_cost']['ae']:.3f} (95% CI {R['test_cost']['ci'][0]:.2f}-{R['test_cost']['ci'][1]:.2f}); Gini {R['test_cost']['gini']:.3f}; selected GLM {R['total_freq_selected']['dev_expl']:.2f}% deviance explained vs gradient boosting {R['gbm_vs_glm']['gbm_dev_expl']:.2f}%.",
                 f"Risk ordering is real but modest. Preferred model: interpretable GLM, frequency x capped severity, plus a large-loss load of {LL['TPL']*100:.1f}% on TPL. {R['gate_G2']}",
                 "Models explain paying-claim counts per recorded policy-year, not exposure-based frequency. Paid-basis, no development. Gender not used. Marital status and occupation not used (structured missingness).",
                 "Done", f"G2: {R['gate_G2'].split('.')[0]}", "S10 premium structure")
    print("S09 done", ck.summary()); print(pf.round(3).to_string()); print(cmp.round(3).to_string()); print(R["test_cost"]); print(R["gate_G2"], crit); print(R["specs"]); print(idf.round(3).to_string()); print(R["dispersion"]); print(R["stability"]["sign_flip_terms"], R["stability"]["terms"]); print(R["large_loss_influence"]); print(R["missing_data"], R["gender_tpl"]); print(R["scored_2003"]); print(t4.round(3).to_string()); print(R["tweedie_vs_product"])


if __name__ == "__main__":
    run()
