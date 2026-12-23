"""UPI remitter failures vs RBI Ombudsman complaints, FY 2025-26.
Usage: python upi_analysis.py <input_folder> <output_folder>"""
import pandas as pd, numpy as np, glob, re, sys, os
IN, OUT = (sys.argv[1:] + ['.', '.'])[:2] if len(sys.argv) > 1 else ('.', '.')
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 200)

# ---------- STEP 1: NPCI ----------
COLS = ['Sr_No','Bank_Name','Total_Volume_Mn','Approved_Pct','BD_Pct','TD_Pct',
        'Debit_Reversal_Count_Mn','Debit_Reversal_Success_Pct']
PCT = ['Approved_Pct','BD_Pct','TD_Pct','Debit_Reversal_Success_Pct']

def num(v):
    if v is None or (isinstance(v, float) and np.isnan(v)): return np.nan
    s = str(v).replace(',', '').replace('%', '').strip()
    return np.nan if s in ('', '-') else float(s)

parts = []
for f in glob.glob(os.path.join(IN, '*Remitter*.xlsx')):
    month = pd.to_datetime(re.search(r'(\d{4}-[A-Za-z]{3})', os.path.basename(f)).group(1), format='%Y-%b')
    title = str(pd.read_excel(f, header=None, nrows=1).iloc[0, 0])
    d = pd.read_excel(f, header=1, dtype=object).iloc[:, :8]; d.columns = COLS
    d = d[d.Bank_Name.notna()].copy()
    for c in COLS:
        if c != 'Bank_Name': d[c] = d[c].map(num)
    # decimal files have a max approval <= 1; percent-string files are already 0-100
    decimal = d.Approved_Pct.max() <= 1
    if decimal: d[PCT] = d[PCT] * 100
    d['Month'] = month
    print(f"check {month:%b-%Y}: rows={len(d)} scale={'decimal x100' if decimal else 'percent'} "
          f"title='{title[-9:]}' vol={d.Total_Volume_Mn.sum():,.2f}")
    parts.append(d)
npci = pd.concat(parts).sort_values(['Month','Sr_No']).reset_index(drop=True)
assert npci.Month.nunique() == 12 and len(npci) == 600

# names: collapse case/spacing variants
npci['Raw_Name'] = npci.Bank_Name
key = lambda s: re.sub(r'\s+', ' ', s.replace('\xa0', ' ')).strip().lower()
canon = {}
for n in npci.Bank_Name:          # first (earliest-month) mixed-case spelling wins
    canon.setdefault(key(n), re.sub(r'\s+', ' ', n.replace('\xa0', ' ')).strip())
canon[key('Bandhan Bank limited')] = 'Bandhan Bank Ltd.'
canon[key('CHAITANYA GODAVARI GRAMEENA BANK')] = 'Chaitanya Godavari Grameena Bank'
canon[key('ONE MOBIKWIK SYSTEMS LIMITED')] = 'One MobiKwik Systems Limited'
for n in npci.Bank_Name.unique():
    if 'north east small' in key(n) or key(n).startswith('slice'):
        canon[key(n)] = 'Slice Small Finance Bank (formerly North East SFB)'
npci['Bank_Name'] = npci.Bank_Name.map(lambda n: canon[key(n)])

nonbank = ['Tri O Tech Solutions Private Limited', 'One MobiKwik Systems Limited']
excluded = npci[npci.Bank_Name.isin(nonbank)]
npci = npci[~npci.Bank_Name.isin(nonbank)].copy()
print('check excluded non-bank rows:', excluded.Bank_Name.value_counts().to_dict())

PSB = ['State Bank of India','Bank of Baroda','Bank Of India','Bank of Maharashtra','Canara Bank',
 'Central Bank of India','Indian Bank','Indian Overseas Bank','Punjab and Sind Bank','Punjab National Bank',
 'UCO Bank','Union Bank of India']
