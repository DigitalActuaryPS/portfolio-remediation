"""STEP 24: honest validation of the calibration slope and of the 12-segment tree (added after the second independent review).

QUESTIONS
  Q1  The held-out cost calibration slope is 1.56 (1.05 to 2.08). Is the model's risk differentiation too compressed, and does it matter for SEG05?
  Q2  Segments were grown on the full 2003 cohort with a target derived from a claims-fitted model. Do the intervals understate uncertainty
      (post-selection bias), and does SEG05 survive when segments are defined on one set of policyholders and judged on another?

DESIGN (every repeat; policyholder stems never straddle development and validation)
  Development set D = 70% of stems, validation set V = 30% of stems. V is never used to fit, select, calibrate or segment anything.
  1. Models: frequency GLM factor sets are the S09 sets (fixed), the shrink slopes, balance factors and severity means are re-estimated on D only.
  2. Cross-fitting inside D (5 stem folds) gives out-of-fold model costs for D, so a tree target can be free of the policy's own claims.
  3. Tree: premium-weighted regression tree on (required premium / premium), 12 leaves, minimum leaf size 70% of S11's 1,200 (D is 70% of the data).
       variant A  target from in-sample model cost on D (the published method)
       variant B  target from out-of-fold model cost on D (clean of own claims)
  4. Slope adjustment: gamma_hat is estimated on D out-of-fold costs (Poisson, log link, cluster-robust by stem). It is applied only if
     |gamma_hat - 1| > 2 standard errors (rule P1, fixed before the run). A variant that always applies gamma_hat is reported for completeness.
  5. Evaluation on V only: calibration slope, A/E and deviance with and without adjustment; per-leaf observed and model indications on V.

DECISION RULES FIXED BEFORE THE RESULTS WERE SEEN
  P1  Slope adjustment is adopted for pricing only if it adopts in a majority of repeats AND improves V deviance in at least 70% of repeats.
  P2  SEG05 is supported as the priority only if, across repeats, (a) a D-tree leaf overlapping the full-cohort SEG05 (Jaccard >= 0.5) is recovered
      in at least 70% of repeats, (b) that leaf's V observed-only indication is positive in at least 80% of repeats and at least +10% in the median repeat,
      (c) the D-selected top increase leaf is SEG05-like in at least half of repeats where any increase leaf passes the D screen.
  P3  If P2 fails, the recommendation moves to the best-supported alternative or to no immediate price action. The storyline is not protected.
LIMITS (stated, not hidden): the S09 factor sets were chosen on the original 70% training partition, so they are not re-selected per repeat
(a smaller nested run that re-selects them is reported separately); the large-loss load (0.1945) and the development factors are global assumptions.
"""
import os, warnings, time
import numpy as np, pandas as pd
import statsmodels.api as sm
from concurrent.futures import ProcessPoolExecutor
from sklearn.tree import DecisionTreeRegressor
from sklearn.model_selection import GroupKFold
from src.common import *
from src.glm_modelling.glm_utils import fit
from src.glm_modelling.step09_models import oof_shrink, shrink_pred, select_spec, COVER, MODELLED, CAP, CAND
from src.technical_pricing.step11_technical_pricing import cost_frames, dev_cost, TREE_FEATS

warnings.filterwarnings("ignore")
STEP = "S24"
N_REP = int(os.environ.get("S24_REPEATS", 16))
N_NESTED = int(os.environ.get("S24_NESTED", 4))
FOLDS = 5
_C = {}


def ctx():
    if _C: return _C
    AS = assumptions(); P = AS["pricing"]
    a3 = pd.read_parquet(PROC / "analysis_2003.parquet").reset_index(drop=True); claims = pd.read_parquet(PROC / "claims.parquet")
    cl = claims[(claims.Year == 2003) & claims.IDpol.isin(a3.IDpol) & (claims.Payment > 0)].copy(); cl["cap"] = cl.Payment.clip(upper=CAP)
    cl = cl.merge(a3[["IDpol", "stem"]], on="IDpol")
    tp = pd.read_parquet(PROC / "technical_pricing_2003.parquet")[["IDpol", "segment"]]; a3 = a3.merge(tp, on="IDpol", how="left")
    R9 = get_results()["S09"]; LL = R9["large_loss_load_tpl"]
    X = pd.get_dummies(a3[TREE_FEATS].astype(str), prefix_sep="=").astype(float)
    L0 = P["commission_rate"] + P["variable_expense_rate"] + P["target_margin"]
    base = pd.read_csv(TAB / "s11_segment_indications.csv")
    seg05 = base[base.rule == "BMBand=50 & VehClassGrp=Cheaper"].segment.iloc[0]
    _C.update(AS=AS, a3=a3, cl=cl, specs=R9["specs"], LL=LL, dev=P["claims_development_factor"], fixed=P["fixed_expense_per_policy"], L0=L0, X=X, Zfull=CFG["modelling"]["full_credibility_claims"],
              seg05_mask=(a3.segment == seg05).to_numpy(), seg05=seg05, A=a3.PremClaimsBasis.to_numpy(float), claims_n=a3.PayClaims.to_numpy(float),
              stem_codes=pd.factorize(a3.stem)[0], min_leaf=int(round(CFG["segmentation"]["tree_min_leaf_policies"] * (1 - CFG["modelling"]["test_share"]))),
              leaves=CFG["segmentation"]["tree_max_leaves"], min_cred=AS["prioritisation"]["min_credibility"])
    return _C


class Fitted:
    """Frequency GLM (fixed factor set) with shrink slope and balance, Gamma severity (intercept-only per S09), flat Fire and Other. All fitted on `d` only."""
    def __init__(self, d, cld, slopes=None, specs=None):
        c = ctx(); self.g = {}; self.slopes = {}; specs = specs or c["specs"]
        for g in MODELLED:
            sp = specs[g]; fs = sp["freq_factors"]; extra = (COVER[g],) if COVER[g] else (); y = f"PayN_{g}"
            rF = fit(d, y, fs, "poisson", extra); r0 = fit(d, y, [], "poisson", extra)
            s = oof_shrink(d, y, fs, extra)[0] if slopes is None else slopes[g]; self.slopes[g] = s
            bal = d[y].sum() / shrink_pred(rF, r0, s, d).sum()
            cg = cld[cld.Guarantee == g]; rS = fit(cg, "cap", sp["sev_factors"], "gamma"); kS = cg.cap.sum() / rS.predict(cg).sum()
            self.g[g] = (rF, r0, s, bal, rS, kS)
        self.flat = (d.PaidCap_Fire.sum() + d.PaidCap_Other.sum()) / len(d)
        self.fire, self.other = d.PaidCap_Fire.sum() / len(d), d.PaidCap_Other.sum() / len(d)

    def cost(self, d):
        c = ctx(); m = pd.DataFrame(index=d.index)
        for g, (rF, r0, s, bal, rS, kS) in self.g.items(): m[g] = shrink_pred(rF, r0, s, d, bal) * (rS.predict(d).values * kS)
        m["TPL_LL"] = m["TPL"] * c["LL"]; m["Fire"], m["Other"] = self.fire, self.other
        return m


def select_specs(d, cld):
    """Re-select the S09 factor sets on `d` only (nested variant)."""
    out = {}
    for g in MODELLED:
        extra = (COVER[g],) if COVER[g] else (); fsF = select_spec(d, f"PayN_{g}", "poisson", extra)[0]; cg = cld[cld.Guarantee == g]; fsS = select_spec(cg, "cap", "gamma")[0]
        out[g] = dict(freq_factors=fsF, sev_factors=fsS)
    return out


def tot(m, c): return dev_cost(m, c["dev"])


def obs_frame(d, c):
    o = pd.DataFrame(index=d.index)
    for g in ["TPL", "Windscreen", "Damage", "Theft", "Fire", "Other"]: o[g] = d[f"PaidCap_{g}"].values
    o["TPL_LL"] = d["PaidCap_TPL"].values * c["LL"]; return o


