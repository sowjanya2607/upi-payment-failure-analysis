# UPI Payment Failure Analysis (FY 2025–26)

**Which banks fail customers most in UPI payments, do technical failures drive RBI complaints, do failures spike in festival months, and what should be fixed first?**

![Power BI dashboard](images/dashboard.png)

## Key findings
| Finding | Evidence |
|---|---|
| Failed debit reversals are a major weak point | 13.26% of reversals unsuccessful (about 119 Mn); technical decline rate 0.34% |
| Regional Rural Banks are the worst group | 45.19% reversal failure |
| Worst single bank | Baroda U.P. Bank: 5.97% technical declines, 56.90% reversal failure (8 months of data) |
| Mid-sized banks lag the largest | Reversal failure: Tier 2 16.94% vs Tier 1 7.36% (by volume alone: top 6 8.0% vs next 19 16.0%) |
| No clear festival spike | Technical declines: Oct–Dec 0.37%, Jan–Mar 0.23% (one year of data) |
| No reliable link to RBI complaints | Only 7 bank groups; correlation changes sign with the groups chosen |

## Recommendation
Fix debit reversals first. **Union Bank of India** is the case study for scale and persistence: an estimated 8.80 Mn unsuccessful reversals that did not fall between the two halves of the year. Its rate (17.65%) is typical for Tier 2. Run a parallel programme for Regional Rural Banks.

## Data
- NPCI UPI ecosystem statistics, remitter banks (top 50), April 2025 to March 2026
- RBI Ombudsman complaint tables, FY 2025–26

## Method
1. Cleaned and merged 12 monthly files with pandas (mixed percentage formats, bank name variants, non-bank entities removed).
2. Weighted technical declines by transaction volume and reversal failures by reversal count.
3. Mapped banks to RBI groups and joined complaint counts.
4. Wrote SQL queries (CTEs, window functions) and built a Power BI dashboard.

## Run it
```
pip install -r requirements.txt
python src/upi_analysis.py data/raw data/processed
```

## Folders
`data/` raw and cleaned files · `src/` Python · `sql/` queries · `powerbi/` dashboard, theme, DAX · `reports/` leadership memo

## Limitations
- RBI data is annual and by bank group; NPCI data is monthly and by bank.
- RBI mobile/electronic banking complaints are not limited to UPI.
- NPCI files cover each month's top 50 banks only.
- A reversal cannot be linked to a particular technical decline, and the files do not show when unsuccessful reversals were settled.

## Author
Sowjanya · B.Tech CSE, VIT-AP

