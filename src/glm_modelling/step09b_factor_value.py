"""STEP 9b: which rating factor adds the most predictive value? Held-out Poisson deviance on the same 70/30 policyholder split as S09.
Three views: each factor alone vs the null, the selected model with one factor dropped, and the selected model with each unselected factor added."""
import warnings
import pandas as pd, numpy as np
from src.common import *
from src.analysis_utils import *
from src.glm_modelling.glm_utils import *

warnings.filterwarnings("ignore")
STEP = "S09b"
CAND = ["AgeBand", "BMBand", "VehAgeBand", "VehClassGrp", "VehPowerGrp", "LicenceGrp", "PayFreq", "VehGas", "UsageGrp", "Garage", "AreaGrp", "Region", "Channel"]
ALLCOV = ["cov_DamAll", "cov_Theft", "cov_Fire", "cov_Windscreen", "cov_Acc1", "cov_Acc2", "cov_TPLV"]
LABEL = {"AgeBand": "Driver age", "BMBand": "Bonus-malus", "VehAgeBand": "Vehicle age", "VehClassGrp": "Vehicle class", "VehPowerGrp": "Vehicle power", "LicenceGrp": "Licence", "PayFreq": "Payment frequency",
         "VehGas": "Fuel type", "UsageGrp": "Usage", "Garage": "Garage", "AreaGrp": "Area", "Region": "Region", "Channel": "Channel"}


def run():
    ck = Checks(STEP); R = get_results()
    a3 = pd.read_parquet(PROC / "analysis_2003.parquet"); rng = np.random.default_rng(SEED)
    stems = np.array(sorted(a3.stem.unique())); rng.shuffle(stems)
    tr_stems = set(stems[: int(len(stems) * (1 - CFG["modelling"]["test_share"]))])
    tr, te = a3[a3.stem.isin(tr_stems)].copy(), a3[~a3.stem.isin(tr_stems)].copy()
    y = "PayClaims"; ex = tuple(ALLCOV); sel = list(R["S09"]["total_freq_selected"]["factors"])
    d = lambda fs: poisson_dev(te[y], np.maximum(fit(tr, y, fs, "poisson", ex).predict(te).values, 1e-9)) / len(te)
    null = poisson_dev(te[y], np.full(len(te), tr[y].mean())) / len(te); base = d([]); full_sel = d(sel)
    ck.add("selected-model deviance explained reproduces S09", abs((1 - full_sel / null) * 100 - R["S09"]["total_freq_selected"]["dev_expl"]) < 0.01, f"{(1 - full_sel / null) * 100:.3f}%")
    rows = []
    for f in CAND:
        alone = (base - d([f])) / null * 100
        drop = (d([g for g in sel if g != f]) - full_sel) / null * 100 if f in sel else np.nan
        add = (full_sel - d(sel + [f])) / null * 100 if f not in sel else np.nan
        rows.append(dict(factor=LABEL[f], code=f, in_selected_model=f in sel, gain_alone_pct_points=alone, loss_if_dropped_pct_points=drop, gain_if_added_pct_points=add))
    t = pd.DataFrame(rows).sort_values("gain_alone_pct_points", ascending=False).reset_index(drop=True)
    t.to_csv(TAB / "s09_factor_value.csv", index=False)
    top_alone = t.iloc[0]; top_drop = t.dropna(subset=["loss_if_dropped_pct_points"]).sort_values("loss_if_dropped_pct_points", ascending=False).iloc[0]
    ck.add("bonus-malus is the most valuable single factor", top_alone.code == "BMBand", f"{top_alone.factor} {top_alone.gain_alone_pct_points:.2f}%")
    save_result(STEP, dict(table=t.round(4).to_dict("records"), top_alone=top_alone.factor, top_drop=top_drop.factor, selected_dev_expl=float((1 - full_sel / null) * 100), coverage_only_dev_expl=float((1 - base / null) * 100)))
    log_evidence("S09b", "Identify which rating factor adds the most predictive value.", "Held-out Poisson deviance for each factor alone, drop-one from the selected model and add-one to it, on the S09 split.", "src/glm_modelling/step09b_factor_value.py; outputs/tables/s09_factor_value.csv",
                 f"{ck.summary()}. Most valuable alone: {top_alone.factor} ({top_alone.gain_alone_pct_points:.2f}% deviance explained).", "Ranks factors by predictive value on unseen policyholders.", "Supports where remediation analysis should look first.", "Total deviance explained is small, so all values are small in absolute terms.", "Done", "n/a", "Deck notes")
    ck.finish(); print("S09b done", ck.summary()); print(t.round(3).to_string())


if __name__ == "__main__":
    run()
