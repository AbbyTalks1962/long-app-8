from pathlib import Path
import html
import numpy as np
import pandas as pd
import streamlit as st
import altair as alt
from engine import snapshot, rank_screen, backtest, curve
from metrics import M

st.set_page_config(page_title='Equity Academy | Research Lab',page_icon='📈',layout='wide',initial_sidebar_state='expanded')
st.markdown("""<style>
.block-container{max-width:1320px;padding:2rem 3rem 4rem}
[data-testid="stSidebar"]{background:#eaf0f5;border-right:1px solid #dbe4ed}
[data-testid="stSidebar"] *{color:#17344a}
h1,h2,h3{letter-spacing:-.035em}
.hero{background:linear-gradient(120deg,#10283f,#1a4660);color:white;padding:32px 36px;border-radius:20px;margin-bottom:20px}
.hero h1{font-size:2.5rem;color:white;margin:0 0 8px}.hero p{color:#cfe4ee;max-width:760px;margin:0;font-size:1.06rem}
.eyebrow{font-size:.75rem;letter-spacing:.16em;color:#8ddbd1;font-weight:800}
[data-testid="stMetric"]{background:#f0f5f8;border:1px solid #d7e2ea;border-radius:14px;padding:16px;color:#18374a}
[data-testid="stMetric"] *{color:#18374a}
[data-testid="stVerticalBlockBorderWrapper"]{border-radius:14px}
.stage{padding:15px 18px;border-radius:12px;background:#edf4f7;color:#17344a;margin:8px 0}
.stage b{color:#1c6272}.stage .rail{height:16px;background:#d5e2e8;border-radius:7px;overflow:hidden;margin:10px 0}.stage .fill{height:16px;border-radius:7px}
.stTabs [data-baseweb="tab-list"]{gap:12px}.stTabs [data-baseweb="tab"]{font-size:1rem;padding:9px 14px}
@media(max-width:650px){.block-container{padding:1rem}.hero{padding:24px}.hero h1{font-size:1.8rem}}
</style>""",unsafe_allow_html=True)
@st.cache_data(show_spinner=False)
def load():
    d=pd.read_csv(Path(__file__).parent/'historical.csv.gz')
    if d.duplicated(['Ticker','Year']).any(): raise ValueError('Duplicate historical records.')
    return d
try:
    data=load()
except Exception as exc:
    st.error('The included historical.csv.gz file is missing or damaged. Upload historical.csv.gz next to app.py from the project ZIP. Do not unzip the .gz file.')
    st.caption(str(exc));st.stop()
YEARS=sorted(data.Year.unique())
@st.cache_data(show_spinner=False)
def get(year): return snapshot(data,year)

def hero(title,desc,kicker):
    st.markdown(f'<div class="hero"><div class="eyebrow">{kicker}</div><h1>{title}</h1><p>{desc}</p></div>',unsafe_allow_html=True)
def fmt(m,x):
    if pd.isna(x):return '—'
    unit=M[m][4]
    return f'{x:.1%}' if unit=='%' else f'{x:.2f}×' if unit=='multiple' else f'{x:.2f}'
def metriccards(items):
    for c,(label,value,h) in zip(st.columns(len(items)),items): c.metric(label,value,help=h)
def show_bar(df,x,y,title,color='#287f8a',pct=False):
    st.altair_chart(alt.Chart(df).mark_bar(color=color,cornerRadiusEnd=5).encode(
        x=alt.X(x+':Q',axis=alt.Axis(format='.1%' if pct else ',.2~f'),title=x),
        y=alt.Y(y+':N',sort=None,title=None),tooltip=list(df.columns)).properties(title=title,height=max(140,min(430,37*len(df)))),width='stretch')