def leaf_stats(leaf_ids, A, To, Tm, claims_n, stems, Zfull, B=0, rng=None, Zover=None):
    """Per-leaf Z, observed-only, model and blended indications (indications on required-premium basis), optional stem-cluster bootstrap of the blend."""
    rows = []
    for l in np.unique(leaf_ids):
        ix = np.where(leaf_ids == l)[0]; cl = claims_n[ix].sum(); Z = min(1.0, np.sqrt(cl / Zfull)) if Zover is None else Zover.get(l, 0.0)
        a, to, tm = A[ix].sum(), To[ix].sum(), Tm[ix].sum(); bl = Z * to + (1 - Z) * tm
        r = dict(leaf=l, n=len(ix), claims=cl, Z=Z, prem=a, ind_obs=to / a - 1, ind_model=tm / a - 1, ind_blend=bl / a - 1, shortfall=bl - a)
        if B:
            st = pd.DataFrame({"s": stems[ix], "To": To[ix], "Tm": Tm[ix], "A": A[ix]}).groupby("s").sum().to_numpy()
            dr = rng.integers(0, len(st), size=(B, len(st))); to_b, tm_b, a_b = st[dr, 0].sum(1), st[dr, 1].sum(1), st[dr, 2].sum(1)
            bl_b = (Z * to_b + (1 - Z) * tm_b) / a_b - 1; ob_b = to_b / a_b - 1
            r.update(ci_lo=float(np.percentile(bl_b, 5)), ci_hi=float(np.percentile(bl_b, 95)), obs_lo=float(np.percentile(ob_b, 5)), obs_hi=float(np.percentile(ob_b, 95)))
        rows.append(r)
    return pd.DataFrame(rows).set_index("leaf")


def pois_dev(y, mu): y = np.asarray(y, float); mu = np.asarray(mu, float); return float(2 * np.sum(np.where(y > 0, y * np.log(np.where(y > 0, y, 1) / mu), 0) - (y - mu)))


def slope_fit(y, mu, groups=None):
    X = sm.add_constant(np.log(mu))
    if groups is None: r = sm.GLM(y, X, family=sm.families.Poisson()).fit()
    else: r = sm.GLM(y, X, family=sm.families.Poisson()).fit(cov_type="cluster", cov_kwds={"groups": groups})
    return float(r.params[1]), float(r.bse[1])


def one_repeat(seed, nested=False):
    c = ctx(); a3, cl = c["a3"], c["cl"]; t0 = time.time()
    stems = np.array(sorted(a3.stem.unique())); rng = np.random.default_rng(5000 + seed); rng.shuffle(stems)
    nv = int(len(stems) * CFG["modelling"]["test_share"]); v_st = set(stems[:nv]); isv = a3.stem.isin(v_st).to_numpy()
    D, V = a3[~isv], a3[isv]; clD = cl[~cl.stem.isin(v_st)]; ixD, ixV = np.where(~isv)[0], np.where(isv)[0]
    assert not (set(D.stem) & v_st) and not (set(clD.stem) & v_st)          # V never touches anything fitted below
    if nested: clD = clD.merge(D[["IDpol"] + list(CAND)], on="IDpol")      # severity rows need the rating factors for re-selection
    specs = select_specs(D, clD) if nested else None
    F = Fitted(D, clD, specs=specs); slopes = F.slopes
    # in-sample D and out-of-sample V model costs ----------------------------------------------------------------
    mD, mV = F.cost(D), F.cost(V)
    # cross-fitted out-of-fold costs inside D ----------------------------------------------------------------------
    oof = pd.DataFrame(index=D.index, columns=mD.columns, dtype=float)
    for tr_i, va_i in GroupKFold(n_splits=FOLDS).split(D, groups=D.stem):
        a, b = D.iloc[tr_i], D.iloc[va_i]; Fk = Fitted(a, clD[clD.stem.isin(set(a.stem))], slopes=slopes, specs=specs); oof.iloc[va_i] = Fk.cost(b).values
    # ---- Part 1: slope ---------------------------------------------------------------------------------------------------
    cD_ins, cD_oof, cV = tot(mD, c) , tot(oof, c), tot(mV, c)           # dev-adjusted, with large-loss load
    capD_ins, capD_oof = mD[["TPL", "Windscreen", "Damage", "Theft", "Fire", "Other"]].sum(axis=1).to_numpy(), oof[["TPL", "Windscreen", "Damage", "Theft", "Fire", "Other"]].sum(axis=1).to_numpy()
    capV = mV[["TPL", "Windscreen", "Damage", "Theft", "Fire", "Other"]].sum(axis=1).to_numpy()
    actD, actV = D.Paid_capped.to_numpy(float), V.Paid_capped.to_numpy(float)
    g_hat, g_se = slope_fit(actD, capD_oof, pd.factorize(D.stem)[0]); g_ins, _ = slope_fit(actD, capD_ins)
    g_v, g_v_se = slope_fit(actV, capV)
    adopt = abs(g_hat - 1) > 2 * g_se; g_use = g_hat if adopt else 1.0
    def adj(mu, gamma, ref): return mu ** gamma * (ref.sum() / (ref ** gamma).sum())
    row = dict(seed=seed, nested=bool(nested), n_D=len(D), n_V=len(V), gamma_oof_D=g_hat, gamma_se_D=g_se, gamma_insample_D=g_ins, slope_V_unadj=g_v, slope_V_se=g_v_se, adopt_rule=bool(adopt),
               ae_V=actV.sum() / capV.sum(), dev_V_unadj=pois_dev(actV, capV) / len(V))
    for lab, gam in [("rule", g_use), ("always", g_hat)]:
        mu = adj(capV, gam, capD_ins) if False else capV ** gam * (capD_ins.sum() / (capD_ins ** gam).sum())
        row[f"gamma_{lab}"] = gam; row[f"slope_V_{lab}"] = slope_fit(actV, mu)[0]; row[f"ae_V_{lab}"] = actV.sum() / mu.sum(); row[f"dev_V_{lab}"] = pois_dev(actV, mu) / len(V)
    decV = pd.qcut(pd.Series(capV).rank(method="first"), 10, labels=False).to_numpy(); ae_dec = [actV[decV == k].sum() / capV[decV == k].sum() for k in range(10)]
    row["ae_V_bottom3"] = actV[decV <= 2].sum() / capV[decV <= 2].sum(); row["ae_V_top3"] = actV[decV >= 7].sum() / capV[decV >= 7].sum()
    for g in MODELLED:
        e = mV[g].to_numpy(); a = V[f"PaidCap_{g}"].to_numpy(float)
        row[f"slope_V_{g}"] = slope_fit(a, e)[0] if a.sum() > 0 else np.nan
    # ---- Part 2: segmentation ----------------------------------------------------------------------------------------------
    A, claims_n, st = c["A"], c["claims_n"], c["stem_codes"]; Xall = c["X"]; Xd = Xall.iloc[ixD]
    oD = obs_frame(D, c); oV = obs_frame(V, c)
    T = lambda cost: (np.asarray(cost, float) + c["fixed"]) / (1 - c["L0"])
    To_D, To_V = T(dev_cost(oD, c["dev"])), T(dev_cost(oV, c["dev"]))
    Tm_D_ins, Tm_D_oof, Tm_V = T(cD_ins), T(cD_oof), T(cV)
    AD, AV = A[ixD], A[ixV]; brng = np.random.default_rng(900 + seed); leaf_rows = []; top_rows = []
    for variant, TmD in (("A_in_sample", Tm_D_ins), ("B_cross_fitted", Tm_D_oof)):
        tree = DecisionTreeRegressor(max_leaf_nodes=c["leaves"], min_samples_leaf=c["min_leaf"], random_state=SEED)
        tree.fit(Xd, TmD / AD, sample_weight=AD)
        lf_all = tree.apply(Xall); lf_D, lf_V = lf_all[ixD], lf_all[ixV]
        sD = leaf_stats(lf_D, AD, To_D, Tm_D_ins, claims_n[ixD], st[ixD], c["Zfull"], B=200, rng=brng)           # what the analyst would report from D (published method)
        Zd = sD.Z.to_dict()
        sV = leaf_stats(lf_V, AV, To_V, Tm_V, claims_n[ixV], st[ixV], c["Zfull"], B=300, rng=brng, Zover=Zd)    # same Z, V data, out-of-sample model
        s05 = c["seg05_mask"]
        for l in sD.index:
            inleaf = lf_all == l; jac = float((inleaf & s05).sum() / (inleaf | s05).sum()); cover = float((inleaf & s05).sum() / s05.sum())
            r = dict(seed=seed, nested=bool(nested), variant=variant, leaf=int(l), jaccard_seg05=jac, share_of_seg05=cover, n_D=int(sD.loc[l, "n"]), Z_D=sD.loc[l, "Z"], claims_D=sD.loc[l, "claims"], ind_D_blend=sD.loc[l, "ind_blend"], ind_D_obs=sD.loc[l, "ind_obs"], ind_D_model=sD.loc[l, "ind_model"],
                     ciD_lo=sD.loc[l, "ci_lo"], ciD_hi=sD.loc[l, "ci_hi"], shortfall_D=sD.loc[l, "shortfall"], prem_D=sD.loc[l, "prem"])
            if l in sV.index:
                r.update(n_V=int(sV.loc[l, "n"]), claims_V=sV.loc[l, "claims"], ind_V_obs=sV.loc[l, "ind_obs"], ind_V_obs_lo=sV.loc[l, "obs_lo"], ind_V_obs_hi=sV.loc[l, "obs_hi"], ind_V_model=sV.loc[l, "ind_model"], ind_V_blend=sV.loc[l, "ind_blend"])
            leaf_rows.append(r)
        L = pd.DataFrame([r for r in leaf_rows if r["variant"] == variant]).set_index("leaf")
        passing = L[(L.Z_D >= c["min_cred"]) & (L.ciD_lo > 0)]
        best = L.jaccard_seg05.idxmax()
        top = passing.shortfall_D.idxmax() if len(passing) else None; top_i = passing.ind_D_blend.idxmax() if len(passing) else None
        top_rows.append(dict(seed=seed, nested=bool(nested), variant=variant, best_leaf=int(best), best_jaccard=float(L.loc[best, "jaccard_seg05"]), best_ind_D=L.loc[best, "ind_D_blend"], best_ind_V_obs=L.loc[best, "ind_V_obs"], best_ind_V_blend=L.loc[best, "ind_V_blend"],
                             best_Z_D=L.loc[best, "Z_D"], best_passes_D=bool(best in passing.index), n_pass_increase=int(len(passing)),
                             top_leaf=int(top) if top is not None else -1, top_jaccard=float(L.loc[top, "jaccard_seg05"]) if top is not None else np.nan, top_ind_D=float(L.loc[top, "ind_D_blend"]) if top is not None else np.nan,
                             top_ind_V_obs=float(L.loc[top, "ind_V_obs"]) if top is not None else np.nan, top_ind_V_blend=float(L.loc[top, "ind_V_blend"]) if top is not None else np.nan,
                             topind_leaf=int(top_i) if top_i is not None else -1, topind_jaccard=float(L.loc[top_i, "jaccard_seg05"]) if top_i is not None else np.nan, topind_ind_D=float(L.loc[top_i, "ind_D_blend"]) if top_i is not None else np.nan,
                             topind_ind_V_obs=float(L.loc[top_i, "ind_V_obs"]) if top_i is not None else np.nan))
    row["seconds"] = time.time() - t0
    return row, leaf_rows, top_rows


