"""python3 -I pr.py <code>: 每份財報新聞稿的單季損益（第一欄）→ {code}_pr.json"""
import re,os,sys,json
c=sys.argv[1];D=f'/home/user/sec/raw/{c}/pr'
Q=json.load(open(f'/home/user/work/{c}_x.json'))['Q']
if c=='cdns': Q=json.load(open('/home/user/work/q09.json'))+[q for q in Q if q['q'][-2:]!='09']
for q in Q: q.setdefault('gp',None)
def nums(s):
    s=re.sub(r'\(\s*\$?\s*([\d.,]+)\s*(\|\s*)?\)',r'-\1',s.replace('$',' ').replace('%',' '))
    out=[]
    for p in s.split('|'):
        p=p.strip().replace(' ','')
        if p in('—','-','–'): out.append(0.0)
        else:
            m=re.fullmatch(r'-?[\d,]*\.?\d+',p)
            if m: out.append(float(p.replace(',','')))
    return out
P={'rev':r'^(Total revenue|Revenue)s? ?\|','gp':r'^Gross margin \|','opInc':r'^((Income|Loss|\(Loss\) income|Income \(loss\)|Loss \(income\)) from operations|Operating (income|loss|income \(loss\)))[^|]*\|','ni':r'^Net (income|loss|income \(loss\)|\(loss\) income)[^|]{0,3}\|',
 'eps':r'^(Diluted( net (income|loss|income \(loss\)))?|Net (income|loss|income \(loss\)|\(loss\) income) per share ?[-–—]+ ?(basic and )?diluted|(Basic and d|D)iluted net (income|loss|income \(loss\)) per share|Basic and diluted net loss per share|Net loss per share [-–—]+ basic and diluted) ?\|',
 'c1':r'^Cost of product( and maintenance)? ?\|','c2':r'^Cost of services ?\|','c3':r'^Cost of maintenance ?\|','c0':r'^(Total cost of goods sold|Cost of goods sold)[^|]{0,4}\|',
 'ocf':r'^Net cash (provided by|used for|provided by \(used for\)|\(used for\) provided by)[^|]*operating activities ?\|','capex':r'^(Purchases of property, plant and equipment|Capital expenditures( and intangible assets)?) ?\|','sys':r'^Systems revenue ?\|','csbg':r'^Customer support-related revenue and other ?\|','dps':r'^Cash dividends? declared per (common )?share ?\|','sh':r'^(Diluted|Weighted average common shares outstanding ?[-–—]+ ?(basic and )?diluted) ?\|'}
R={}
import datetime as dt
files=sorted(os.listdir(D)); prev='2000'
for q in Q:
    e=dt.date.fromisoformat(q['end']); best=None
    for f in files:
        fd=f[:10]; n=(dt.date.fromisoformat(fd)-e).days
        if not(5<=n<=120) or fd<=prev: continue
        t=open(f'{D}/{f}').read(); L=[x.strip() for x in t.split('\n')]
        # 從損益表標題起找：第一個有 Total revenue/Revenue 且之後 60 行內有 cost 的列
        i0=None
        for i,l in enumerate(L):
            if re.match(r'^(Cost of product|Total cost of goods sold|Cost of goods sold)[^|]{0,30}\|',l): i0=max(0,i-9);break
        if i0 is None: continue
        r={'rd':fd,'f':f,'url':t.split('\n')[0].replace('SOURCE ','')}
        for k,p in P.items():
            for l in (L if k in('sys','csbg') else L[i0:]):
                if re.match(p,l,re.I):
                    v=nums(l.split('|',1)[1])
                    if v: r[k]=v[0]; r[k+'_all']=v; 
                    if v and not(k=='eps' and abs(v[0])>200): break
        if 'eps' in r: best=r;break
    R[q['q']]=best
    if best: prev=best['rd']
json.dump(R,open(f'/home/user/work/{c}_pr.json','w'),indent=0)
for q in Q:
    r=R[q['q']]
    if not r: print(q['q'],q['end'],'NO PR');continue
    bad=[]
    for k in('rev','gp','opInc','ni'):
        if q.get(k) is not None and k in r and abs(q[k]/1e3-r[k])>60 and not(k=='gp' and c=='cdns'): bad.append((k,round(q[k]/1e6,2),r[k]/1e3))
        elif q.get(k) is not None and k not in r and not(k=='gp' and c=='cdns'): bad.append((k,'noPR'))
    if q['eps'] is not None and abs(q['eps']-r['eps'])>0.001: bad.append(('eps',q['eps'],r['eps']))
    print(q['q'],r['rd'],r['eps'],[r.get(k) for k in('c1','c2','c3','c0','sys','csbg','dps','sh')] if q['q'][0]=='4' or bad else '',bad)