PVT = ['HDFC Bank Ltd.','ICICI Bank Ltd.','Axis Bank Ltd.','Kotak Mahindra Bank','Indusind Bank Ltd.','Yes Bank Ltd.',
 'Federal Bank Ltd.','IDFC Bank Ltd.','IDBI Bank Ltd.','RBL Bank Ltd.','Bandhan Bank Ltd.','City Union Bank',
 'Karnataka Bank','Karur Vysya Bank','Tamilnad Mercantile Bank Limited','The Jammu & Kashmir Bank Limited',
 'The South Indian Bank Limited']
def group(n):
    if n in PSB: return 'Public Sector Banks'
    if n in PVT: return 'Private Sector Banks'   # IDBI: RBI classifies it as private sector
    if 'Payments Bank' in n or 'PAYMENTS' in n.upper(): return 'Payments Banks'
    if 'Small Finance' in n: return 'Small Finance Banks'
    if re.search(r'Gram|U\.P\. Bank', n, re.I): return 'Regional Rural Banks'
    if 'Operative' in n or 'operative' in n: return 'Co-operative Banks'
    if n.upper().startswith(('DBS','STANDARD')): return 'Foreign Banks'
    raise ValueError('unmapped ' + n)
npci['Entity_Group'] = npci.Bank_Name.map(group)
print('check banks per group:\n', npci.groupby('Entity_Group').Bank_Name.nunique())
assert not npci.duplicated(['Month','Bank_Name']).any()

zero = (npci.Debit_Reversal_Count_Mn.fillna(0) == 0)
print('check bank rows with zero/blank reversal count:', int(zero.sum()))
npci.loc[zero, 'Debit_Reversal_Success_Pct'] = np.nan
npci['Debit_Reversal_Failure_Pct'] = 100 - npci.Debit_Reversal_Success_Pct
npci['Est_TD_Txns_Mn'] = npci.Total_Volume_Mn * npci.TD_Pct / 100

def agg(g):
    V = g.Total_Volume_Mn.sum()
    r = g.dropna(subset=['Debit_Reversal_Failure_Pct'])
    return pd.Series({'Months': g.Month.nunique(), 'Volume_Mn': V,
      'TD_Pct': (g.TD_Pct*g.Total_Volume_Mn).sum()/V,
      'BD_Pct': (g.BD_Pct*g.Total_Volume_Mn).sum()/V,
      'Reversal_Count_Mn': r.Debit_Reversal_Count_Mn.sum(),
      'Rev_Fail_Pct': (r.Debit_Reversal_Failure_Pct*r.Debit_Reversal_Count_Mn).sum()/r.Debit_Reversal_Count_Mn.sum(),
      'Rev_Fail_Pct_volwtd': (r.Debit_Reversal_Failure_Pct*r.Total_Volume_Mn).sum()/r.Total_Volume_Mn.sum(),
      'Est_TD_Mn': g.Est_TD_Txns_Mn.sum(),
      'Est_Unreversed_Mn': (r.Debit_Reversal_Count_Mn*r.Debit_Reversal_Failure_Pct/100).sum()})
by = lambda df, k: pd.DataFrame({name: agg(g) for name, g in df.groupby(k)}).T.rename_axis(k)

# ---------- STEP 3.1 / 3.2 ----------
bank = by(npci, 'Bank_Name').join(npci.groupby('Bank_Name').Entity_Group.first())
TIER1 = ['State Bank of India','HDFC Bank Ltd.','ICICI Bank Ltd.','Axis Bank Ltd.','Punjab National Bank','Kotak Mahindra Bank']
bank['Tier'] = [ 'Tier 1' if n in TIER1 else
    'Tier 3' if g in ('Payments Banks','Small Finance Banks') else
    'Tier 2' if g in ('Public Sector Banks','Private Sector Banks') else 'Other (RRB/Co-op/Foreign)'
    for n, g in zip(bank.index, bank.Entity_Group)]