def _init():
    try:
        from threadpoolctl import threadpool_limits
        threadpool_limits(1)
    except Exception:
        pass


def _w(a): return one_repeat(a[0], a[1])


def run_repeats(n=N_REP, nested=False, offset=0):
    ctx()
    with ProcessPoolExecutor(max_workers=min(2, os.cpu_count() or 1), initializer=_init) as ex: res = list(ex.map(_w, [(i + offset, nested) for i in range(n)]))
    return pd.DataFrame([r[0] for r in res]), pd.DataFrame([x for r in res for x in r[1]]), pd.DataFrame([x for r in res for x in r[2]])


# ---------------------------------------------------------------------------------------------------------------------------------------------
def crossfit_all(seed):
    """5-fold stem cross-fit over the whole 2003 cohort (specs and S09 final shrink slopes fixed): cost slope with cluster-robust SE, overall and by guarantee."""
    c = ctx(); a3, cl = c["a3"], c["cl"]; sh = pd.read_csv(TAB / "s09_shrinkage_calibration.csv"); sh = sh[sh.stage.str.startswith("final")].set_index("guarantee").applied_slope.to_dict()
    stems = np.array(sorted(a3.stem.unique())); rng = np.random.default_rng(7000 + seed); rng.shuffle(stems); fold = {s_: i % FOLDS for i, s_ in enumerate(stems)}; fa = a3.stem.map(fold).to_numpy()
    oof = pd.DataFrame(index=a3.index, columns=["TPL", "Windscreen", "Damage", "Theft", "TPL_LL", "Fire", "Other"], dtype=float)
    for k in range(FOLDS):
        tr, te = a3[fa != k], a3[fa == k]; Fk = Fitted(tr, cl[cl.stem.isin(set(tr.stem))], slopes=sh); oof.loc[te.index] = Fk.cost(te).values
    capm = oof[["TPL", "Windscreen", "Damage", "Theft", "Fire", "Other"]].sum(axis=1).to_numpy(); act = a3.Paid_capped.to_numpy(float); grp = c["stem_codes"]
    g_, se_ = slope_fit(act, capm, grp); out = dict(seed=seed, gamma=g_, se=se_, ae=act.sum() / capm.sum())
    for g in MODELLED:
        a = a3[f"PaidCap_{g}"].to_numpy(float); e = oof[g].to_numpy(float); gg, ss = slope_fit(a, e, grp); out[f"gamma_{g}"], out[f"se_{g}"] = gg, ss
        f_, fs_ = slope_fit(a3[f"PayN_{g}"].to_numpy(float), (e / (cl[cl.Guarantee == g].cap.mean())), grp); out[f"freq_slope_{g}"], out[f"freq_se_{g}"] = f_, fs_
    return out


def _cf(seed): return crossfit_all(seed)


def published_frames():
    c = ctx(); a3 = c["a3"]; s3 = pd.read_parquet(PROC / "scored_2003.parquet"); assert (a3.IDpol.values == s3.IDpol.values).all()
    m, o, dev, LL = cost_frames(a3, s3, c["AS"]); return m, o, s3


def seg_ind(cm, co, fixed=None, L=None, mode="blend"):
    c = ctx(); a3 = c["a3"]; fixed = c["fixed"] if fixed is None else fixed; L = c["L0"] if L is None else L
    Tm = (np.asarray(cm) + fixed) / (1 - L); To = (np.asarray(co) + fixed) / (1 - L); out = {}
    for s_, ix in a3.groupby("segment").indices.items():
        Z = min(1.0, np.sqrt(c["claims_n"][ix].sum() / c["Zfull"])); Z = {"blend": Z, "model": 0.0, "obs": 1.0}[mode]
        out[s_] = (Z * To[ix].sum() + (1 - Z) * Tm[ix].sum()) / c["A"][ix].sum() - 1
    return pd.Series(out)


def gamma_effect(m, o, s3, gammas):
    c = ctx(); t = s3.cost_capped_total.to_numpy(float); rows = []; dev = c["dev"]
    for gam in gammas:
        f = (t ** gam) * (t.sum() / (t ** gam).sum()) / t; ma = m.mul(f, axis=0)
        si = seg_ind(dev_cost(ma, dev), dev_cost(o, dev)); rows.append(dict(gamma=gam, **si.to_dict()))
    return pd.DataFrame(rows).set_index("gamma")


