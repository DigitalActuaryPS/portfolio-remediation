-- 2003 premium by channel (all premium, not the claims-testable basis).
SELECT Channel, COUNT(*) AS policies, ROUND(SUM(PremTot), 1) AS premium
FROM prem WHERE Year = 2003 GROUP BY Channel ORDER BY Channel;