bank = bank.sort_values('Volume_Mn', ascending=False)
top = bank.head(25).copy()
top['TD_Rank'] = top.TD_Pct.rank(ascending=False).astype(int)
top['RevFail_Rank'] = top.Rev_Fail_Pct.rank(ascending=False).astype(int)
show = ['Tier','Months','Volume_Mn','TD_Pct','BD_Pct','Rev_Fail_Pct','Rev_Fail_Pct_volwtd','Est_TD_Mn','Est_Unreversed_Mn','TD_Rank','RevFail_Rank']
print('\n=== TOP 25 BY VOLUME ===\n', top[show].round(2).to_string())
tier = by(npci.assign(Tier=npci.Bank_Name.map(bank.Tier)), 'Tier')
print('\n=== TIERS ===\n', tier.round(3).to_string())
t2 = bank[(bank.Tier=='Tier 2') & (bank.Months==12)]
print('\n=== TIER 2 (12 months) ===\n', t2[show[2:9]].sort_values('Est_TD_Mn', ascending=False).round(2).to_string())

# ---------- STEP 3.3 ----------
month = by(npci, 'Month')
full = npci.groupby('Bank_Name').Month.nunique(); full = full[full==12].index
panel = by(npci[npci.Bank_Name.isin(full)], 'Month')
month['Panel_TD_Pct'] = panel.TD_Pct; month['Panel_Rev_Fail_Pct'] = panel.Rev_Fail_Pct
print(f'\n=== MONTHLY (panel = {len(full)} banks present all 12 months) ===\n',
      month[['Volume_Mn','TD_Pct','Panel_TD_Pct','Rev_Fail_Pct','Panel_Rev_Fail_Pct','Est_TD_Mn']].round(3).to_string())
for label, ms in [('Oct-Dec', [10,11,12]), ('Sep-Nov (sensitivity)', [9,10,11])]:
    for name, mask in [(label, npci.Month.dt.month.isin(ms)), ('rest', ~npci.Month.dt.month.isin(ms))]:
        a = agg(npci[mask]); print(f'{label:22s} {name:22s} TD={a.TD_Pct:.3f} RevFail={a.Rev_Fail_Pct:.2f}')
print('median of monthly TD: Oct-Dec', round(month[month.index.month.isin([10,11,12])].TD_Pct.median(),3),
      '| rest', round(month[~month.index.month.isin([10,11,12])].TD_Pct.median(),3))

# ---------- STEP 2: RBI ----------
x = os.path.join(IN, 'DATASET-2.xlsx')
if not os.path.exists(x): x = os.path.join(IN, 'rbi_ombudsman_fy25_26.xlsx')
def clean_label(s):
    s = re.sub(r'\^?\{\$\}|\^\{\$\}', '', str(s)).replace('\n', ' ')
    s = s.replace('RuralBanks','Rural Banks').replace('PaymentSystem','Payment System')
    return re.sub(r'\s+', ' ', s).strip()
inum = lambda v: 0 if str(v).strip() in ('-','nan') else int(str(v).replace(',', ''))
t36 = pd.read_excel(x, sheet_name='Table036 (Page 32)', dtype=object)
t36.columns = ['Entity_Type','ATM_Debit_Card','Mobile_Electronic_Banking','Credit_Card','Loans_Advances','Deposit_Accounts',
               'Pension','Remittance_Collection','Para_Banking','Notes_Coins','Other','Grand_Total']
t36['Entity_Type'] = t36.Entity_Type.map(clean_label)
for c in t36.columns[1:]: t36[c] = t36[c].map(inum)
body = t36[t36.Entity_Type!='GRAND TOTAL']; gt = t36[t36.Entity_Type=='GRAND TOTAL'].iloc[0]
assert gt.Grand_Total == 367855 == body.Grand_Total.sum()
print('\ncheck Table036 GRAND TOTAL = 367,855: PASS')
print('check column totals mismatches:', {c:(int(body[c].sum()), int(gt[c])) for c in t36.columns[1:] if body[c].sum()!=gt[c]})
rs = body.iloc[:,1:11].sum(axis=1) - body.Grand_Total
print('check row total mismatches:', dict(zip(body.Entity_Type[rs!=0], rs[rs!=0])))