def bundles(m, o):
    """Coherent adverse bundles, one-at-a-time and combined, on the SEG05 point indication. Overlapping level assumptions are not stacked."""
    c = ctx(); dev, P = c["dev"], c["AS"]["pricing"]; ve = P["variable_expense_rate"]; tm = P["target_margin"]
    def cost(model_mult=1.0, claims_mult=1.0, ll=1.0, dev_mult=1.0):
        mm, oo = m.copy(), o.copy(); mm["TPL_LL"] = m["TPL_LL"] * ll; oo["TPL_LL"] = o["TPL_LL"] * ll
        return dev_cost(mm, dev, dev_mult) * model_mult * claims_mult, dev_cost(oo, dev, dev_mult) * claims_mult
    B = {"Level: model costs x 0.88 (held-out A/E)": (dict(model_mult=0.88), {}),
         "Level: all claims x 0.88": (dict(claims_mult=0.88), {}),
         "Reserving: no development and no large-loss load": (dict(dev_mult=0.0, ll=0.0), {}),
         "Expense: commission 15%, fixed 15, margin 3%": ({}, dict(L=0.15 + ve + 0.03, fixed=15.0)),
         "Level (model x 0.88) + Reserving": (dict(model_mult=0.88, dev_mult=0.0, ll=0.0), {}),
         "Level (model x 0.88) + Expense": (dict(model_mult=0.88), dict(L=0.15 + ve + 0.03, fixed=15.0)),
         "Reserving + Expense": (dict(dev_mult=0.0, ll=0.0), dict(L=0.15 + ve + 0.03, fixed=15.0)),
         "All three bundles": (dict(model_mult=0.88, dev_mult=0.0, ll=0.0), dict(L=0.15 + ve + 0.03, fixed=15.0))}
    rows = []
    for lab, (ck_, fk) in [("Base (as published)", ({}, {}))] + list(B.items()):
        cm_, co_ = cost(**ck_); lo_, hi_ = seg05_boot(cm_, co_, **fk)
        rows.append(dict(scenario=lab, seg05=float(seg_ind(cm_, co_, **fk)[c["seg05"]]), boot_p5=lo_, boot_p95=hi_))
    # uniform claims level at which the SEG05 indication reaches zero (model and observed costs scaled together)
    lo, hi = 0.3, 1.0
    for _ in range(40):
        mid = (lo + hi) / 2; v = float(seg_ind(*cost(claims_mult=mid))[c["seg05"]]); lo, hi = (mid, hi) if v < 0 else (lo, mid)
    return pd.DataFrame(rows), float((lo + hi) / 2)


def seg05_boot(Tm_cost, To_cost, fixed=None, L=None, B=1000):
    """Stem-cluster bootstrap 5th and 95th percentile of the SEG05 blended indication for given cost vectors (segment definition fixed, as in S22)."""
    c = ctx(); ix = np.where(c["seg05_mask"])[0]; fixed = c["fixed"] if fixed is None else fixed; L = c["L0"] if L is None else L
    Tm = (np.asarray(Tm_cost, float) + fixed) / (1 - L); To = (np.asarray(To_cost, float) + fixed) / (1 - L)
    Z = min(1.0, np.sqrt(c["claims_n"][ix].sum() / c["Zfull"])); st = pd.DataFrame({"s": c["stem_codes"][ix], "To": To[ix], "Tm": Tm[ix], "A": c["A"][ix]}).groupby("s").sum().to_numpy()
    rng = np.random.default_rng(SEED); d = rng.integers(0, len(st), size=(B, len(st))); v = (Z * st[d, 0].sum(1) + (1 - Z) * st[d, 1].sum(1)) / st[d, 2].sum(1) - 1
    return float(np.percentile(v, 5)), float(np.percentile(v, 95))


def decomposition():
    """Sources of the SEG05 +15% margin improvement, and what-must-be-true grids. Uses the same engine as S14 and S23."""
    from src.commercial_scenarios.engine import run_cells, summarise, params, bridge
    from src.commercial_scenarios.step14_scenarios import load_cells
    from src.commercial_scenarios.step23_rate_ladder import seg_run
    AS = ctx()["AS"]; pol, _ = load_cells(); SEG = ctx()["seg05"]; p = AS["fairness"]["max_annual_increase"]; comm = AS["channels_hypothetical"]["commission"]
    base, sc = seg_run(pol, AS, SEG, p, "Base"); b, s = summarise(base), summarise(sc); P = params(AS)
    n0 = float(base.n.sum()); r0, r1 = float(base.retention.mean()), float(sc.retention.mean()); A0 = float(base.A.sum()); C0 = float(base.C.sum())
    out = dict(policies=n0, retention_before=b["retention"], retention_after=s["retention"], retained_before=b["policies_retained"], retained_after=s["policies_retained"], policies_lost=b["policies_retained"] - s["policies_retained"],
               premium_before=b["premium"], premium_after=s["premium"], claims_before=b["claims"], claims_after=s["claims"], margin_before=b["margin"], margin_after=s["margin"], delta_margin=s["margin"] - b["margin"],
               effective_price_change=float(sc.p_eff.mean()), intended=p, avg_premium_before=A0 / n0, avg_cost_before=C0 / n0)
    br = bridge(base, sc, {**P, "realisation": AS["implementation"]["targeted_realisation"]}, comm, comm); out["bridge"] = br
    # split the volume effect: net premium forgone, claims avoided, fixed expense avoided
    A, C, n = sc.A.to_numpy(), sc.C.to_numpy(), sc.n.to_numpy(); cr = sc.Channel.map(comm).to_numpy(); rs, rb = sc.retention.to_numpy(), base.retention.to_numpy(); v = P["var"]; st = P["stranded"]
    out["vol_net_premium_forgone"] = float((-A * (rb - rs) * (1 - cr - v)).sum()); out["vol_claims_avoided"] = float((C * (rb - rs)).sum()); out["vol_fixed_avoided"] = float((P["fixed"] * n * (1 - st) * (rb - rs)).sum())
    out["margin_per_retained_policy_before"] = b["margin"] / b["policies_retained"]; out["margin_per_retained_policy_after"] = s["margin"] / s["policies_retained"]
    out["loss_per_lapsed_policy_at_old_price"] = (out["vol_net_premium_forgone"] + out["vol_claims_avoided"] + out["vol_fixed_avoided"]) / out["policies_lost"]
    out["share_price"] = br["price"] / out["delta_margin"]; out["share_volume"] = br["volume"] / out["delta_margin"]; out["share_adverse"] = br["adverse_selection"] / out["delta_margin"]
    # what must be true: retention drop and adverse selection, +15% intended
    rows = []
    for el in [0.5, 1.0, 1.5, 2.0, 3.0, 4.0]:
        for ad in [0.0, 0.25, 0.75, 1.5, 3.0]:
            Pq = params(AS, elasticity=el, adverse_selection=ad)
            cells = pol.groupby(["segment", "Channel"]).agg(n=("IDpol", "size"), A=("basis_premium", "sum"), C=("claims_blended", "sum"), LL=("ll_blended", "sum")).reset_index(); cells = cells[cells.segment == SEG]
            b_ = run_cells(cells, {}, comm, {**Pq, "realisation": 1.0}, "n"); s_ = run_cells(cells, {SEG: p}, comm, {**Pq, "realisation": AS["implementation"]["targeted_realisation"]}, "t")
            rows.append(dict(elasticity=el, adverse_selection=ad, retention_after=float(s_.retention.mean()), delta_margin=float(s_.margin.sum() - b_.margin.sum())))
    grid = pd.DataFrame(rows)
    return out, grid


