import sys,json,copy
R='/home/user/enterprise-revenue-dashboard/'; sys.path.insert(0,R+'tools')
# 配方
p=R+'tools/bs_map.json'; b=json.load(open(p)); 
if 'cdns' not in b:
    n=copy.deepcopy(b['axti']); n['cash']={"kind":"inst","all":[["CashAndCashEquivalentsAtCarryingValue"]],"opt":[["ShortTermInvestments"]]}
    n['debt']={"kind":"inst","all":[["UnsecuredLongTermDebt","LongTermDebtNoncurrent"]],"opt":[["LongTermDebtCurrent","UnsecuredDebtCurrent"],["LinesOfCreditCurrent","LineOfCredit","LineOfCreditFacilityAmountOutstanding"],["ConvertibleNotesPayableCurrent"]]}
    b['cdns']=n; m=copy.deepcopy(n); m['debt']={"kind":"inst","all":[["LongTermDebtAndCapitalLeaseObligations"]],"opt":[["LongTermDebtAndCapitalLeaseObligationsCurrent"]]}; b['lrcx']=m
    open(p,'w').write(json.dumps(b,ensure_ascii=False,indent=1)+'\n')
import bs_fetch as F
D={}
def concept(cik,name):
    c={'0000813672':'cdns','0000707549':'lrcx'}[cik]
    d=D.setdefault(c,json.load(open(f'/home/user/sec/raw/{c}/companyfacts.json'))['facts'])
    t='us-gaap'
    if ':' in name:t,name=name.split(':')
    return [dict(f,unit=u) for u,l in d.get(t,{}).get(name,{}).get('units',{}).items() for f in l]
F.concept=concept
F.concept_all.__defaults__
F.splits_for=lambda s:{'CDNS':[],'LRCX':[('2024-10-03',10.0)]}[s]
cfg=json.load(open(R+'companies.json')); cfg['companies']=[dict(c,enabled=True) for c in cfg['companies'] if c['code'] in('cdns','lrcx')]
F.build(cfg,None)
# CDNS 1Q10～3Q14：當時只有可轉債（長期＋一年內到期）與循環貸款，同一個口徑手動加總 XBRL 事實
p=R+'data/bs-raw/cdns.json'; o=json.load(open(p))
for r in o['quarters']:
    if r['end'] and r['end']<'2014-12-31' and 'debt' not in r['vals']:
        t=0;pv=[]
        for n in('ConvertibleLongTermNotesPayable','ConvertibleNotesPayableCurrent','LineOfCreditFacilityAmountOutstanding'):
            fs=[f for f in F.latest(concept('0000813672',n)) if f['end']==r['end'] and not f.get('start')]
            if fs: t+=fs[0]['val']; pv.append({'c':n,'acc':fs[0]['accn'],'filed':fs[0]['filed']})
        if pv: r['vals']['debt']=round(t/1e6,3); r['prov']['debt']=pv; r['why'].pop('debt',None); print(r['q'],r['vals']['debt'])
json.dump(o,open(p,'w'),ensure_ascii=False,indent=0); open(p,'a').write('\n')
# LRCX：XBRL 沒標投資的季度，用財報新聞稿資產負債表的「Short-term investments／Investments」（本期欄）
import re
P=json.load(open('/home/user/work/lrcx_pr.json')); p=R+'data/bs-raw/lrcx.json'; o=json.load(open(p))
for r in o['quarters']:
    if len(r['prov'].get('cash',[]))==1 and P.get(r['q']):
        t=open('/home/user/sec/raw/lrcx/pr/'+P[r['q']]['f']).read()
        n=[x for x in re.finditer(r'(?i)\n\s*((?:short-term )?investments)[\s$|]*([\d,]{5,})',t)]
        if n:
            v=int(n[0][2].replace(',',''))/1e3; r['vals']['cash']=round(r['vals']['cash']+v,3); r['prov']['cash'].append({'c':'財報新聞稿資產負債表 '+n[0][1],'acc':P[r['q']]['url'].split('/')[-2],'filed':P[r['q']]['rd']}); print(r['q'],'+',v)
json.dump(o,open(p,'w'),ensure_ascii=False,indent=0); open(p,'a').write('\n')