def split(sheet, years_cols):
    d = pd.read_excel(x, sheet_name=sheet, header=0, dtype=object)
    lab, sec, out = None, 'All', []
    for _, r in d.iterrows():
        a = r.iloc[0]; vals = [r.iloc[i] for i in years_cols]
        if pd.isna(a) and isinstance(r.iloc[2], str) and r.iloc[2].startswith('Complaints'): sec = r.iloc[2]; continue
        if isinstance(a, str) and a.startswith('Complaints against'): sec = a; continue
        if pd.notna(a): lab, kind = clean_label(a).rstrip('*'), 'count'
        else: kind = 'share'
        v = [(float(str(q).replace(',','').rstrip('%'))/100 if str(q).endswith('%') else float(str(q).replace(',',''))) for q in vals]
        out.append([sec, lab, kind] + v)
    o = pd.DataFrame(out, columns=['Section','Label','Kind','FY2023_24','FY2024_25','FY2025_26'])
    return o[o.Kind=='count'].drop(columns='Kind'), o[o.Kind=='share'].drop(columns='Kind')
c35, s35 = split('Table035 (Page 31)', [1,2,3]); c37, s37 = split('Table037 (Page 33-34)', [1,2,3])
tot = c35[c35.Label=='Total']; parts35 = c35[c35.Label!='Total']
for y in ['FY2023_24','FY2024_25','FY2025_26']:
    print(f'check Table035 {y}: parts={parts35[y].sum():,.0f} printed total={tot[y].iloc[0]:,.0f}')
for sec, g in c37.groupby('Section', sort=False):
    t = g[g.Label.str.startswith('Total')]; p = g[~g.Label.str.startswith('Total')]
    print(f'check Table037 {sec[:45]:45s} 25-26 parts={p.FY2025_26.sum():,.0f} total={t.FY2025_26.iloc[0]:,.0f}')
m = dict(zip(t36.Entity_Type, t36.Grand_Total))
print('check 035 vs 036:', {r.Label:(int(r.FY2025_26), m[r.Label]) for r in parts35.itertuples() if r.Label in m and m[r.Label]!=r.FY2025_26} or 'all matching')

# ---------- STEP 3.4 ----------
grp = by(npci, 'Entity_Group')
grp['Banks_In_NPCI_Data'] = npci.groupby('Entity_Group').Bank_Name.nunique()
r = body.set_index('Entity_Type')
j = grp.join(r[['Mobile_Electronic_Banking','Grand_Total']], how='left')
j['Mobile_Complaints_per_Bn_UPI'] = j.Mobile_Electronic_Banking/(j.Volume_Mn/1000)
assert j.Mobile_Electronic_Banking.notna().all()
print('\n=== GROUP JOIN ===\n', j.drop(columns=['Months']).round(2).to_string())
for a in ['TD_Pct','Rev_Fail_Pct']:
    for b in ['Mobile_Electronic_Banking','Mobile_Complaints_per_Bn_UPI']:
        for lab, q in [('all 7', j), ('PSB/Pvt/Pay/SFB', j.loc[['Public Sector Banks','Private Sector Banks','Payments Banks','Small Finance Banks']])]:
            print(f'corr {a} vs {b} [{lab}]: pearson={q[a].corr(q[b]):.2f} spearman={q[a].rank().corr(q[b].rank()):.2f}')

# ---------- exports ----------
n = npci.drop(columns=['Raw_Name','Sr_No']).assign(Month=npci.Month.dt.strftime('%Y-%m-01'), Tier=npci.Bank_Name.map(bank.Tier))
n.to_csv(f'{OUT}/npci_clean_fy25_26.csv', index=False)
body.to_csv(f'{OUT}/rbi_group_clean_fy25_26.csv', index=False)
j.drop(columns='Months').round(4).reset_index().to_csv(f'{OUT}/joined_group_summary.csv', index=False)
pd.concat([c35.assign(Table='035'), c37.assign(Table='037')]).to_csv(f'{OUT}/rbi_trend_counts.csv', index=False)

