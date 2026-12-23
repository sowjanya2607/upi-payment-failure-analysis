-- Tables: npci = npci_clean_fy25_26.csv, rbi = rbi_group_clean_fy25_26.csv (SQLite 3.25+ / PostgreSQL)

-- Q1. Top 25 banks by volume, ranked on technical declines and failed reversals
WITH bank AS (
  SELECT Bank_Name, SUM(Total_Volume_Mn) AS vol,
         SUM(TD_Pct*Total_Volume_Mn)/SUM(Total_Volume_Mn) AS td,
         SUM(BD_Pct*Total_Volume_Mn)/SUM(Total_Volume_Mn) AS bd,
         SUM(Debit_Reversal_Failure_Pct*Debit_Reversal_Count_Mn)/SUM(Debit_Reversal_Count_Mn) AS rev_fail
  FROM npci GROUP BY Bank_Name),
top25 AS (SELECT *, ROW_NUMBER() OVER (ORDER BY vol DESC) AS vol_rank FROM bank)
SELECT *, RANK() OVER (ORDER BY td DESC) AS td_rank, RANK() OVER (ORDER BY rev_fail DESC) AS rev_fail_rank
FROM top25 WHERE vol_rank <= 25 ORDER BY vol_rank;

-- Q2. Peer tier comparison
WITH t AS (
  SELECT Tier, SUM(Total_Volume_Mn) AS vol, SUM(TD_Pct*Total_Volume_Mn) AS td_w,
         SUM(Debit_Reversal_Count_Mn) AS rc, SUM(Debit_Reversal_Failure_Pct*Debit_Reversal_Count_Mn) AS rf_w
  FROM npci GROUP BY Tier)
SELECT Tier, vol, td_w/vol AS td_pct, rf_w/rc AS rev_fail_pct,
       100.0*vol/SUM(vol) OVER () AS volume_share_pct
FROM t ORDER BY vol DESC;

-- Q3. Monthly trend and festival flag
WITH m AS (
  SELECT Month, SUM(TD_Pct*Total_Volume_Mn)/SUM(Total_Volume_Mn) AS td,
         SUM(Debit_Reversal_Failure_Pct*Debit_Reversal_Count_Mn)/SUM(Debit_Reversal_Count_Mn) AS rev_fail
  FROM npci GROUP BY Month)
SELECT Month, CASE WHEN SUBSTR(CAST(Month AS TEXT),6,2) IN ('10','11','12') THEN 'Festival' ELSE 'Other' END AS season,
       td, td - LAG(td) OVER (ORDER BY Month) AS td_mom_change,
       rev_fail, AVG(rev_fail) OVER (ORDER BY Month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) AS rev_fail_3m
FROM m ORDER BY Month;

-- Q4. NPCI group metrics joined to RBI complaints
WITH g AS (
  SELECT Entity_Group, SUM(Total_Volume_Mn) AS vol,
         SUM(TD_Pct*Total_Volume_Mn)/SUM(Total_Volume_Mn) AS td,
         SUM(Debit_Reversal_Failure_Pct*Debit_Reversal_Count_Mn)/SUM(Debit_Reversal_Count_Mn) AS rev_fail
  FROM npci GROUP BY Entity_Group)
SELECT g.*, r.Mobile_Electronic_Banking AS complaints,
       r.Mobile_Electronic_Banking/(g.vol/1000.0) AS complaints_per_bn,
       RANK() OVER (ORDER BY g.td DESC) AS td_rank,
       RANK() OVER (ORDER BY r.Mobile_Electronic_Banking/(g.vol/1000.0) DESC) AS complaint_rank
FROM g JOIN rbi r ON r.Entity_Type = g.Entity_Group ORDER BY td_rank;

-- Q5. Tier 2: each bank's unreversed debits and share of the tier
WITH b AS (
  SELECT Bank_Name, SUM(Debit_Reversal_Count_Mn*Debit_Reversal_Failure_Pct/100.0) AS unreversed_mn
  FROM npci WHERE Tier='Tier 2' GROUP BY Bank_Name)
SELECT Bank_Name, unreversed_mn, 100.0*unreversed_mn/SUM(unreversed_mn) OVER () AS share_pct,
       SUM(unreversed_mn) OVER (ORDER BY unreversed_mn DESC) AS running_mn,
       DENSE_RANK() OVER (ORDER BY unreversed_mn DESC) AS rnk
FROM b ORDER BY rnk;