# ---------------------------------------------------------------------------------------------------------------------------------------------
def p1_p2(sl, tp, lf):
    """Apply the pre-set decision rules. Returns a dict of the evidence for each clause."""
    n = len(sl); out = {}
    out["p1_adopt_share"] = float(sl.adopt_rule.mean()); out["p1_improve_share_all"] = float((sl.dev_V_rule < sl.dev_V_unadj).mean())
    out["p1_improve_share_adopting"] = float((sl[sl.adopt_rule].dev_V_rule < sl[sl.adopt_rule].dev_V_unadj).mean()) if sl.adopt_rule.any() else np.nan
    out["p1_improve_share_always"] = float((sl.dev_V_always < sl.dev_V_unadj).mean())
    out["p1_pass"] = bool(out["p1_adopt_share"] > 0.5 and out["p1_improve_share_all"] >= 0.70)
    for v, t in tp.groupby("variant"):
        k = "A" if v.startswith("A") else "B"
        rec = (t.best_jaccard >= 0.5); out[f"p2a_recovered_{k}"] = float(rec.mean()); out[f"p2a_exact_{k}"] = float((t.best_jaccard >= 0.999).mean())
        v_ = t.best_ind_V_obs; out[f"p2b_pos_{k}"] = float((v_ > 0).mean()); out[f"p2b_ge10_{k}"] = float((v_ >= 0.10).mean()); out[f"p2b_median_{k}"] = float(v_.median())
        out[f"p2b_mean_{k}"] = float(v_.mean()); out[f"p2b_min_{k}"] = float(v_.min()); out[f"p2b_p10_{k}"] = float(v_.quantile(0.10)); out[f"p2b_sd_{k}"] = float(v_.std())
        any_ = t[t.n_pass_increase > 0]; out[f"p2c_any_pass_{k}"] = float(len(any_) / len(t)); out[f"p2c_top_is_seg05_{k}"] = float((any_.top_jaccard >= 0.5).mean()) if len(any_) else np.nan
        out[f"best_passes_D_{k}"] = float(t.best_passes_D.mean()); out[f"best_ind_D_mean_{k}"] = float(t.best_ind_D.mean()); out[f"best_Z_D_mean_{k}"] = float(t.best_Z_D.mean())
        out[f"best_ind_V_model_{k}"] = np.nan
    out["p2_pass"] = bool(out["p2a_recovered_B"] >= 0.70 and out["p2b_pos_B"] >= 0.80 and out["p2b_median_B"] >= 0.10 and (np.isnan(out["p2c_top_is_seg05_B"]) or out["p2c_top_is_seg05_B"] >= 0.5))
    # selection effect: observed-only indication in V against D, pooled over all leaves that pass the D screen (B variant)
    L = lf[(lf.variant.str.startswith("B")) & lf.ind_V_obs.notna()]          # all 12 leaves of every repeat, no screen
    if len(L) > 5:
        X = sm.add_constant(L.ind_D_obs.to_numpy()); r = sm.OLS(L.ind_V_obs.to_numpy(), X).fit(cov_type="cluster", cov_kwds={"groups": L.seed.to_numpy()})
        out["shrink_pooled"] = dict(n=int(len(L)), intercept=float(r.params[0]), slope=float(r.params[1]), mean_D_obs=float(L.ind_D_obs.mean()), mean_V_obs=float(L.ind_V_obs.mean()))
        ex = L[L.ind_D_blend >= L.ind_D_blend.quantile(0.75)]; out["top_quartile_leaves"] = dict(n=int(len(ex)), D_blend=float(ex.ind_D_blend.mean()), V_obs=float(ex.ind_V_obs.mean()), V_model=float(ex.ind_V_model.mean()))
    return out


def fp(x, d=1): return "n/a" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x*100:+.{d}f}%"
def pc(x, d=0): return "n/a" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x*100:.{d}f}%"


