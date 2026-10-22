import hashlib
import pandas as pd
from pathlib import Path


def test_raw_hashes_match(root):
    for line in (root / "data/raw/SHA256SUMS").read_text().splitlines():
        h, name = line.split()
        assert hashlib.sha256((root / "data/raw" / name.lstrip("*")).read_bytes()).hexdigest() == h


def test_counts_and_reconciliation(results):
    s2, s4 = results["S02"], results["S04"]
    assert s2["records"] == {"prem": 51949, "freq": 64234, "sev": 9246}
    assert s4["claims_freq"] == s4["claims_sev"] == 9246
    assert s4["claim_cell_mismatches"] == 0


def test_cohorts_partition_frequency_file(results):
    c = results["S04"]["cohorts"]
    assert sum(v["policy_years"] for k, v in c.items() if k != "TOTAL") == c["TOTAL"]["policy_years"] == 64234


def test_join_cardinality_and_no_premium_duplication(root):
    a = pd.read_parquet(root / "data/processed/analysis_2003.parquet")
    assert a.IDpol.is_unique and (a.Year == 2003).all()
    assert len(a) == 32111 and a.has_prem.all()


def test_scored_aligns_with_analysis(root):
    a = pd.read_parquet(root / "data/processed/analysis_2003.parquet"); s = pd.read_parquet(root / "data/processed/scored_2003.parquet")
    assert (a.IDpol.values == s.IDpol.values).all() and (s.cost_total_with_LL > 0).all()


def test_no_stem_leakage(results, root):
    a = pd.read_parquet(root / "data/processed/analysis_2003.parquet")
    sp = results["S09"]["split"]
    assert sp["train_stems"] + sp["test_stems"] == a.stem.nunique()
    assert sp["train_policies"] + sp["test_policies"] == len(a)


def test_units_and_ranges(results):
    p = results["S05"]["portfolio_2003"]
    assert 0 < p["paid_to_premium"] < p["paid_to_premium_claims_basis"] < 1
    assert p["premium_claims_basis"] < p["premium_total"]
    assert p["capped_paid"] <= p["observed_paid"]


def test_all_validation_checks_passed(root):
    d = pd.read_csv(root / "outputs/tables/validation_checks.csv")
    assert len(d) > 100 and d.passed.all(), d[~d.passed]