def stage_graph(counts,short):
    colors=['#657d98','#4f94bc','#299da5','#b95e47' if short else '#25856b']
    start=counts[0][1]
    last=start
    for i,((label,n),color) in enumerate(zip(counts,colors)):
        diff=last-n; labeltext='Starting group' if i==0 else f'{diff:,} removed · {diff/last:.1%} of this stage' if last else 'No firms entered'
        st.markdown(f'<div class="stage"><b>{html.escape(label)}</b> &nbsp; <strong>{n:,} companies</strong><div class="rail"><div class="fill" style="width:{100*n/max(start,1):.3f}%;background:{color}"></div></div>{labeltext}</div>',unsafe_allow_html=True)
        last=n
def glossary(s,short=None):
    for group in dict.fromkeys(v[1] for v in M.values()):
        with st.expander(group,expanded=group=='Valuation'):
            for m,v in M.items():
                n=int(s[m].notna().sum())
                pref=('Long: '+('higher' if v[3] else 'lower')+' · Short: '+('lower' if v[3] else 'higher')) if short is None else ('Preferred: '+('higher' if v[3]!=short else 'lower'))
                st.markdown(f'**{v[0]}** · {pref} · {n:,} available')
                st.write(v[2])
                if n==0:st.caption('Not calculable for this year; not included in ranking options.')
def styled(frame):
    formats={m:(lambda x,m=m:fmt(m,x)) for m in M if m in frame}
    if 'Score' in frame:formats['Score']='{:.1f}'
    return frame.style.format(formats,na_rep='—')
def config(s,short,key,preset=None,default_cut=50):
    avail=[m for m in M if s[m].notna().any()]
    if not avail:return None
    d=preset or (['STA','Z','M-score','F-score'] if short else ['EY','P/E'])
    defaults=[m for m in d if m in avail] or ['STA']
    st.markdown('### ① Define the first filter')
    c1,c2,c3=st.columns([1.4,1,1])
    gate=c1.selectbox('First ratio to screen',avail,index=avail.index('STA'),format_func=lambda m:M[m][0],key=key+'gate')
    gh=c2.radio('Keep which values?',['Higher','Lower'],index=0 if M[gate][3]!=short else 1,key=key+'gate'+gate)=='Higher'
    cut=c3.slider('Remove weakest matches (%)',0,90,default_cut,5,key=key+'cut',help='Applies to companies that pass data checks and numerical limits.')
    st.info(f'{M[gate][2]}\n\nThis rule keeps companies with **{"higher" if gh else "lower"}** values and removes {cut}% of eligible firms, rounded down to whole companies.')
    st.markdown('### ② Choose the ranking signals')
    st.caption('Rank each remaining company against the others. A high fit score means it matches the chosen direction, not that a profit is expected. Importance uses Low = 1, Medium = 2, High = 3; this changes the influence on the combined ranking, not the raw financial ratio.')
    selected=st.multiselect('Which financial measures should determine the ranking?',avail,default=defaults,format_func=lambda m:M[m][0],key=key+'ratios')
    rules={};thresholds={}
    for m in selected:
        with st.container(border=True):
            a,b,c=st.columns([2.4,1,1])
            a.markdown('**'+M[m][0]+'**');a.caption(M[m][2])
            direction=b.radio('Prefer',['Higher','Lower'],index=0 if M[m][3]!=short else 1,key=key+m+'dir',horizontal=True)
            w=c.radio('Importance',['Low','Medium','High'],index=1,key=key+m+'w',horizontal=True)
            rules[m]=(direction=='Higher',{'Low':1,'Medium':2,'High':3}[w])
    with st.expander('Optional: strict numerical limits, missing data and industry comparison'):
        st.caption('For example, a minimum Z-score excludes companies with missing Z-scores. Limits apply to raw values before ranking.')
        limits=st.multiselect('Ratios requiring a minimum or maximum',avail,format_func=lambda m:M[m][0],key=key+'limits')
        for m in limits:
            a,b=st.columns(2)
            op=a.radio(M[m][0],['Minimum','Maximum'],index=0 if M[m][3]!=short else 1,key=key+m+'op',horizontal=True)
            v=b.number_input('Limit (write 0.10 for 10%)',value=float(s[m].median()),format='%.4f',key=key+m+'limit')
            thresholds[m]=(op=='Minimum',v)
        coverage=st.slider('Required data coverage across ranking signals (%)',25,100,100,5,key=key+'cover',help='100% requires all selected signals. A missing optional signal at lower coverage gets zero ranking credit, not a fictional measured ratio.')
        demean=st.checkbox('Compare ratios relative to industry averages (demeaning)',key=key+'demean',help='Subtract the mean of each industry before ranking. Small groups use the overall average. Cutoffs still use raw values.')
    st.markdown('### ③ Decide how many companies to select')
    pct=st.slider('Keep strongest matches after the first filter (%)',1,100,15,1,key=key+'pct')
    st.caption('This is a percentage of the surviving companies, not the original 1,000.')
    if not rules: st.warning('Choose at least one ratio to continue.');return None
    return dict(rules=rules,cut=cut,pct=pct,gate=gate,gate_high=gh,thresholds=thresholds,coverage=coverage,demean=demean)
