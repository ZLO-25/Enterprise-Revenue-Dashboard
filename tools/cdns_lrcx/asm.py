"""python3 -I asm.py <cdns|lrcx>：每個會計年度取「該年 10-K 首次申報當時」的版本；Q4＝全年−前三季"""
import json,sys,re,os,datetime as dt
c=sys.argv[1]; R=f'/home/user/sec/raw/{c}'
G=json.load(open(R+'/companyfacts.json'))['facts']['us-gaap']; F=json.load(open(R+'/filings.json'))
C={'rev':['Revenues','SalesRevenueNet','RevenueFromContractWithCustomerExcludingAssessedTax'],'gp':['GrossProfit'],'opInc':['OperatingIncomeLoss'],'ni':['NetIncomeLoss'],'eps':['EarningsPerShareDiluted'],
 'ocf':['NetCashProvidedByUsedInOperatingActivities','NetCashProvidedByUsedInOperatingActivitiesContinuingOperations'],'capex':['PaymentsToAcquirePropertyPlantAndEquipment'] if c=='cdns' else ['PaymentsToAcquireProductiveAssets','PaymentsToAcquirePropertyPlantAndEquipment'],'dps':['CommonStockDividendsPerShareDeclared']}
d=lambda f:(dt.date.fromisoformat(f['end'])-dt.date.fromisoformat(f['start'])).days
def facts(k):
    o=[]
    for n in C[k]:
        for u in G.get(n,{}).get('units',{}).values(): o+= [dict(x,n=n) for x in u if x.get('start')]
    return o
FA={k:facts(k) for k in C}
# 年度＝淨利 350-380 天
fy=sorted({(f['start'],f['end']) for f in FA['ni'] if 350<=d(f)<=380 and f["end"]>"2009-07-01"})
seen={}
for s,e in fy:
    if e not in seen: seen[e]=(s,e)
K=sorted([r for r in F if r['form']=='10-K'],key=lambda r:r['filingDate'])
Q=[];A={}
def pick(k,s,e,asof):
    L=[f for f in FA[k] if f['start']==s and f['end']==e]
    L2=[f for f in L if f['filed']<=asof] or L   # 首批 XBRL 前的年度：只能取之後申報的比較欄
    if not L: return None
    late=not [f for f in L if f['filed']<=asof]
    f=(min if late else max)(L2,key=lambda f:f['filed']); return f['val']
def near(k,e0,lo,hi,start=None):
    return sorted({(f['start'],f['end']) for f in FA[k] if lo<=d(f)<=hi and (start is None or f['start']==start) and f['end']<=e0})
yrs=sorted(seen.values(),key=lambda x:x[1])
# 進行中的年度
lastend=yrs[-1][1]
cur=sorted({f['start'] for f in FA['ni'] if f['start']>lastend and 80<=d(f)<=100})
for s,e in yrs+([(cur[0],None)] if cur else []):
    if e: k10=[r for r in K if r['reportDate']==e]; asof=k10[0]['filingDate'] if k10 else '9999'
    else: asof='9999'
    # 季末：YTD 起點相同
    y=dt.date.fromisoformat(e or '2026-12-31'); lab=y.year if c=='lrcx' and e else None
    ytd=sorted({f['end'] for f in FA['ni'] if f['start']==s and (e is None or f['end']<e)})
    ends=[x for lo,hi in((80,100),(170,195),(255,290)) for x in ytd if lo<=(dt.date.fromisoformat(x)-dt.date.fromisoformat(s)).days<=hi]
    if e: FYn=(y-dt.timedelta(days=20)).year if c=='cdns' else y.year
    else: FYn=2026 if c=='cdns' else 2027
    out=[]
    prev=s
    for i,x in enumerate(ends):
        qs=s if i==0 else (dt.date.fromisoformat(ends[i-1])+dt.timedelta(days=1)).isoformat()
        r={'q':f'{i+1}Q{FYn%100:02d}','end':x,'start':qs}
        for k in C:
            if k in('ocf','capex'):
                a=pick(k,s,x,asof); b=pick(k,s,ends[i-1],asof) if i else 0
                r[k]=None if a is None or b is None else a-b
            else: 
                r[k]=pick(k,qs,x,asof)
        out.append(r)
    if e:
        an={k:pick(k,s,e,asof) for k in C}; an['asof']=asof; A[FYn]=an
        r={'q':f'4Q{FYn%100:02d}','end':e,'start':(dt.date.fromisoformat(ends[2])+dt.timedelta(days=1)).isoformat() if len(ends)==3 else None}
        for k in C:
            if k in('ocf','capex'):
                b=pick(k,s,ends[2],asof) if len(ends)==3 else None
            else: b=sum(o[k] for o in out) if len(out)==3 and all(o[k] is not None for o in out) else None
            r[k]=None if an[k] is None or b is None else an[k]-b
            if k in('eps',): r[k]=None
        out.append(r)
    Q+=out
json.dump({'Q':Q,'A':A},open(f'/home/user/work/{c}_x.json','w'))
for r in Q: print(r['q'],r['end'],*[ (round(r[k]/1e6,1) if r[k] is not None and k not in('eps','dps') else r[k]) for k in C])
for y,a in A.items(): print(y,{k:v for k,v in a.items()})
