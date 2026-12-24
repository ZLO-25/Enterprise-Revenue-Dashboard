import json
# 1Q09：2010-04-28 新聞稿比較欄（損益）＋2009-04-29 新聞稿（現金流）；2Q09、3Q09：XBRL；4Q09＝全年−前三季
G=json.load(open('/home/user/sec/raw/cdns/companyfacts.json'))['facts']['us-gaap']
def v(ns,s,e):
    for n in ns:
        L=[f for u in G.get(n,{}).get('units',{}).values() for f in u if f.get('start')==s and f['end']==e]
        if L: return min(L,key=lambda f:f['filed'])['val']
K={'rev':['SalesRevenueNet'],'opInc':['OperatingIncomeLoss'],'ni':['NetIncomeLoss'],'eps':['EarningsPerShareDiluted']}
C={'ocf':['NetCashProvidedByUsedInOperatingActivities'],'capex':['PaymentsToAcquirePropertyPlantAndEquipment']}
S='2009-01-04'; E=['2009-04-04','2009-07-04','2009-10-03','2010-01-02']; ST=[S,'2009-04-05','2009-07-05','2009-10-04']
q=[{'q':'1Q09','end':E[0],'rev':206302e3,'opInc':-48416e3,'ni':-63257e3,'eps':-0.25,'ocf':-7338e3,'capex':14818e3,'cost':(7671+24045+12461)*1e3}]
for i in(1,2):
    r={'q':f'{i+1}Q09','end':E[i]}
    for k in K: r[k]=v(K[k],ST[i],E[i])
    q.append(r)
y={k:v({**K,**C}[k],S,E[3]) for k in {**K,**C}}
cum=[{k:q[0][k] for k in C}]+[{k:v(C[k],S,E[i]) for k in C} for i in(1,2)]+[y]
for i in(1,2):
    for k in C: q[i][k]=cum[i][k]-cum[i-1][k]
r={'q':'4Q09','end':E[3],'eps':0.01}
for k in('rev','opInc','ni'): r[k]=y[k]-sum(x[k] for x in q)
for k in C: r[k]=y[k]-cum[2][k]
q.append(r)
for x in q: x['dps']=None; print(x)
json.dump(q,open('/home/user/work/q09.json','w'))