# ---------- recency check, cleaning log, dashboard feeds ----------
npci['Half'] = np.where(npci.Month < '2025-10-01', 'H1 Apr-Sep', 'H2 Oct-Mar')
h = pd.DataFrame({(b,p): agg(g) for (b,p), g in npci[npci.Bank_Name.map(bank.Tier)=='Tier 2'].groupby(['Bank_Name','Half'])}).T
print('\n=== TIER 2: H1 vs H2 ===\n', h[['TD_Pct','Rev_Fail_Pct','Est_TD_Mn','Est_Unreversed_Mn']].unstack().round(2).to_string())
q = npci[npci.Month>='2026-01-01']
for lab, s in [('Tier 2', q[q.Bank_Name.map(bank.Tier)=='Tier 2']), ('All banks', q)] + [(b, q[q.Bank_Name==b]) for b in ['Union Bank of India','Canara Bank','Bank Of India','Bank of Baroda','Indusind Bank Ltd.','Indian Bank']]:
    a = agg(s); print(f'Jan-Mar 26 {lab:22s} TD={a.TD_Pct:.2f} RevFail={a.Rev_Fail_Pct:.2f} unreversed={a.Est_Unreversed_Mn:.2f}')
for lab, s in [('All banks FY', npci), ('Tier 2 FY', npci[npci.Bank_Name.map(bank.Tier)=='Tier 2'])]:
    a = agg(s); print(f'{lab}: TD={a.TD_Pct:.3f} BD={a.BD_Pct:.2f} RevFail={a.Rev_Fail_Pct:.2f} est_TD={a.Est_TD_Mn:.1f} unreversed={a.Est_Unreversed_Mn:.1f}')
print('\n=== CLEANING LOG: name variants merged ===')
for n, g in pd.concat(parts).groupby(pd.concat(parts).Bank_Name.map(lambda s: canon[key(s)])):
    if g.Bank_Name.nunique() > 1: print(n, '<=', sorted(g.Bank_Name.unique()))
print('banks with fewer than 12 months:', bank[bank.Months<12].Months.astype(int).to_dict())
print('RRB note: One State One RRB took effect 01-May-2025; legacy and merged names both appear and are kept as reported (not restated).')
top[show].round(4).reset_index().to_csv(f'{OUT}/bank_ranking_top25.csv', index=False)
month.drop(columns='Months').round(4).reset_index().to_csv(f'{OUT}/monthly_trend.csv', index=False)

# ---------- all-bank ranking (no top-25 cut) and festival check against adjacent quarter ----------
bank.round(4).reset_index().to_csv(f'{OUT}/bank_ranking_all.csv', index=False)
for c in ['TD_Pct','Rev_Fail_Pct']:
    print(f'\n=== WORST 5 OF ALL BANKS by {c} ===\n', bank.sort_values(c, ascending=False).head(5)[['Entity_Group','Months','Volume_Mn','TD_Pct','Rev_Fail_Pct','Est_Unreversed_Mn']].to_string())
for lab, ms in [('Oct-Dec 2025',[10,11,12]), ('Jan-Mar 2026',[1,2,3])]:
    a = agg(npci[npci.Month.dt.month.isin(ms)]); print(f'{lab}: TD={a.TD_Pct:.3f} RevFail={a.Rev_Fail_Pct:.2f}')

# ---------- robustness: tiers defined purely by volume ----------
big = bank.sort_values('Volume_Mn', ascending=False).index
for lab, names in [('Top 6 by volume', big[:6]), ('Next 19 by volume', big[6:25])]:
    print(f'{lab}: RevFail={agg(npci[npci.Bank_Name.isin(names)]).Rev_Fail_Pct:.2f}')