def portfolio(f,cfg):
    rules=cfg['rules']
    out=f[['Rank','Company','Sector','Score']+list(rules)].copy()
    def explain(r):
        signals=sorted([(r[m+' fit'],m) for m in rules if pd.notna(r[m+' fit'])],reverse=True)
        return '; '.join(f'{m}: {fmt(m,r[m])} (fit {v:.0f}/100)' for v,m in signals[:3])
    out['Why selected']=f.apply(explain,axis=1) if len(f) else ''
    return out.reset_index()
def open_company(t,y):
    st.session_state['page']='Stock analysis';st.session_state['stock']=t;st.session_state['stockyear']=y
def send_test(side,cfg,sectors):
    st.session_state['page']='Investing basics';st.session_state['imported']=(side,cfg,sectors);st.session_state['btmode']='Use saved screen'
with st.sidebar:
    st.markdown('## EQUITY ACADEMY')
    st.caption('Understand · Explore · Experiment')
    page=st.radio('Choose a workspace',['Long strategy','Short strategy','Stock analysis','Investing basics'],key='page')
    st.divider()
    st.metric('Companies included',data.Ticker.nunique())
    st.caption('Frozen education dataset • 2014–2018 annual financials; source price changes through 2019. No live prices.')
    st.markdown('**How to use this app**')
    st.caption('Read the overview → adjust your screen → study the historical portfolio → test the idea in Investing basics.')
    with st.expander('Data sources & limitations'):
        st.write('The 1,000-company cohort is selected for consistent historical coverage, not returns. Historical data from Nicolas Carbone’s 200+ Financial Indicators dataset; JANalytics supplies company names/industry labels only. No current financials are used.')
        st.markdown('[Historical dataset](https://www.kaggle.com/datasets/cnic92/200-financial-indicators-of-us-stocks-20142018) · [JANalytics](https://github.com/JANalytics/us-stock-universe)')
        st.caption('Historical ticker/name matches may be imperfect. Only the supplied sample is analyzed; survivor bias, historical date uncertainty and data errors limit interpretation.')
