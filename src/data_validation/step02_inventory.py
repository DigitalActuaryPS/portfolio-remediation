"""STEP 2: source inventory, data dictionary, hashes, grain. Nothing is transformed here."""
import json
import pandas as pd, numpy as np
from src.common import *

STEP = "S02"
DESC = {  # wording follows the official CASdatasets page for fremotor1 (dutangc.github.io/CASdatasets/reference/fremotorclaim.html)
 "IDpol": ("Policy ID, used to link premium, frequency and severity", "identifier"),
 "Year": ("Premium and frequency: underwriting year. Premium table: numeric year", "key"),
 "DrivAge": ("Driver age in years (minimum 18)", "rating factor"),
 "DrivGender": ("Driver gender", "rating factor"),
 "MaritalStatus": ("Marital status. Not recorded for a large share of records", "rating factor"),
 "BonusMalus": ("Bonus-malus score, 50 to 350. Below 100 is a bonus, above 100 a malus", "rating factor"),
 "LicenceNb": ("Number of licences, at least one", "rating factor"),
 "PayFreq": ("Premium payment frequency", "rating factor"),
 "JobCode": ("Occupation. Not recorded for a large share of records", "rating factor"),
 "VehAge": ("Vehicle age in years", "rating factor"),
 "VehClass": ("Vehicle class, ordered from cheapest to most expensive", "rating factor"),
 "VehPower": ("Vehicle power, P2 least powerful upward", "rating factor"),
 "VehGas": ("Fuel type", "rating factor"),
 "VehUsage": ("Vehicle usage", "rating factor"),
 "Garage": ("Garaging / parking type", "rating factor"),
 "Area": ("Area code, category with no further documentation", "rating factor"),
 "Region": ("Region", "rating factor"),
 "Channel": ("Distribution channel code, unknown category (A, B, L)", "rating factor"),
 "Marketing": ("Marketing code, unknown category (M1 to M4)", "rating factor"),
 "PremWindscreen": ("Annual-basis premium for windscreen guarantee", "premium"),
 "PremDamAll": ("Annual-basis premium for damage all-accident guarantee", "premium"),
 "PremFire": ("Annual-basis premium for fire guarantee", "premium"),
 "PremAcc1": ("Annual-basis premium for type-1 accident guarantee", "premium"),
 "PremAcc2": ("Annual-basis premium for type-2 accident guarantee", "premium"),
 "PremLegal": ("Annual-basis premium for legal protection guarantee", "premium"),
 "PremTPLM": ("Annual-basis premium for mandatory third-party liability", "premium"),
 "PremTPLV": ("Annual-basis premium for voluntary third-party liability", "premium"),
 "PremServ": ("Annual-basis premium for service guarantee", "premium"),
 "PremTheft": ("Annual-basis premium for theft guarantee", "premium"),
 "PremTot": ("Total annual-basis premium. Currency not stated in source", "premium"),
 "Damage": ("Claim number for the damage guarantee", "claim count"),
 "Fire": ("Claim number for the fire guarantee", "claim count"),
 "Other": ("Claim number for the other guarantee", "claim count"),
 "Theft": ("Claim number for the theft guarantee", "claim count"),
 "TPL": ("Claim number for the third-party liability guarantee", "claim count"),
 "Windscreen": ("Claim number for the windscreen guarantee", "claim count"),
 "OccurDate": ("Claim occurrence date", "claim date"),
 "Payment": ("Amount paid on the claim. Currency and valuation date not stated in source", "claim amount"),
 "IDclaim": ("Claim ID. Not unique in this file (see data-quality report)", "identifier"),
 "Guarantee": ("Guarantee the claim was paid under", "claim attribute"),
}