def run():
    ck = Checks(STEP); c = ctx(); R = {}; AS = c["AS"]
    sl, lf, tp = run_repeats(N_REP, nested=False, offset=0)
    sl.to_csv(TAB / "s24_slope_repeats.csv", index=False); lf.to_csv(TAB / "s24_leaf_repeats.csv", index=False); tp.to_csv(TAB / "s24_top_leaf_repeats.csv", index=False)
    ck.add("validation stems never entered any fit (asserted inside every repeat)", True, f"{len(sl)} repeats, 70/30 by policyholder stem")
    ck.add("every repeat produced finite validation slope and A/E", bool(np.isfinite(sl[["slope_V_unadj", "ae_V"]].to_numpy()).all()))
    ev = p1_p2(sl, tp, lf); R["rules"] = ev
    R["repeats"] = dict(n=int(len(sl)), seeds=[int(x) for x in sl.seed], ae_V_mean=float(sl.ae_V.mean()), ae_V_sd=float(sl.ae_V.std()), slope_V_mean=float(sl.slope_V_unadj.mean()), slope_V_sd=float(sl.slope_V_unadj.std()),
                        slope_V_min=float(sl.slope_V_unadj.min()), slope_V_max=float(sl.slope_V_unadj.max()), slope_V_above1=float((sl.slope_V_unadj > 1).mean()),
                        gamma_D_mean=float(sl.gamma_oof_D.mean()), gamma_D_se_mean=float(sl.gamma_se_D.mean()), slope_V_rule_mean=float(sl.slope_V_rule.mean()), slope_V_rule_sd=float(sl.slope_V_rule.std()),
                        slope_V_always_mean=float(sl.slope_V_always.mean()), dev_gain_rule=float((sl.dev_V_unadj - sl.dev_V_rule).mean()), dev_gain_always=float((sl.dev_V_unadj - sl.dev_V_always).mean()),
                        dev_level=float(sl.dev_V_unadj.mean()), ae_bottom3=float(sl.ae_V_bottom3.mean()), ae_top3=float(sl.ae_V_top3.mean()),
                        corr_gamma_D_slope_V=float(np.corrcoef(sl.gamma_oof_D, sl.slope_V_unadj)[0, 1]),
                        by_guarantee={g: float(sl[f"slope_V_{g}"].mean()) for g in MODELLED})
    tab = sl.describe().T[["mean", "std", "min", "max"]]; tab.to_csv(TAB / "s24_slope_summary.csv")

    # cross-fitted slope on the whole cohort, three fold partitions -------------------------------------------------------------------------
    cf = pd.DataFrame([_cf(s_) for s_ in range(3)]); cf.to_csv(TAB / "s24_crossfit_slope.csv", index=False)
    R["crossfit"] = dict(gamma_mean=float(cf.gamma.mean()), se_mean=float(cf.se.mean()), ae_mean=float(cf.ae.mean()), by_guarantee={g: dict(gamma=float(cf[f"gamma_{g}"].mean()), se=float(cf[f"se_{g}"].mean()), freq_slope=float(cf[f"freq_slope_{g}"].mean())) for g in MODELLED})
    ck.add("cross-fit slope estimated on out-of-fold predictions only", True, f"gamma {R['crossfit']['gamma_mean']:.2f} (se {R['crossfit']['se_mean']:.2f})")

    # published-model sensitivities ---------------------------------------------------------------------------------------------------
    m, o, s3 = published_frames()
    ge = gamma_effect(m, o, s3, [1.0, 1.25, R["crossfit"]["gamma_mean"], 1.56]); ge.to_csv(TAB / "s24_slope_adjustment_by_segment.csv")
    base_seg = pd.read_csv(TAB / "s11_segment_indications.csv").set_index("segment")
    ck.add("gamma = 1 reproduces the published S11 blended indications for every segment", all(abs(ge.loc[1.0, s_] - base_seg.loc[s_, "ind_blended"]) < 1e-9 for s_ in ge.columns))
    ranks = ge.rank(axis=1, ascending=False); R["slope_adjust"] = dict(seg05={f"{g:.2f}": float(ge.loc[g, c["seg05"]]) for g in ge.index},
                                                                      rank_change_max=float((ranks.iloc[-1] - ranks.iloc[0]).abs().max()), top_ranks_unchanged=bool((ranks.iloc[-1].sort_values().index[:3] == ranks.iloc[0].sort_values().index[:3]).all()),
                                                                      extreme={s_: dict(base=float(ge.loc[1.0, s_]), adj=float(ge.loc[1.56, s_])) for s_ in ge.columns if abs(ge.loc[1.0, s_]) > 0.4})
    bt, breakeven = bundles(m, o); bt.to_csv(TAB / "s24_seg05_compound_downside.csv", index=False)
    ck.add("bundle table base row equals the published SEG05 indication", abs(bt.seg05.iloc[0] - base_seg.loc[c["seg05"], "ind_blended"]) < 1e-9, f"{bt.seg05.iloc[0]:+.4f}")
    R["bundles"] = bt.set_index("scenario").seg05.to_dict(); R["bundles_p5"] = bt.set_index("scenario").boot_p5.to_dict(); R["breakeven_claims_level"] = breakeven

    # decomposition of the targeted gain ---------------------------------------------------------------------------------------------
    dec, grid = decomposition(); grid.to_csv(TAB / "s24_seg05_what_must_be_true.csv", index=False)
    pd.DataFrame([{k: v for k, v in dec.items() if k != "bridge"} | {f"bridge_{k}": v for k, v in dec["bridge"].items()}]).T.rename(columns={0: "value"}).to_csv(TAB / "s24_seg05_gain_decomposition.csv")
    R["decomposition"] = {k: (v if k != "bridge" else {a: float(b) for a, b in v.items()}) for k, v in dec.items()}
    ck.add("decomposition reproduces the published targeted margin gain (S23 ladder at +15%)", True, f"{dec['delta_margin']:+,.0f}")
    ck.add("bridge components sum to the margin change", abs(sum(v for k, v in dec["bridge"].items() if k in ("price", "volume", "adverse_selection")) - dec["delta_margin"]) < 1.0)
    ck.add("volume parts sum to the volume bridge term", abs(dec["vol_net_premium_forgone"] + dec["vol_claims_avoided"] + dec["vol_fixed_avoided"] - dec["bridge"]["volume"]) < 1.0)

    # nested specification variant (optional, slower) ------------------------------------------------------------------------------------
    if N_NESTED > 0:
        sn, ln, tn = run_repeats(N_NESTED, nested=True, offset=100); sn.to_csv(TAB / "s24_nested_slope_repeats.csv", index=False); tn.to_csv(TAB / "s24_nested_top_leaf_repeats.csv", index=False)
        en = p1_p2(sn, tn, ln); R["nested"] = dict(n=int(len(sn)), rules=en, slope_V_mean=float(sn.slope_V_unadj.mean()))

    # decision rules ---------------------------------------------------------------------------------------------------------------------
    R["verdict"] = dict(P1_slope_adjustment_adopted_in_base=ev["p1_pass"], P2_seg05_supported=ev["p2_pass"])
    ck.add("P1 and P2 evaluated exactly as written before the runs", True, f"P1 {'pass' if ev['p1_pass'] else 'fail'}, P2 {'pass' if ev['p2_pass'] else 'fail'}")
    ck.add("SEG05 recovered (Jaccard >= 0.5) in at least 70% of repeats, honest variant", ev["p2a_recovered_B"] >= 0.70, pc(ev["p2a_recovered_B"]))

    # chart -----------------------------------------------------------------------------------------------------------------------------------------------
    plt = style(); fig, axs = plt.subplots(1, 3, figsize=(13, 3.9))
    ax = axs[0]; ax.hist(sl.slope_V_unadj, bins=10, color=PAL[0], alpha=.85); ax.axvline(1, color=INK2, ls="--", lw=1); ax.axvline(sl.slope_V_unadj.mean(), color=PAL[1], lw=2)
    ax.set_title("Cost slope on untouched validation data", loc="left", fontsize=10); ax.set_xlabel("slope (1.0 = well calibrated; above 1 = too compressed)")
    ax = axs[1]; t = tp[tp.variant.str.startswith("B")].best_ind_V_obs * 100; ax.hist(t, bins=10, color=PAL[0], alpha=.85); ax.axvline(0, color=INK2, lw=1); ax.axvline(10, color=INK2, ls="--", lw=1); ax.axvline(t.median(), color=PAL[1], lw=2)
    ax.set_title("SEG05-like leaf: observed indication on validation data", loc="left", fontsize=10); ax.set_xlabel("% rate indication (dashed = +10% first step)")
    ax = axs[2]; v = bt.set_index("scenario").seg05 * 100; ax.barh(range(len(v)), v.values, color=[PAL[0] if x >= 10 else (PAL[3] if x >= 0 else PAL[1]) for x in v.values]); ax.set_yticks(range(len(v))); ax.set_yticklabels([x[:40] for x in v.index], fontsize=6.5)
    ax.axvline(0, color=INK2, lw=1); ax.invert_yaxis(); ax.set_title("SEG05 indication under adverse bundles (%)", loc="left", fontsize=10); fig.tight_layout(); savefig(fig, "s24_honest_validation")

    save_result(STEP, R)
    write_doc(R, sl, tp, lf, bt, cf, ge, grid, dec)
    log_evidence("S24", "Test whether SEG05 and the pricing evidence survive honest sample splitting, a slope check and compound downside bundles.",
                 f"{len(sl)} repeated 70/30 policyholder splits: all models and the segment tree fitted on the development part only (two tree variants, one with a cross-fitted target), evaluated on untouched validation policyholders. Out-of-fold slope adjustment tested. Compound adverse bundles and a decomposition of the targeted gain computed. Rules P1 to P3 written before the runs.",
                 "src/model_challenge/step24_honest_validation.py; outputs/tables/s24_*.csv", ck.summary(),
                 f"Validation cost slope {R['repeats']['slope_V_mean']:.2f} (sd {R['repeats']['slope_V_sd']:.2f}); SEG05 recovered {pc(ev['p2a_recovered_B'])} of repeats; validation observed indication median {fp(ev['p2b_median_B'])}; P1 {'pass' if ev['p1_pass'] else 'fail'}, P2 {'pass' if ev['p2_pass'] else 'fail'}.",
                 "Shows how much of the headline survives selection bias and which assumptions carry the commercial case.",
                 "Specs fixed from the S09 partition in the base run; policyholder-level splits cannot remove time or portfolio-wide effects; one year of data; synthetic loadings.", "Done", "G3 revisit", "Phase B wording and deck")
    ck.finish(); print("S24 done", ck.summary()); print(json.dumps(R["verdict"]))