if page in ['Long strategy','Short strategy']:
    short=page.startswith('Short')
    hero('Short strategy' if short else 'Long strategy','Study companies showing financial weakness and accounting warning signals.' if short else 'Explore the relationship between low valuations, cash generation and financial quality.','01 / HISTORICAL STOCK SCREENER')
    st.caption('Classroom research only — historical company selection, not current investment advice or trade instructions.')
    top1,top2=st.columns([1,2])
    year=top1.selectbox('Historical financial year',YEARS,index=len(YEARS)-1,key=page+'year')
    sectors=top2.multiselect('Sectors to study (all if blank)',sorted(data.Sector.dropna().unique()),key=page+'sector')
    s=get(year)
    if sectors:s=s[s.Sector.isin(sectors)]
    overview,screen,analysis,finaltab=st.tabs(['Overview','Screener · adjust here','Stage analysis','Final portfolio'])
    with overview:
        st.subheader('The idea in plain English')
        c1,c2=st.columns(2)
        with c1.container(border=True):
            st.markdown('**What are we looking for?**')
            st.write('Weak finances and possible accounting red flags. A falling share price would benefit a short position before costs, but weak businesses do not always fall.' if short else 'A company that is inexpensive relative to its earnings or cash flow, without obvious warning signs. Cheap does not automatically mean good.')
        with c2.container(border=True):
            st.markdown('**What could go wrong?**')
            st.write('A short position can lose more than its original exposure when prices rise; the simplified classroom test cannot model every real-world risk.' if short else 'A low valuation can indicate real problems, such as declining profits. Combining valuation and quality is a way to study this risk.')
        st.subheader('From 1,000 companies to one portfolio')
        st.write('First check data and optional limits. Next remove the companies least suited to the chosen first ratio. Rank the survivors and keep the strongest matches. Open **Screener · adjust here** to change the rules.')
        st.subheader('Understand each financial ratio')
        glossary(s,short)
    with screen:
        st.subheader('Build your own screening rules')
        cfg=config(s,short,page)
        if cfg is not None:
            e,a,f=rank_screen(s,**cfg)
            st.subheader('Your live screening results')
            metriccards([('Starting companies',f'{len(s):,}','Companies in scope'),('Meet requirements',f'{len(e):,}','Data and numerical limits'),('Survive first filter',f'{len(a):,}','After elimination'),('Final portfolio',f'{len(f):,}','Historical picks matching rules')])
            stage_graph([('Starting group',len(s)),('Pass data and numerical limits',len(e)),('Survive initial ratio filter',len(a)),('Final portfolio',len(f))],short)
            st.caption('Each reduction is explained using the number entering that stage. Changing controls recalculates all results immediately.')
            if not len(f):st.warning('No companies survived. Try fewer signals, softer limits or a larger selection percentage.')
        else:e=a=f=None
    with analysis:
        st.subheader('Why companies were kept or removed')
        if cfg is not None:
            m=cfg['gate']
            st.write(f'**Initial filter: {M[m][0]}** — {M[m][2]}')
            st.write(f'{len(s)-len(e)} companies failed the data requirements or limits. {len(e)-len(a)} companies were eliminated by the initial ranking. {len(a)-len(f)} did not make the final cut.')
            g=pd.DataFrame({'Group':['Eligible','After first filter','Final portfolio'],'Median':[e[m].median(),a[m].median(),f[m].median()]})
            show_bar(g,'Median','Group','Median initial-filter ratio',pct=M[m][4]=='%')
            st.caption('The median is the middle company’s value. Use it to see whether the screen shifts the characteristics you wanted. An initial filter uses unadjusted raw ratios; industry demeaning applies to the later ranking only.')
            m=st.selectbox('Explore a ranking signal',list(cfg['rules']),format_func=lambda k:M[k][0],key=page+'inspect')
            st.write(M[m][2])
            st.write(f'**Your direction:** {"higher" if cfg["rules"][m][0] else "lower"} preferred.')
            hist=pd.concat([s[[m]].assign(Group='Starting group'),f[[m]].assign(Group='Final portfolio')]).dropna()
            if len(hist):
                st.altair_chart(alt.Chart(hist).mark_bar(opacity=.65).encode(x=alt.X(m+':Q',bin=alt.Bin(maxbins=25),title=M[m][0]),y=alt.Y('count():Q',title='Companies'),color='Group:N').properties(height=250,title='Distribution of ratio values'),width='stretch')
            st.caption('Overlap is normal: the combined ranking considers several measures, not only this one.')
            rank=a[['Company',m,m+' adjusted',m+' fit','Score','Rank']].copy()
            st.dataframe(styled(rank),width='stretch')
            audit=s[['Company','Sector']].copy();audit['Outcome']='Data or numerical limit failed';audit.loc[e.index,'Outcome']='Removed by first filter';audit.loc[a.index,'Outcome']='Ranked, not selected';audit.loc[f.index,'Outcome']='Final portfolio'
            st.download_button('Download every company’s screening outcome',audit.to_csv(),file_name='screening-audit.csv',key=page+'audit')
    with finaltab:
        st.subheader('Final historical portfolio')
        if cfg is not None and len(f):
            out=portfolio(f,cfg)
            st.success(f'{len(f)} real companies match this historical strategy. Rank 1 has the highest combined fit score.')
            st.dataframe(styled(out),hide_index=True,width='stretch',height=440)
            st.download_button('Download entire portfolio',out.to_csv(index=False),'historical_portfolio.csv',key=page+'export')
            counts=out.Sector.value_counts().rename_axis('Sector').reset_index(name='Companies')
            show_bar(counts,'Companies','Sector','Portfolio companies by sector')
            st.caption('Company counts show concentration, not investment allocation or position sizes.')
            t=st.selectbox('Study a company from this portfolio',f.index.tolist(),format_func=lambda t:f'{t} — {f.loc[t,"Company"]}',key=page+'company')
            st.button('Open stock analysis',on_click=open_company,args=(t,year),key=page+'open')
            st.button('Explore these rules in historical testing',on_click=send_test,args=(short,cfg,sectors),key=page+'test')
        else:st.info('Adjust the screen to form a historical portfolio.')
