import json
W='/home/user/work/hh/'; fs=json.load(open(W+'fs.json'))
RD={}
for y,l in {13:'2013-05-14 2013-08-13 2013-11-13 2014-03-28',14:'2014-05-14 2014-08-13 2014-11-13 2015-03-30',15:'2015-05-15 2015-08-13 2015-11-16 2016-03-30',16:'2016-05-12 2016-08-11 2016-11-11 2017-03-31',17:'2017-05-11 2017-08-11 2017-11-14 2018-03-30',18:'2018-05-14 2018-08-13 2018-11-13 2019-03-29',19:'2019-05-14 2019-08-13 2019-11-13 2020-03-30',20:'2020-05-15 2020-08-12 2020-11-12 2021-03-30',21:'2021-05-14 2021-08-12 2021-11-12 2022-03-16',22:'2022-05-12 2022-08-10 2022-11-10 2023-03-15',23:'2023-05-11 2023-08-14 2023-11-14 2024-03-14',24:'2024-05-14 2024-08-14 2024-11-14 2025-03-14',25:'2025-05-14 2025-08-14 2025-11-12 2026-03-16',26:'2026-05-14 2026-08-12 2026-11-12'}.items():
    for i,d in enumerate(l.split()): RD[f'{i+1}Q{y}']=d
# (EPS：財報公布日早於此日才換算, 股本生效日, 比例)；第二季財報（8 月中）的 EPS 已含當年股票股利
EV=[('2013-08-01','2013-09-09',1.1),('2014-08-01','2014-08-28',1.12),('2015-08-01','2015-09-03',1.05),('2016-08-01','2016-09-02',1.1),('2018-12-01','2018-08-21',0.8)]
def fac(rd):
    f=1.0
    for a,b,r in EV: f*= r if rd<a else 1
    return f
def shf(qe):
    f=1.0
    for a,b,r in EV: f*= r if qe<b else 1
    return f
QE={1:'03-31',2:'06-30',3:'09-30',4:'12-31'}
g=lambda f,k,i=0:(fs.get(f,{}).get(k) or [None]*9)[i] if len(fs.get(f,{}).get(k) or [])>i else None
M=lambda x:None if x is None else round(x/1000,3)
Q=[];A={};chk=[]
for y in range(2013,2027):
    for q in(1,2,3,4):
        f=f'{y}Q{q}'
        if f not in fs or y==2026 and q==4: continue
        def isv(k):
            v=g(f,k)
            if q==4: v=None if v is None else v-sum(g(f'{y}Q{j}',k) for j in(1,2,3))
            return v
        def cfv(k,z=False):
            v=g(f,k); p=g(f'{y}Q{q-1}',k) if q>1 else 0
            if z: v=v or 0;p=p or 0
            return None if v is None or p is None else v-p
        lab=f'{q}Q{y%100}'; rd=RD[lab]; qe=f'{y}-{QE[q]}'
        rev,gp,op,ni=map(isv,('rev','gp','opInc','ni'))
        c9=g(f'{y}Q3','eps',2)
        e0=round(g(f,'eps')-c9,2) if q==4 else g(f,'eps')
        fa=fac(rd); o,c=cfv('ocf'),cfv('capex')
        st,ts=g(f,'stock'),g(f,'treasSh') or 0
        r={'q':lab,'rev':M(rev),'gp':M(gp),'gm':round(gp/rev*100,1),'opInc':M(op),'om':round(op/rev*100,1),'ni':M(ni),'eps':round(e0/fa,4),'epsOrig':e0,'ocf':M(o),'capex':M(-c),'fcf':round(M(o)-M(-c),3),'dps':None,'rd':rd,'rdB':'p','shOut':round((st*1000/10-ts)*shf(qe)/1e6,3),'dilSh':None,'cash':M(g(f,'cash')),
         'debt':M(sum(g(f,k) or 0 for k in('stb','cp','cltd','bond','ltb'))),'buyback':M(-cfv('buyback',True)),'equity':M(g(f,'equity')),'pretax':M(isv('pretax')),'tax':M(isv('tax'))}
        r['buyback']=r['buyback'] or 0.0
        Q.append(r); t=r['ni']/r['shOut']; chk.append((lab,r['eps'],round(t,3),round(r['eps']/t-1,3)))
        if q==4: A[str(y)]=dict(rev=M(g(f,'rev')),gp=M(g(f,'gp')),opInc=M(g(f,'opInc')),ni=M(g(f,'ni')),eps=round(g(f,'eps')/fa,4),ocf=M(g(f,'ocf')),capex=M(-g(f,'capex')),note=f'取自 {y} 年度合併財務報告（公開資訊觀測站 t164sb01）；EPS 原始值 {g(f,"eps")} 元'+(f'，已除以 {fa:.5g} 換成今天的股數基準' if abs(fa-1)>1e-9 else ''))
if __name__=='__main__':
    print(len(Q),Q[0],Q[-1]); print([x for x in chk if abs(x[3])>.02]); print([(r['q'],r['cash'],r['debt'],r['capex'],r['buyback']) for r in Q if r['capex']<=0 or r['debt']<3e5 or r['buyback']]); print(min(r['capex'] for r in Q))
    print([ (k,len([1 for f in fs if k in fs[f]])) for k in fs['2025Q1']], [k for k in fs['2026Q3']])
    for y in A:
        print(y,round(sum(r['eps'] for r in Q if r['q'][2:]==y[2:]),2),A[y]['eps'],A[y]['rev'],end=' | ')
    # 重編：比較去年同期欄
    for f in fs:
        y=int(f[:4])
        for k in('rev','ni'):
            a=g(f,k,1); b=g(f'{y-1}{f[4:]}',k)
            if a and b and abs(a/b-1)>.003: print('重編',f,k,b,a)