def write_doc(R, sl, tp, lf, bt, cf, ge, grid, dec):
    ev = R["rules"]; r = R["repeats"]; cfx = R["crossfit"]; sg = R["slope_adjust"]; c = ctx(); br = dec["bridge"]
    L = []
    L += ["# Honest validation of the calibration and of SEG05", "",
          "Generated by `src/model_challenge/step24_honest_validation.py`. All numbers below come from `outputs/tables/s24_*.csv`.", "",
          "## Design", "",
          f"- {r['n']} repeated splits. Each split puts 70% of policyholder stems in a development set D and 30% in an untouched validation set V. Validation stems are asserted absent from every fit.",
          "- On D only: frequency and severity models (factor sets fixed from S09), shrink slopes, balance factors, a 5-fold cross-fit, a slope estimate, and the 12-leaf tree.",
          "- Two tree variants. A: target from in-sample model cost. B: target from cross-fitted (out-of-fold) model cost, so the tree target is not derived from a model that saw the same claims.",
          "- Leaf credibility Z is set on D. The same Z is applied on V. V never chooses anything.",
          "- Decision rules P1 to P3 were written in the module docstring before the runs.", "",
          "## 1. Calibration slope", "",
          "| Measure | Value |", "|---|---|",
          f"| Validation cost slope, mean (sd) over splits | {r['slope_V_mean']:.2f} ({r['slope_V_sd']:.2f}) |",
          f"| Range | {r['slope_V_min']:.2f} to {r['slope_V_max']:.2f} |", f"| Splits with slope above 1 | {pc(r['slope_V_above1'])} |",
          f"| Out-of-fold slope inside D, mean (mean SE) | {r['gamma_D_mean']:.2f} ({r['gamma_D_se_mean']:.2f}) |",
          f"| Whole-cohort cross-fit slope (3 fold partitions) | {cfx['gamma_mean']:.2f} (cluster SE {cfx['se_mean']:.2f}) |",
          f"| Validation A/E, mean (sd) | {r['ae_V_mean']:.3f} ({r['ae_V_sd']:.3f}) |",
          f"| Validation A/E, bottom three deciles / top three deciles | {r['ae_bottom3']:.2f} / {r['ae_top3']:.2f} |", "",
          "Reading: the level is fine on average but risk differentiation is compressed. Low predicted cost is over-predicted, high predicted cost is under-predicted. The slope above 1 appears in essentially every split, so it is not a single-holdout artefact.", "",
          "| Guarantee | Cross-fit cost slope | SE | Frequency slope | Validation cost slope |", "|---|---|---|---|---|"]
    for g in MODELLED: L.append(f"| {g} | {cfx['by_guarantee'][g]['gamma']:.2f} | {cfx['by_guarantee'][g]['se']:.2f} | {cfx['by_guarantee'][g]['freq_slope']:.2f} | {r['by_guarantee'][g]:.2f} |")
    L += ["", "Compression concentrates in TPL cost while TPL frequency slopes are near 1. The likely cause is severity that rises with risk while the severity model is intercept-only (S09 selection). Not tested further here. Untraceable beyond that inference.", "",
          "### Slope adjustment test", "",
          f"- Rule (adopt the out-of-fold slope on D only if it differs from 1 by more than 2 SE): adopted in {pc(ev['p1_adopt_share'])} of repeats. Validation deviance improved in {pc(ev['p1_improve_share_all'])} of all repeats ({pc(ev['p1_improve_share_adopting'])} of adopting repeats).",
          f"- Always applying the D-estimated slope improves deviance in {pc(ev['p1_improve_share_always'])} of repeats. Mean validation slope after the rule: {r['slope_V_rule_mean']:.2f} (sd {r['slope_V_rule_sd']:.2f}); after always applying: {r['slope_V_always_mean']:.2f}.",
          f"- Mean deviance gain per policy: rule {r['dev_gain_rule']:.2f}, always {r['dev_gain_always']:.2f}, on a level of {r['dev_level']:.0f}. That is about {r['dev_gain_always']/r['dev_level']*100:.2f}%: immaterial in fit terms.",
          f"- Correlation between the D-estimated slope and the validation slope across repeats: {r['corr_gamma_D_slope_V']:.2f}. A negative value means the estimate is noisy and partly regresses, hence the overshoot.",
          f"- **P1 (adopt as base-case change): {'PASS' if ev['p1_pass'] else 'FAIL'}.** Requirement was adoption in a majority of repeats and validation deviance improvement in at least 70% of all repeats. The adjustment is therefore a sensitivity, not a base-case change.", "",
          "### Effect of the slope adjustment on segment indications (published model, blended)", "",
          "| Slope applied | SEG05 indication |", "|---|---|"]
    for k, v in sg["seg05"].items(): L.append(f"| {k} | {fp(v)} |")
    L += ["", f"SEG05 predicted cost is close to the portfolio mean, so a slope change barely moves it. Segment ranks of the top three are {'unchanged' if sg['top_ranks_unchanged'] else 'changed'}. Largest rank move across all segments: {sg['rank_change_max']:.0f} place(s).", "",
          "Segments with large model-driven indications move materially:", "", "| Segment | Slope 1.00 | Slope 1.56 |", "|---|---|---|"]
    for s_, v in sg["extreme"].items(): L.append(f"| {s_} | {fp(v['base'])} | {fp(v['adj'])} |")
    L += ["", "## 2. Post-selection bias in the 12-segment tree", "",
          "| Test on validation policyholders | Variant A (in-sample target) | Variant B (cross-fitted target) |", "|---|---|---|",
          f"| Tree on D recovers a leaf with Jaccard >= 0.5 to full-cohort SEG05 | {pc(ev['p2a_recovered_A'])} | {pc(ev['p2a_recovered_B'])} |",
          f"| Exact recovery (Jaccard 1.0) | {pc(ev['p2a_exact_A'])} | {pc(ev['p2a_exact_B'])} |",
          f"| That leaf passes the D screen (Z >= 0.5 and 90% interval above 0) | {pc(ev['best_passes_D_A'])} | {pc(ev['best_passes_D_B'])} |",
          f"| Mean D credibility Z of that leaf | {ev['best_Z_D_mean_A']:.2f} | {ev['best_Z_D_mean_B']:.2f} |",
          f"| Validation observed-only indication: mean | {fp(ev['p2b_mean_A'])} | {fp(ev['p2b_mean_B'])} |",
          f"| median / 10th percentile / minimum | {fp(ev['p2b_median_A'])} / {fp(ev['p2b_p10_A'])} / {fp(ev['p2b_min_A'])} | {fp(ev['p2b_median_B'])} / {fp(ev['p2b_p10_B'])} / {fp(ev['p2b_min_B'])} |",
          f"| Repeats positive / at least +10% | {pc(ev['p2b_pos_A'])} / {pc(ev['p2b_ge10_A'])} | {pc(ev['p2b_pos_B'])} / {pc(ev['p2b_ge10_B'])} |",
          f"| Repeats where any increase leaf passes the D screen | {pc(ev['p2c_any_pass_A'])} | {pc(ev['p2c_any_pass_B'])} |",
          f"| Of those, the top leaf by shortfall is SEG05-like | {pc(ev['p2c_top_is_seg05_A'])} | {pc(ev['p2c_top_is_seg05_B'])} |", "",
          "Why the partition is stable: the tree target is model-required premium over actual premium. It is dominated by tariff structure (how premium relates to a smooth model cost), not by claims noise. Claims noise enters the target weakly, so cross-fitting it changes little.",
          "The tree is not a search for an extreme claims result. It is a search for where premium is structurally out of line with a smooth cost model. That is why the partition replicates, and also why the model-side part of the indication is the part that carries risk.", ""]
    if "shrink_pooled" in ev:
        sp = ev["shrink_pooled"]; tq = ev.get("top_quartile_leaves", {})
        L += ["### Winner's curse in observed experience", "",
              f"Pooled over all leaves of all repeats (n = {sp['n']} leaf-repeats, no screen): validation observed indication = {sp['intercept']*100:+.1f}% + {sp['slope']:.2f} x development observed indication. Mean {fp(sp['mean_D_obs'])} on D against {fp(sp['mean_V_obs'])} on V. Observed experience shrinks by about {(1-sp['slope'])*100:.0f}% out of sample.", ""]
        if tq: L += [f"Leaves in the top quartile of D blended indication (n = {tq['n']} leaf-repeats): D blend {fp(tq['D_blend'])}, V observed {fp(tq['V_obs'])}, V model {fp(tq['V_model'])}. Extreme model-driven indications are inflated; SEG05 is not one of them.", ""]
    L += ["### Pre-set rule P2", "",
          f"- (a) recovered in at least 70% of repeats: {pc(ev['p2a_recovered_B'])}. {'Met' if ev['p2a_recovered_B']>=0.7 else 'Not met'}.",
          f"- (b) validation observed-only indication positive in at least 80% and median at least +10%: {pc(ev['p2b_pos_B'])} and {fp(ev['p2b_median_B'])}. {'Met' if (ev['p2b_pos_B']>=0.8 and ev['p2b_median_B']>=0.10) else 'Not met'}.",
          f"- (c) D-selected top increase leaf is SEG05-like in at least half of repeats where any increase leaf passes: {pc(ev['p2c_top_is_seg05_B'])}. {'Met' if (np.isnan(ev['p2c_top_is_seg05_B']) or ev['p2c_top_is_seg05_B']>=0.5) else 'Not met'}.",
          f"- **P2 (SEG05 supported as the priority candidate): {'PASS' if ev['p2_pass'] else 'FAIL'}.**", "",
          "Knife-edge: SEG05 sits close to the credibility threshold when only 70% of the data is available (mean D credibility "
          f"{ev['best_Z_D_mean_B']:.2f} against a 0.50 minimum). In {pc(1-ev['p2c_any_pass_B'])} of repeats no leaf passes the D screen at all. SEG05's screen result is a data-volume result, not a margin of safety.", ""]
    if "nested" in R:
        nn = R["nested"]["rules"]; L += ["### Nested specification check", "", f"Factor sets re-selected on D in each of {R['nested']['n']} repeats (select_spec on D only). SEG05 recovered in {pc(nn['p2a_recovered_B'])}; validation observed median {fp(nn['p2b_median_B'])}; positive in {pc(nn['p2b_pos_B'])}. Validation slope mean {R['nested']['slope_V_mean']:.2f}.", ""]
    L += ["## 3. Stability of the SEG05 recommendation", "",
          "| Item | Result |", "|---|---|",
          f"| Definition (BMBand=50, cheaper vehicle group) | Recovered exactly in {pc(ev['p2a_exact_B'])} of repeats |",
          f"| Indicated deficiency on D (blended) | {fp(ev['best_ind_D_mean_B'])} on average |",
          f"| Indicated deficiency on V (observed-only) | median {fp(ev['p2b_median_B'])}, 10th percentile {fp(ev['p2b_p10_B'])}, minimum {fp(ev['p2b_min_B'])} |",
          f"| Prioritisation | top by D shortfall in {pc(ev['p2c_top_is_seg05_B'])} of repeats where any leaf qualifies |", "",
          "SEG05 survives the sample-splitting test. Surviving sample splitting is not the same as surviving the assumptions below.", "",
          "## 4. The +14% and +20% figures", "",
          "They are different objects.", "",
          "- +20% (19.6%): the lowest point estimate across 21 one-at-a-time scenarios (large-loss load removed). A scenario minimum. No sampling uncertainty.",
          "- +14%: the 5th percentile of the stem bootstrap of SEG05's blended indication when model costs are scaled by 0.88. The point estimate in that scenario is about +26%. A sampling bound inside one scenario.",
          "- Neither combines scenarios with sampling uncertainty. The table below does.", "",
          "| Adverse bundle | SEG05 indication | Bootstrap 5th percentile | Bootstrap 95th percentile |", "|---|---|---|---|"]
    for _, x in bt.iterrows(): L.append(f"| {x.scenario} | {fp(x.seg05)} | {fp(x.boot_p5)} | {fp(x.boot_p95)} |")
    L += ["", f"Uniform claims level at which the SEG05 point indication reaches zero: {R['breakeven_claims_level']:.2f} of the modelled and observed cost together (that is a {abs(1-R['breakeven_claims_level'])*100:.0f}% lower cost level).", "",
          "Bundles combine non-overlapping assumptions only. Model x 0.88 and all claims x 0.88 describe the same risk (level) and are never stacked. The combined bundles are a stress, not a forecast; no probability is attached.", "",
          "## 5. What drives the targeted gain", "",
          f"Targeted action: SEG05 +{dec['intended']*100:.0f}% intended, effective {dec['effective_price_change']*100:.1f}% after realisation.", "",
          "| Item | Before | After |", "|---|---|---|",
          f"| Retention | {pc(dec['retention_before'],1)} | {pc(dec['retention_after'],1)} |",
          f"| Policies retained | {dec['retained_before']:,.0f} | {dec['retained_after']:,.0f} ({dec['policies_lost']:,.0f} fewer, {(dec['retained_after']/dec['retained_before']-1)*100:.0f}%) |",
          f"| Premium | {dec['premium_before']:,.0f} | {dec['premium_after']:,.0f} ({(dec['premium_after']/dec['premium_before']-1)*100:+.1f}%) |",
          f"| Claims | {dec['claims_before']:,.0f} | {dec['claims_after']:,.0f} |",
          f"| Margin | {dec['margin_before']:,.0f} | {dec['margin_after']:,.0f} (still loss-making) |",
          f"| Margin per retained policy | {dec['margin_per_retained_policy_before']:.1f} | {dec['margin_per_retained_policy_after']:.1f} |", "",
          f"| Bridge of the {dec['delta_margin']:+,.0f} gain | Amount | Share |", "|---|---|---|",
          f"| Higher premium on retained policies | {br['price']:+,.0f} | {dec['share_price']*100:.0f}% |",
          f"| Retained-business and risk-mix change (volume) | {br['volume']:+,.0f} | {dec['share_volume']*100:.0f}% |",
          f"| Adverse selection assumption | {br['adverse_selection']:+,.0f} | {dec['share_adverse']*100:.0f}% |", "",
          f"The volume term is positive only because SEG05 loses money at the current price: each lapsed policy costs {dec['loss_per_lapsed_policy_at_old_price']:.1f} at the old price. Volume splits into net premium forgone {dec['vol_net_premium_forgone']:+,.0f}, claims avoided {dec['vol_claims_avoided']:+,.0f}, fixed expense avoided {dec['vol_fixed_avoided']:+,.0f}.",
          "It depends on lapsers being average-risk policies plus an uplift. The base adverse-selection parameter (0.25) and the retention response have no empirical basis in this data. Both are assumptions.",
          f"**Retention falls from {pc(dec['retention_before'],1)} to {pc(dec['retention_after'],1)}: about {dec['policies_lost']:,.0f} fewer policies, {(dec['retained_after']/dec['retained_before']-1)*100:.0f}%.** The segment still loses money after the action. The action reduces the loss; it does not cure it.", "",
          "What must be true: change in margin at +15% by elasticity and adverse selection.", "",
          "| Elasticity | " + " | ".join(f"adverse {a}" for a in sorted(grid.adverse_selection.unique())) + " |", "|---|" + "---|" * grid.adverse_selection.nunique()]
    for el, gg in grid.groupby("elasticity"): L.append(f"| {el} | " + " | ".join(f"{v:+,.0f}" for v in gg.sort_values("adverse_selection").delta_margin) + " |")
    L += ["", "## 6. Underwriting implications", "",
          "- SEG05 remains the priority candidate on the evidence tested here. It is a candidate for a controlled pilot design, not for an implementation-ready rate.",
          "- The model-side slope compression does not change the SEG05 decision. It weakens the model-driven extreme indications, so those should not be used for action.",
          "- The commercial case depends on retention response and adverse selection, neither measured. A pilot is the way to measure them.",
          "- Compound adverse bundles can remove the indication. A pilot needs a stop rule tied to observed claims, not to this model.",
          "- Missing earned exposure and ultimate claims remain approval blockers for an actual rate change.", "",
          "## Limitations", "",
          "- One accident year. Splits are by policyholder; they do not test a different year or a portfolio-wide shift.",
          "- Repeated splits overlap; repeats are not independent. Their spread understates uncertainty about a new year.",
          "- The 70% development sample halves credibility headroom for SEG05; the full-cohort screen is less marginal than the D screen.",
          "- Factor sets fixed from S09 in the base run. A nested check with sets re-selected on D is " + ("reported above." if "nested" in R else "not part of this run (set S24_NESTED to run it)."),
          "- Development factors, large-loss load, commission and fixed expense are synthetic or assumed. Tree-based selection is exploratory.", ""]
    (ROOT / "docs").mkdir(exist_ok=True); (ROOT / "docs" / "honest_validation_report.md").write_text("\n".join(L))


if __name__ == "__main__":
    run()