elif page=='Stock analysis':
    hero('Company explorer','Learn what financial statements say about a real historical business.','02 / INDIVIDUAL STOCK ANALYSIS')
    st.info('Search only the 1,000 historical companies included in this app. Tickers may have changed since 2018.')
    names=data.drop_duplicates('Ticker').set_index('Ticker').Company
    c1,c2=st.columns([2,1])
    t=c1.selectbox('Search company or ticker',sorted(names.index),format_func=lambda t:f'{t} — {names[t]}',key='stock')
    y=c2.selectbox('Financial year',YEARS,index=len(YEARS)-1,key='stockyear')
    s=get(y);r=s.loc[t];q=data[data.Ticker==t].sort_values('Year').set_index('Year')
    st.header(f'{t}  |  {r.Company}');st.caption(f'{r.Sector} • {r.Industry} • Historical fiscal year {y}')
    metriccards([('Revenue',f'${r.sales/1e9:,.2f}B','Annual revenue'),('Net income',f'${r.net_income/1e9:,.2f}B','Annual profit or loss'),('Operating cash flow',f'${r.cfo/1e9:,.2f}B','Cash generated by operations'),('Enterprise yield',fmt('EY',r.EY),'EBIT / enterprise value')])
    a,b,c,d=st.tabs(['Financial story','Ratio explorer','Financial statements','Company directory'])
    with a:
        st.subheader('Is the business growing? Are profits backed by cash?')
        c1,c2=st.columns(2)
        with c1:
            st.line_chart(q[['sales']].rename(columns={'sales':'Revenue'})/1e9,y_label='USD billions')
            st.caption('Revenue shows how much the company sells, not how much profit it keeps.')
        with c2:
            st.line_chart(q[['net_income','cfo']].rename(columns={'net_income':'Net income','cfo':'Operating cash flow'})/1e9,y_label='USD billions')
            st.caption('Compare earnings with cash. A persistent difference is worth investigating.')
        st.subheader('Historical share-price changes')
        returns=q.forward_return.copy();returns.index=returns.index+1
        st.bar_chart(returns.rename('Source annual price change')*100,y_label='Price change (%)')
        st.caption('These are observed annual percentage changes in the dataset, not live prices or price forecasts.')
    with b:
        m=st.selectbox('Choose a ratio to understand',list(M),format_func=lambda m:M[m][0])
        st.subheader(M[m][0]);st.write(M[m][2])
        peers=s[s.Sector==r.Sector]
        g=pd.DataFrame({'Group':[t,'Sector median','Full sample median'],'Value':[r[m],peers[m].median(),s[m].median()]})
        show_bar(g,'Value','Group','Compare with the same historical year',pct=M[m][4]=='%')
        st.write(f'**Company: {fmt(m,r[m])}** · Sector median: {fmt(m,peers[m].median())}')
        st.caption('A high or low ratio is not automatically good or bad. Context matters; use the strategy overview for direction.')
        vals=pd.DataFrame([{'Ratio':v[0],'Company value':fmt(k,r[k]),'Sector median':fmt(k,peers[k].median()),'Long preference':'Higher' if v[3] else 'Lower','Short preference':'Lower' if v[3] else 'Higher'} for k,v in M.items()])
        st.dataframe(vals,hide_index=True,width='stretch')
        glossary(s)
    with c:
        st.write('Annual financial statement line items from the archived source. Shown in USD millions as reported by the dataset. These are selected lines, not complete audited filings.')
        groups={'Income statement':{'sales':'Revenue','cost':'Cost of revenue','gross_profit':'Gross profit','sga':'Selling, general and administrative expense','ebit':'Operating earnings (EBIT)','interest':'Interest expense','net_income':'Net income'},'Balance sheet':{'total_assets':'Total assets','current_assets':'Current assets','cash':'Cash and short-term investments','receivables':'Receivables','ppe':'Property, plant & equipment','liabilities':'Total liabilities','current_liab':'Current liabilities','total_debt':'Total debt','lt_debt':'Long-term debt','equity':'Shareholders’ equity','retained':'Retained earnings'},'Cash flow statement':{'cfo':'Operating cash flow','capex':'Capital expenditure','investing':'Investing cash flow','financing':'Financing cash flow','issuance':'Net share issuance / buybacks','dividends':'Dividend payments','fcf':'Free cash flow'}}
        for title,cols in groups.items():
            st.subheader(title)
            st.dataframe((q[list(cols)].rename(columns=cols).T/1e6).style.format('{:,.1f}',na_rep='—'),width='stretch')
        st.download_button('Download financial statement records',q.to_csv(),'financial_statements.csv')
    with d:
        st.dataframe(data.drop_duplicates('Ticker')[['Ticker','Company','Sector','Industry']].sort_values('Ticker'),hide_index=True,width='stretch',height=500)