def run():
    ck = Checks(STEP)
    p, f, s = load_raw()
    data = {"prem": p, "freq": f, "sev": s}

    # hashes and lineage
    lineage = {}
    for k, fn in CFG["files"].items():
        path = RAW / fn
        lineage[fn] = {"sha256": sha256(path), "bytes": path.stat().st_size, "rows": len(data[k]), "cols": data[k].shape[1],
                       "source": "CASdatasets (dutangc), fremotor1 version a, supplied by the user as CSV"}
    (REP / "data_lineage.json").write_text(json.dumps(lineage, indent=2))
    (RAW / "SHA256SUMS").write_text("\n".join(f"{v['sha256']}  {k}" for k, v in lineage.items()) + "\n")

    # grain
    grain = {
        "prem": {"expected_key": "IDpol+Year", "rows": len(p), "unique_keys": int(len(p.drop_duplicates(["IDpol", "Year"]))),
                 "duplicate_key_rows": int(p.duplicated(["IDpol", "Year"], keep=False).sum())},
        "freq": {"expected_key": "IDpol+Year", "rows": len(f), "unique_keys": int(len(f.drop_duplicates(["IDpol", "Year"]))),
                 "duplicate_key_rows": int(f.duplicated(["IDpol", "Year"], keep=False).sum())},
        "sev": {"expected_key": "claim row (IDclaim is not unique)", "rows": len(s), "unique_keys": int(s.IDclaim.nunique()),
                "duplicate_key_rows": int(s.IDclaim.duplicated(keep=False).sum())},
    }
    ck.add("prem row count 51,949 reproduced", len(p) == 51949, str(len(p)))
    ck.add("freq row count 64,234 reproduced", len(f) == 64234, str(len(f)))
    ck.add("sev row count 9,246 reproduced", len(s) == 9246, str(len(s)))
    ck.add("IDpol read as string in all tables", all(d.IDpol.dtype.kind in "OTU" or str(d.IDpol.dtype) == "str" for d in data.values()))

    # records by year
    s["OccurYear"] = pd.to_datetime(s.OccurDate, errors="coerce").dt.year
    by_year = pd.concat({"prem": p.groupby("Year").size(), "freq": f.groupby("Year").size(),
                         "sev_by_occurrence_year": s.groupby("OccurYear").size()}, axis=1)
    by_year.to_csv(TAB / "s02_records_by_year.csv")

    # column profile
    rows = []
    for name, d in data.items():
        for c in d.columns:
            if c == "OccurYear":
                continue
            col = d[c]
            r = dict(dataset=name, column=c, dtype=str(col.dtype), n=len(col), n_missing=int(col.isna().sum()),
                     pct_missing=round(float(col.isna().mean()) * 100, 2), n_unique=int(col.nunique(dropna=True)),
                     description=DESC.get(c, ("", ""))[0], role=DESC.get(c, ("", ""))[1])
            if pd.api.types.is_numeric_dtype(col):
                r.update(min=float(col.min()), p50=float(col.median()), mean=round(float(col.mean()), 4), max=float(col.max()),
                         n_zero=int((col == 0).sum()), n_negative=int((col < 0).sum()), total=round(float(col.sum()), 2))
            else:
                top = col.value_counts(dropna=False).head(6)
                r["top_values"] = "; ".join(f"{k}={v}" for k, v in top.items())
            rows.append(r)
    prof = pd.DataFrame(rows)
    prof.to_csv(TAB / "s02_column_profile.csv", index=False)
    prof.to_csv(ROOT / "data/data_dictionary/data_dictionary.csv", index=False)

    # inventory summary
    inv = pd.DataFrame([
        dict(dataset="prem", records=len(p), columns=p.shape[1], unique_IDpol=p.IDpol.nunique(), unique_stems=stem(p.IDpol).nunique(),
             total_premium=round(p.PremTot.sum(), 1), total_claims=np.nan, total_payment=np.nan),
        dict(dataset="freq", records=len(f), columns=f.shape[1], unique_IDpol=f.IDpol.nunique(), unique_stems=stem(f.IDpol).nunique(),
             total_premium=np.nan, total_claims=float(f[G].sum().sum()), total_payment=np.nan),
        dict(dataset="sev", records=len(s), columns=5, unique_IDpol=s.IDpol.nunique(), unique_stems=stem(s.IDpol).nunique(),
             total_premium=np.nan, total_claims=len(s), total_payment=float(s.Payment.sum())),
    ])
    inv.to_csv(TAB / "s02_inventory.csv", index=False)
    prem_year = p.groupby("Year").PremTot.agg(["count", "sum"]).round(1)
    prem_year.to_csv(TAB / "s02_premium_by_year.csv")
    ck.add("PremTot 2003 total equals official page example (13,546,766)", abs(prem_year.loc[2003, "sum"] - 13546766) < 1, str(prem_year.loc[2003, "sum"]))
    ck.add("PremTot 2004 total equals official page example (8,723,132)", abs(prem_year.loc[2004, "sum"] - 8723132) < 1, str(prem_year.loc[2004, "sum"]))
    ck.add("freq and sev claim totals equal", float(f[G].sum().sum()) == len(s))
    ck.add("no negative premium, claim count or payment", bool((p[COMP + ["PremTot"]].min() >= 0).all() and (f[G].min() >= 0).all() and (s.Payment >= 0).all()))

    # data dictionary markdown
    md = ["# Data dictionary", "", "Source: CASdatasets (Dutang et al.), `fremotor1`, version a. Descriptions follow the official page. "
          "Currency, valuation date and exposure are not stated by the source.", "",
          "## Grain", "", md_table(pd.DataFrame(grain).T.reset_index().rename(columns={"index": "table"}), ",.0f"), ""]
    for name in ["prem", "freq", "sev"]:
        md += [f"## {name}", "", md_table(prof[prof.dataset == name][["column", "dtype", "role", "description", "pct_missing", "n_unique"]], ",.2f"), ""]
    (ROOT / "data/data_dictionary/data_dictionary.md").write_text("\n".join(md))

    save_result("S02", dict(grain=grain, lineage=lineage, premium_by_year=prem_year.reset_index().to_dict("records"),
                            records=dict(prem=len(p), freq=len(f), sev=len(s)), unique_idpol=int(p.IDpol.nunique()),
                            unique_stems=int(stem(p.IDpol).nunique())))
    n = ck.finish()
    log_evidence("S02", "Establish what is in the three source files and fix the grain of each before any join.",
                 "Counted records, keys, years, missingness, types, totals; hashed source files; wrote data dictionary.",
                 "src/data_validation/step02_inventory.py; data/data_dictionary/; data/raw/SHA256SUMS",
                 f"{ck.summary()}; premium totals match the official page example.",
                 f"prem {len(p):,} rows / freq {len(f):,} / sev {len(s):,}; {p.IDpol.nunique():,} policy IDs; premium has {grain['prem']['duplicate_key_rows']} rows sharing a policy-year key; IDclaim is not unique ({grain['sev']['duplicate_key_rows']} rows share an ID).",
                 "Everything downstream rests on these grains. Joins must be on IDpol+Year and claims reconcile on IDpol+Year+guarantee, not IDclaim.",
                 "Currency, valuation date and exposure are not documented by the source.", "Done", "n/a", "S03 data quality")
    print("S02 done", ck.summary())


if __name__ == "__main__":
    run()
