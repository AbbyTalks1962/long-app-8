"""Reproducible one-time preparation. The delivered app does not run this."""
from pathlib import Path
import pandas as pd
import numpy as np
ROOT=Path(__file__).parent
SOURCE="https://raw.githubusercontent.com/cafechungkhoan/chu_gia/master/"
JAN="https://raw.githubusercontent.com/JANalytics/us-stock-universe/main/us_listed_companies.csv"
MAP={'sales':'Revenue','cost':'Cost of Revenue','gross_profit':'Gross Profit','sga':'SG&A Expense','ebit':'EBIT','net_income':'Net Income','shares':'Weighted Average Shs Out','cash':'Cash and short-term investments','receivables':'Receivables','current_assets':'Total current assets','ppe':'Property, Plant & Equipment Net','total_assets':'Total assets','current_liab':'Total current liabilities','lt_debt':'Long-term debt','total_debt':'Total debt','liabilities':'Total liabilities','retained':'Retained earnings (deficit)','equity':'Total shareholders equity','dep':'Depreciation & Amortization','cfo':'Operating Cash Flow','capex':'Capital Expenditure','issuance':'Issuance (buybacks) of shares','investing':'Investing Cash flow','financing':'Financing Cash Flow','market_cap':'Market Cap','ev_reported':'Enterprise Value','fcf':'Free Cash Flow','roic':'ROIC','interest':'Interest Expense','dividends':'Dividend payments'}
CORE=['sales','gross_profit','ebit','net_income','total_assets','equity','liabilities','current_assets','current_liab','retained','cfo','market_cap','cash','total_debt']
def build(raw=None):
 frames=[]
 for y in range(2014,2019):
  src=Path(raw)/f'alt{y}.csv' if raw else SOURCE+f'{y}_Financial_Data.csv'
  # Mirrors use different delimiter formats.
  d=pd.read_csv(src,sep=None,engine='python')
  if len(d.columns)<200: raise ValueError(f'Unexpected schema {y}')
  t=pd.DataFrame({'Ticker':d.iloc[:,0].astype(str).str.strip().str.upper(),'Year':y,'Sector':d['Sector']})
  for k,v in MAP.items(): t[k]=pd.to_numeric(d[v],errors='coerce')
  t['forward_return']=pd.to_numeric(d[f'{y+1} PRICE VAR [%]'],errors='coerce')/100
  # A price drop below -100% is invalid; never clamp to a fabricated return.
  t['forward_return']=t.forward_return.where(t.forward_return>=-1)
  frames.append(t)
 all=pd.concat(frames,ignore_index=True).replace([np.inf,-np.inf],np.nan)
 all=all[all.Ticker.str.fullmatch(r'[A-Z0-9.\-]+')].drop_duplicates(['Ticker','Year'])
 # Data-rich sample, not return-selected; five-year inclusion introduces survivorship bias.
 complete=all[all.total_assets.gt(0)&all.market_cap.gt(0)].copy()
 complete['coverage']=complete[CORE].notna().sum(axis=1)
 scores=complete.groupby('Ticker').agg(years=('Year','nunique'),coverage=('coverage','mean'),size=('market_cap','median'))
 cohort=scores.sort_values(['years','coverage','size'],ascending=False).head(1000).index
 data=all[all.Ticker.isin(cohort)].copy().sort_values(['Ticker','Year'])
 jan=pd.read_csv(Path(raw)/'jan.csv' if raw else JAN,low_memory=False).drop_duplicates('Ticker').set_index('Ticker')
 # Metadata only from JAN (not today's financials).
 data['Company']=data.Ticker.map(jan['Issuer Name']).fillna(data.Ticker)
 data['Industry']=data.Ticker.map(jan['Industry (SIC Description)']).fillna(data.Sector)
 data.to_csv(ROOT/'historical.csv.gz',index=False,compression={'method':'gzip','mtime':0})
 print('Saved',data.Ticker.nunique(),'companies;',len(data),'company-years')
 print(data.groupby('Year').size()); print(data[CORE].notna().mean())
if __name__=='__main__':
 import sys
 build(sys.argv[1] if len(sys.argv)>1 else None)