else:
    hero('Investing basics','Understand the concepts, explore evidence from the past and experiment in a safe classroom environment.','03 / LEARN & BACKTEST')
    st.warning('Past performance does not predict future returns. This app uses five historical financial years, 2014–2018, with annual return observations through 2019. It is not a current trading tool.')
    learn,guide,examples,lab=st.tabs(['Learn the basics','Ratio dictionary','Strategy examples','Historical testing lab'])
    with learn:
        st.subheader('What does going long or short mean?')
        st.write('Here is a simple illustration using a starting stock price of $100. Positive bars show gains; negative bars show losses, before costs.')
        demo=pd.DataFrame({'Price at end':['$80','$100','$120'],'Long position':[-20,0,20],'Short position':[20,0,-20]}).melt('Price at end',var_name='Position',value_name='Gain or loss')
        st.altair_chart(alt.Chart(demo).mark_bar(cornerRadiusEnd=4).encode(x=alt.X('Price at end:N',title='Ending price',sort=['$80','$100','$120']),xOffset='Position:N',y=alt.Y('Gain or loss:Q',title='Gain / loss ($)'),color=alt.Color('Position:N',scale=alt.Scale(range=['#27896d','#bf725b'])),tooltip=list(demo.columns)).properties(height=300),width='stretch')
        for heading,body in [('Long investing','A long position benefits from a price increase, and loses when the price falls. A low valuation and financial strength are different concepts.'),('Short selling','A short position benefits from a price decline before costs. A price rise can generate losses beyond the amount initially at risk.'),('Value versus quality','Valuation asks what you pay. Quality asks how well the business operates and whether earnings are supported by cash.'),('What is backtesting?','Use old financial information to define a selection rule. Observe later returns and compare with a benchmark. Never use the later return to select the historical portfolio.'),('Why even a great graph can mislead','Too few years, survivor bias, unreliable reporting dates and trying hundreds of rules until one appears profitable can all exaggerate evidence.')]:
            with st.container(border=True):
                st.markdown('**'+heading+'**');st.write(body)
    with guide:glossary(get(YEARS[-1]))
    with examples:
        st.subheader('Same question, different research strategy')
        for name,desc in [('Value + quality','Combines enterprise yield, book-to-market, gross profitability and low accruals. The idea is to look beyond cheapness.'),('Cheap only','Uses low positive P/E alone. A cheap company might have weak operating results, so this tests a narrower hypothesis.'),('Financial weakness','Uses high accruals, low Z-score and lower cash generation. The test studies whether those characteristics were followed by lower prices.')]:
            with st.container(border=True):
                st.markdown('### '+name);st.write(desc)
        st.info('Open the Historical testing lab to compare the first two examples on the same years. A strategy can look effective in one period and ineffective in another. The measured evidence determines the outcome.')
    with lab:
        st.subheader('Test a historical research idea')
        imported=st.session_state.get('imported')
        mode=st.radio('Starting point',['Build your own','Use saved screen'] if imported else ['Build your own'],horizontal=True,key='btmode')
        if mode=='Use saved screen':
            short,cfg,sectors=imported
            st.write('Imported '+('short' if short else 'long')+' rules and sector choices. Select Build your own to create a separate experiment.')
        else:
            preset=st.selectbox('Start from a strategy',['Value + quality','Cheap only','Financial weakness','Custom'])
            short=st.radio('Historical position studied',['Long','Short'],index=int(preset=='Financial weakness'),horizontal=True,key='side'+preset)=='Short'
            sectors=st.multiselect('Limit to sectors (optional)',sorted(data.Sector.dropna().unique()),key='btsector')
            defaults={'Value + quality':['EY','BTM','GPA','STA'],'Cheap only':['P/E'],'Financial weakness':['STA','Z','CFOA'],'Custom':['EY','STA']}[preset]
            cfg=config(get(YEARS[-1]),short,'bt'+preset+str(short),defaults,default_cut=0 if preset=='Cheap only' else 50)
        feasible=[y for y in YEARS[:-1] if cfg is not None and len(rank_screen(get(y),**cfg)[2])]
        default_start=feasible[0] if feasible else YEARS[0]
        window=st.select_slider('Historical financial years used for signals',options=YEARS[:-1],value=(default_start,YEARS[-2]),key='test_window'+str(default_start))
        if cfg is not None and default_start>YEARS[0]:st.info(f'The chosen rules first produce a portfolio in {default_start}; earlier years lack sufficient inputs. Change the date window or ratio choices to explore.')
        ys=[y for y in YEARS[:-1] if window[0]<=y<=window[1]]
        st.caption(f'For each fiscal year, the test uses the following year’s return record (e.g. 2014 financials → source 2016 price variation). One extra year reduces reporting-date lookahead risk. Exact filing and trade dates are unavailable.')
        c1,c2=st.columns(2);fee=c1.number_input('Simulated trading cost per side (basis points)',0,1000,10,5);borrow=c2.number_input('Annual short borrowing cost (%)',0.,100.,2.,.5)
        compare=st.checkbox('Compare value + quality and cheap-only examples on the same years',value=True)
        st.warning('The archived price-change data contains a few unusually large observations (potential source/split errors). Use the sensitivity option to see how much such observations affect the results.')
        sensitivity=st.checkbox('Sensitivity check: cap annual gains at +300% (not actual returns)',value=False)
        if st.button('Run historical backtest',type='primary',disabled=cfg is None):
            testdata=data.copy()
            extreme=int((testdata[testdata.Year.isin([y+1 for y in ys])].forward_return>3).sum())
            if sensitivity:testdata['forward_return']=testdata.forward_return.clip(upper=3)
            r,mem=backtest(testdata,ys,short,cfg,sectors,fee,borrow)
            comp={}
            if compare:
                for labname,keys in [('Value + quality',['EY','BTM','GPA','STA']),('Cheap only',['P/E'])]:
                    ec=dict(rules={m:(M[m][3],1) for m in keys},cut=0,pct=cfg['pct'],coverage=100)
                    rr,_=backtest(testdata,ys,False,ec,sectors,fee)
                    comp[labname]=rr.Strategy
            st.session_state['backtest_result']=(r,mem,comp,short,sensitivity,extreme)
        if 'backtest_result' in st.session_state:
            r,mem,comp,short,sensitivity,extreme=st.session_state['backtest_result']
            st.caption(f'{extreme} source price changes exceed +300% in the tested years. '+('Sensitivity result: gains capped at +300%; not unmodified historical returns.' if sensitivity else 'Raw source price changes are retained; large observations can dominate arithmetic averages.'))
            st.subheader('Results from the last test')
            st.caption('Change controls and click Run historical backtest to update. Starting balance is indexed to 100, not an actual investment.')
            colname='Short research strategy' if short else 'Long research strategy'
            vals=pd.DataFrame({k:curve(v) for k,v in {colname:r.Strategy,'Eligible universe (long)':r.Universe,**comp}.items()},index=[int(r['Return year'].iloc[0]-1)]+r['Return year'].tolist())
            end=vals.iloc[-1]; ret=end[colname]/100-1; bench=end['Eligible universe (long)']/100-1
            metriccards([('Strategy return',f'{ret:.1%}' if pd.notna(ret) else 'Incomplete','Cumulative simulated net return'),('Benchmark return',f'{bench:.1%}' if pd.notna(bench) else 'Incomplete','Equal-weight eligible sample; not a market index'),('Observed periods',str(len(r)),'Annual periods')])
            st.subheader('How the indexed balance changed')
            chart=vals.rename_axis('Year').reset_index().melt('Year',var_name='Series',value_name='Balance')
            st.altair_chart(alt.Chart(chart).mark_line(point=True,strokeWidth=3).encode(x=alt.X('Year:O',title='Return year'),y=alt.Y('Balance:Q',title='Indexed balance (starts at 100)'),color='Series:N',tooltip=list(chart.columns)).properties(height=350),width='stretch')
            if pd.notna(ret) and pd.notna(bench):st.write(f'This strategy {"beat" if ret>bench else "trailed" if ret<bench else "matched"} the sample benchmark by **{abs(ret-bench)*100:.1f} percentage points** over this particular period.')
            if r.Strategy.isna().any():st.warning('At least one period had no selections or missing return records. The full cumulative outcome is unavailable rather than filled with invented data.')
            if comp:
                st.subheader('Which example performed better in this sample?')
                result=pd.DataFrame({'Example':list(comp),'Total return':[end[k]/100-1 for k in comp]})
                show_bar(result,'Total return','Example','Historical example comparison',pct=True)
                if result['Total return'].notna().all():
                    best=result.sort_values('Total return',ascending=False).iloc[0];worst=result.sort_values('Total return').iloc[0]
                    st.write(f'In these years, **{best.Example}** returned {best["Total return"]:.1%}; **{worst.Example}** returned {worst["Total return"]:.1%}. Better returns in this sample do not establish a universally effective strategy.')
                st.caption('Different ratio requirements may create different eligible cohorts. These are retrospective comparisons, not investment recommendations.')
            st.subheader('What happened each year?')
            st.dataframe(r.style.format({'Strategy':'{:.2%}','Universe':'{:.2%}'},na_rep='—'),hide_index=True,width='stretch')
            st.subheader('Historical portfolios')
            st.dataframe(mem.style.format({'Score':'{:.1f}','Underlying return':'{:.2%}'},na_rep='—'),hide_index=True,width='stretch',height=360)
            st.download_button('Download historical returns',r.to_csv(index=False),'backtest.csv')
            st.download_button('Download historical portfolio members',mem.to_csv(index=False),'backtest-members.csv')
            st.caption('A simplified annually rebalanced equal-exposure model: long returns equal average source price changes less costs; short returns invert price changes less modeled costs. The account cannot go below zero in the chart; real short losses may exceed initial exposure. No intrayear margin calls, recalls, market impact or taxes. Sample built using full-period coverage, creating survivor bias. Historical sources may contain restatements or outliers; filing dates are unknown. No current market prediction.')
st.divider()
st.caption('EQUITY ACADEMY · classroom research • fixed historical dataset • no live market requests')
