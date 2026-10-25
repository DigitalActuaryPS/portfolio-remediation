import sqlite3
import pandas as pd


def _db(root):
    con = sqlite3.connect(":memory:")
    for n, f in (("prem", "fremotor1prem0304a.csv"), ("freq", "fremotor1freq0304a.csv"), ("sev", "fremotor1sev0304a.csv")):
        pd.read_csv(root / "data/raw" / f, dtype={"IDpol": str}).to_sql(n, con, index=False)
    return con


def test_sql_reconciliation_zero_mismatches(root):
    con = _db(root); assert con.execute((root / "sql/01_reconciliation.sql").read_text()).fetchone()[0] == 0


def test_sql_channel_premium_matches_python(root):
    con = _db(root); sql = pd.read_sql((root / "sql/02_portfolio_2003.sql").read_text(), con)
    a = pd.read_parquet(root / "data/processed/analysis_2003.parquet")
    assert abs(sql.premium.sum() - 13546766.4) < 1            # all 2003 premium rows incl. exceptions (S02)
    assert abs(a.PremTot.sum() - sql.premium.sum()) < 2600   # validated cohort excludes 6 duplicate-key and 3 no-premium rows
