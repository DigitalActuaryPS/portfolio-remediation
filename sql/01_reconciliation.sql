-- Claims reconcile between the frequency and severity files (expected: zero mismatches).
-- Tables are loaded by tests/test_sql.py as prem, freq, sev (raw CSV columns).
WITH sev_g AS (
  SELECT IDpol, CAST(SUBSTR(OccurDate, 1, 4) AS INTEGER) AS Year, Guarantee, COUNT(*) AS n, SUM(Payment) AS paid FROM sev GROUP BY IDpol, CAST(SUBSTR(OccurDate, 1, 4) AS INTEGER), Guarantee
), freq_g AS (
  SELECT IDpol, Year, 'Damage' AS Guarantee, Damage AS n FROM freq WHERE Damage > 0
  UNION ALL SELECT IDpol, Year, 'Fire', Fire FROM freq WHERE Fire > 0
  UNION ALL SELECT IDpol, Year, 'Other', Other FROM freq WHERE Other > 0
  UNION ALL SELECT IDpol, Year, 'Theft', Theft FROM freq WHERE Theft > 0
  UNION ALL SELECT IDpol, Year, 'TPL', TPL FROM freq WHERE TPL > 0
  UNION ALL SELECT IDpol, Year, 'Windscreen', Windscreen FROM freq WHERE Windscreen > 0
)
SELECT COUNT(*) AS mismatched_cells
FROM freq_g f LEFT JOIN sev_g s ON f.IDpol = s.IDpol AND f.Year = s.Year AND f.Guarantee = s.Guarantee
WHERE s.n IS NULL OR s.n <> f.n;
