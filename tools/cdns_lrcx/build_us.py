import json,re,datetime as dt
REPO='/home/user/enterprise-revenue-dashboard/data/'
W='/home/user/work/'
SRC=lambda n,u,note:{"n":n,"url":u,"note":note}
def r3(x): return None if x is None else round(x/1e6,3)
def build(c):
    X=json.load(open(W+c+'_x.json')); PR=json.load(open(W+c+'_pr.json')); Q=[]; A={}; un=[]
    if c=='cdns':
        # XBRL 沒有 1Q09 單季：損益、現金流取 2010-04-28（損益比較欄）與 2009-04-29 新聞稿
        X['Q']=[q for q in X['Q'] if q['q'][-2:]!='09']
        x09=json.load(open(W+'q09.json')); X['Q']=x09+X['Q']
    for q in X['Q']:
        p=PR.get(q['q']); lab=q['q']; r={'q':lab}
        f=10 if c=='lrcx' and q['end']<'2024-09-01' else 1
        rev=q['rev']
        if c=='cdns':
            cost=q.get('cost')
            if cost is None: cost=sum(p.get(k) or 0 for k in('c1','c2','c3'))*1e3
            gp=rev-cost
        else: gp=q['gp']
        eps=q['eps'] if q['eps'] is not None else (p or {}).get('eps')
        if c=='cdns' and lab=='4Q10': eps=-0.14
        r.update(rev=r3(rev),gp=r3(gp),gm=round(gp/rev*100,1),opInc=r3(q['opInc']),om=round(q['opInc']/rev*100,1),ni=r3(q['ni']),eps=round(eps/f,4),ocf=r3(q['ocf']),capex=r3(q['capex']))
        r['fcf']=round(r['ocf']-r['capex'],3)
        dps=q['dps']
        if q['q'][0]=='4' and p and p.get('dps') and c=='lrcx': dps=p['dps']
        r['dps']=round(dps/f,5) if dps else None
        if lab=='3Q16' and c=='lrcx': r['rd']='2016-04-20'
        else: r['rd']=p['rd']
        r['rdB']='p'
        Q.append(r)
    for y,a in X['A'].items():
        if c=='cdns' and int(y)<2009 or c=='lrcx' and int(y)<2010: continue
        f=10 if c=='lrcx' and int(y)<=2024 else 1
        gp=a['gp'] if c=='lrcx' else sum(q['gp'] for q in Q if q['q'][-2:]==y[-2:])*1e6
        A[y]={'rev':r3(a['rev']),'gp':r3(gp),'opInc':r3(a['opInc']),'ni':r3(a['ni']),'eps':round(a['eps']/f,4),'ocf':r3(a['ocf']),'capex':r3(a['capex']),'note':f'FY{y}（10-K 首次申報版本，申報日 {a["asof"]}）'+('；EPS 已除以 10 換成 2024 年 1 拆 10 後的基準，原始 '+str(a['eps']) if f==10 else '')}
    return X,PR,Q,A
if __name__=='__main__':
    for c in('cdns','lrcx'):
        X,PR,Q,A=build(c); print(c,len(Q),Q[0],Q[-1])
        for y,a in A.items():
            qs=[q for q in Q if q['q'][-2:]==y[-2:]]
            for k in('rev','gp','opInc','ni','ocf','capex','eps'):
                s=sum(q[k] for q in qs)
                if abs(s-a[k])>(0.03 if k=='eps' else 0.6): print('  差',y,k,round(s,3),a[k])
