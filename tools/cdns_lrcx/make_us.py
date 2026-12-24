import json,re,sys
sys.path.insert(0,'/home/user/work')
import build_us as B
R='/home/user/enterprise-revenue-dashboard/data/'
qk=lambda q:(int(q[2:]),int(q[0]))
def seq(a,b):
    o=[];q,y=int(a[0]),int(a[2:])
    while True:
        o.append(f'{q}Q{y:02d}')
        if o[-1]==b: return o
        q+=1
        if q>4:q=1;y+=1
def it(l,p,lo,hi,u,n): return {'label':l,'period':p,'lo':lo,'hi':hi,'unit':u,'note':n}
def M(d,c,t,s,st='p',**k): return dict({'d':d,'cat':c,'t':t,'src':s,'st':st},**k)
def base(c):
    D=json.load(open(R+c+'.json')); X,PR,Q,A=B.build(c)
    old={r['q']:r for r in D['quarters']}
    keep=('shOut','dilSh','cash','debt','buyback','equity','pretax','tax','sbc')
    for r in Q:
        for k in keep:
            if k in old.get(r['q'],{}): r[k]=old[r['q']][k]
    D['quarters']=Q; D['annual']=A; D['asOf']='2026-12-24'; D['guidanceHistory']=[]
    return D,X,PR,Q
def save(c,D): 
    json.dump(D,open(R+c+'.json','w'),ensure_ascii=False,indent=1); open(R+c+'.json','a').write('\n')
S='https://www.sec.gov/Archives/edgar/data/'
# ───────── Cadence
D,X,PR,Q=base('cdns'); U=lambda q:PR[q]['url']
P3=U('3Q26'); CFO=S+'0000813672/000081367226000116/cfocommentary10262026ex9902.htm'; K=S+'813672/000081367226000016/cdns-20251231.htm'; TQ=S+'813672/000081367226000121/cdns-20260930.htm'
D['company'].update(lede='Cadence（益華電腦，CDNS）做的是「設計晶片用的軟體」（EDA，電子設計自動化）。輝達、蘋果、台積電的客戶要把幾百億個電晶體排進一顆晶片，都得靠這類軟體畫圖、模擬與驗證；公司另外賣現成的電路設計（IP）、驗證用的硬體，以及電路板與整機系統的分析軟體。軟體多半以 2～3 年的合約授權，所以營收很穩。本頁收錄 1Q09 起每一季，會計年度約等於日曆年（2022 年以前用 52／53 週制）。金額是百萬美元，EPS 是 GAAP 稀釋 EPS，不配息、期間內沒有股票分割。',
 cadence=[{'when':'2 月中旬、4 月底、7 月底、10 月底','what':'財報新聞稿與財務長書面說明（8-K 附件 99.1、99.2）','which':'營收、獲利、現金流、財測、產品與地區比例、未履約金額'},{'when':'財報後幾天內','what':'10-Q／10-K','which':'完整財報與附註'},{'when':'不定期','what':'公司新聞稿','which':'AI 代理產品、合作、併購'}])
D['guidance']={'issued':'2026-10-26','items':[
 it('下一季營收','4Q26',1695,1725,'百萬美元','公司財測'),it('下一季 GAAP 營業利益率','4Q26',30,31,'%','非 GAAP 為 44%～45%'),it('下一季 GAAP 稀釋 EPS','4Q26',1.23,1.29,'美元','非 GAAP 為 2.19～2.25 美元'),
 it('2026 全年營收','FY2026',6387,6417,'百萬美元','公司財測，含 Hexagon D&E'),it('2026 全年 GAAP 營業利益率','FY2026',28.2,29.2,'%','非 GAAP 為 44.2%～45.2%'),it('2026 全年 GAAP 稀釋 EPS','FY2026',4.84,4.90,'美元','非 GAAP 為 8.37～8.43 美元')],
 'note':'全年財測出自 3Q26 財報新聞稿，第四季財測出自同日的財務長書面說明（2026-10-26）。GAAP 與非 GAAP 營業利益率差約 14～16 個百分點，主要是股票酬勞與併購攤銷。'}
D['events']=[{'date':'2027-02-16','t':'4Q26 財報（預估日期，公司尚未公告；去年是 2026-02-17）','est':1}]
D['waterfall']={'q':'3Q26','rows':[{'n':'營收','v':1633.3,'t':1},{'n':'產品與維護成本','v':-173.9},{'n':'服務成本','v':-61.8},{'n':'毛利','v':1397.7,'t':1},{'n':'研發','v':-537.5},{'n':'行銷與業務','v':-242.5},{'n':'管理','v':-113.0},{'n':'無形資產攤銷','v':-33.8},{'n':'重組費用','v':-42.2},{'n':'營業利益','v':428.7,'t':1},{'n':'利息費用','v':-30.4},{'n':'其他業外','v':10.0},{'n':'所得稅','v':-118.6},{'n':'淨利','v':289.7,'t':1}],'note':'3Q26 財報新聞稿損益表（原單位千美元，換成百萬並四捨五入）。公司自己不列「毛利」，這裡的毛利＝營收 − 產品與維護成本 − 服務成本；攤銷沒有放進成本。'}
rpo=dict(zip(seq('1Q18','3Q26'),[2600,2500,2400,2900,2800,2800,3000,3600,3700,3700,3800,3900,3600,3900,3700,4400,5100,5600,5500,5800,5400,5300,5400,6000,6000,6000,5600,6800,6400,6400,7000,7800,8000,8100,8200]))
cn=dict(zip(seq('1Q19','3Q26'),[10,12,10,9,13,12,17,17,12,14,13,12,16,13,17,13,17,18,17,15,12,12,13,13,11,9,18,12,13,15,16])); assert len(rpo)==35 and len(cn)==31
D['extra']={'title':'未履約金額與中國占比','note':'未履約金額取自各季 10-Q／10-K（公司只揭露到 1 億美元，2018 年起）；中國占營收比例取自財報新聞稿的地區表（2019 年起單獨列出，更早只列「亞洲」）。',
 'keys':[{'k':'rpo','n':'期末未履約金額（RPO）','unit':'百萬美元','chart':'bar','zero':True,'dec':0,'desc':'已經簽約、還沒認列成營收的金額。往上走代表未來營收有著落'},{'k':'cn','n':'中國占營收','unit':'%','pct':True,'dec':0,'chart':'line','desc':'出口管制的曝險；2025 年 5～7 月美國曾短暫要求 EDA 軟體賣中國要許可'}],
 'quarters':[{'q':q,'rpo':rpo[q],'cn':cn.get(q)} for q in rpo]}
D['categories']={'ai':'AI 設計自動化','ma':'併購與版圖','policy':'出口管制與法遵','listing':'指數與經營層','profit':'獲利'}
D['story']={'t':'從賣設計軟體，到讓 AI 代理幫忙設計晶片','why':'晶片越來越複雜，工程師不夠用。Cadence 從 2021 年的 Cerebrus（用機器學習找最佳設計）一路走到 2026 年的 Super Agent（AI 代理自己操作設計工具）。這條線決定兩件事：客戶願不願意多付錢，以及 AI 會變成 Cadence 的加值，還是讓別人繞過它。','cats':['ai']}
D['milestones']=[
 M('2026-10-26','ai','推出 Maestro（晶片與系統設計專用的 AI 模型組合）；3Q26 營收 16.33 億美元，未履約金額 82 億美元；董事會另核准 25 億美元回購額度',P3),
 M('2026-07-27','ai','2Q26 財報公布推出 AuraStack，把 AI 代理擴到先進封裝與電路板設計',U('2Q26')),
 M('2026-04-27','ai','1Q26 財報公布 AgentStack 平台，整合 ChipStack、ViraStack、InnoStack 三種 AI 代理',U('1Q26')),
 M('2026-03-16','ai','與輝達擴大合作，用代理式 AI 與加速運算做工程設計','https://www.businesswire.com/news/home/20260316025052/en/'),
 M('2026-02-23','ma','完成收購 Hexagon 的設計與工程（D&E）事業，約 30 億美元（現金約 22 億＋約 320 萬股），補上結構與多體動力學分析',TQ),
 M('2026-02-10','ai','推出 ChipStack AI Super Agent，讓 AI 代理做晶片設計與驗證','https://www.cadence.com/en_US/home/company/newsroom/press-releases/pr/2026/cadence-unleashes-chipstack-ai-super-agent-pioneering-a-new.html'),
 M('2025-Q3','ma','3Q25 完成收購 Arm Artisan 基礎 IP，並簽約收購 Hexagon D&E',U('3Q25')),
 M('2025-07-28','policy','就違反出口管制（賣給中國軍方相關大學）認罪，罰款與沒收超過 1.4 億美元，緩刑三年','https://www.justice.gov/opa/pr/cadence-design-systems-agrees-plead-guilty-and-pay-over-140-million-unlawfully-exporting'),
 M('2025-07-28','ai','2Q25 財報公布推出 Cerebrus AI Studio 與 Millennium M2000 AI 超級電腦',U('2Q25')),
 M('2025-07-02','policy','美國商務部撤銷 5 月 23 日對中國銷售 EDA 軟體的許可要求，恢復供貨',K),
 M('2024-06-03','ma','完成收購 BETA CAE（汽車、航太結構分析軟體）','https://www.businesswire.com/news/home/20240603950429/en'),
 M('2024-02','ai','推出 Millennium 多物理模擬平台，結合 AI 與高速運算（4Q23 財報公布）',U('4Q23')),
 M('2022-Q3','ma','收購 OpenEye Scientific，把運算軟體延伸到藥物分子設計',U('3Q22')),
 M('2021-12','listing','Anirudh Devgan 接任執行長（2021-07-26 公布）',S+'813672/000119312521224307/d297563dex991.htm'),
 M('2021-07-22','ai','推出 Cerebrus，用機器學習自動找出最佳晶片設計，AI 產品線的起點','https://www.businesswire.com/news/home/20210722005331/en'),
 M('2017-09-18','listing','納入標普 500 指數','https://press.spglobal.com/2017-09-08-Cadence-Design-Systems-Set-to-Join-S-P-500-Others-to-Join-S-P-MidCap-400-and-S-P-SmallCap-600'),
 M('2013-04-24','ma','完成收購 Tensilica（可客製化處理器 IP），打下 IP 事業基礎',U('1Q13'))]
D['sources']=[B.SRC('3Q26 財報新聞稿（8-K 附件 99.1）',P3,'最新一季損益、資產負債、現金流、全年財測'),B.SRC('3Q26 財務長書面說明（8-K 附件 99.2）',CFO,'第四季財測、產品比例'),B.SRC('3Q26 10-Q',TQ,'Hexagon D&E 收購、附註'),B.SRC('FY2025 10-K',K,'業務、風險、出口管制案'),B.SRC('SEC EDGAR XBRL（companyfacts）','https://data.sec.gov/api/xbrl/companyfacts/CIK0000813672.json','歷史損益、現金流、EPS'),B.SRC('Cadence 投資人關係','https://investor.cadence.com','新聞稿、電話會議')]
D['summary']=None; D.pop('summary')
D['notes']={'unavailable':['待確認：逐字稿尚未取得（3Q26 電話會議 2026-10-26）：本頁只用書面新聞稿、財務長說明與 10-Q','2008 年以前：1Q09 以前的季度不收（SEC 結構化資料從 2009 年中才開始）','中國占營收比例：2018 年以前公司只揭露「亞洲」，沒有單獨列中國；未履約金額 2018 年起才有'],
 'general':'每個會計年度的季度數字取「該年 10-K 首次申報當時」的版本；第四季營收、營業利益、淨利、現金流＝10-K 全年 − 前三季；第四季 EPS 取第四季財報新聞稿。毛利是本頁計算的：營收 − 產品與維護成本 − 服務成本（公司不列毛利，也把無形資產攤銷另外列）。1Q09～4Q09 的季度數字取自 2010 年各季新聞稿的去年同期欄與 2009-04-29 新聞稿。4Q10：新聞稿原本是營業損失 998 萬、EPS −0.08，10-K 申報前改為營業損失 2,578 萬、EPS −0.14（2012-02-01 新聞稿的比較欄也是 −0.14），本頁用 10-K 版本。4Q12（淨利含所得稅利益）等季度的 EPS 會受一次性稅務影響。'+D['notes']['general'] if 0 else '每個會計年度的季度數字取「該年 10-K 首次申報當時」的版本；第四季營收、營業利益、淨利、現金流＝10-K 全年 − 前三季；第四季 EPS 取第四季財報新聞稿。毛利是本頁計算的：營收 − 產品與維護成本 − 服務成本（公司不列毛利，也把無形資產攤銷另外列）。1Q09～4Q09 的季度數字取自 2010 年各季新聞稿的去年同期欄與 2009-04-29 新聞稿。4Q10：新聞稿原本是營業損失 998 萬、EPS −0.08，10-K 申報前改為營業損失 2,578 萬、EPS −0.14，本頁用 10-K 版本；2Q10 同樣用 10-Q 的 EPS 0.18（新聞稿 0.19）。前三季（1Q～3Q26）的其他收入含出售事業與投資利益 8,860 萬美元，看獲利趨勢以營業利益為準。公司不配發現金股利（dps 欄位留空）。'}
save('cdns',D)
# ───────── Lam
D,X,PR,Q=base('lrcx'); U=lambda q:PR[q]['url']
P=U('1Q27'); K=S+'707549/000070754926000037/lrcx-20260628.htm'
D['company'].update(lede='科林研發（Lam Research，LRCX）做的是晶圓廠裡的「蝕刻」與「沉積」設備：沉積是在晶圓上鋪一層薄膜，蝕刻是把不要的部分精準挖掉。3D NAND 疊到幾百層、HBM 要打穿晶片、先進邏輯改用環繞式閘極，都要更多次挖與鋪，所以它是記憶體與先進製程擴產的直接受惠者。主要客戶是台積電、三星、SK 海力士、美光。會計年度到 6 月底結束，所以「1Q27」是 2026 年 7～9 月。本頁從 1Q10（2009 年 7～9 月）開始，金額是百萬美元；2024 年 10 月 1 股拆 10 股，更早的 EPS 與股利都已除以 10。',
 fiscalYearEnd='06-30',cadence=[{'when':'1、4、7、10 月下旬','what':'財報新聞稿（8-K 附件 99.1）','which':'營收、獲利、現金流、地區比例、下一季財測'},{'when':'財報後幾天到兩週','what':'10-Q／10-K（8 月）','which':'完整財報與附註'},{'when':'不定期','what':'公司新聞稿、8-K','which':'新設備、回購、出口管制影響'}])
D['guidance']={'issued':'2026-10-21','items':[it('下一季營收','2Q27',8200,9000,'百萬美元','86 億 ± 4 億美元'),it('下一季 GAAP 毛利率','2Q27',51.5,53.5,'%','52.5% ± 1 個百分點'),it('下一季 GAAP 營業利益率','2Q27',39.5,41.5,'%','40.5% ± 1 個百分點'),it('下一季 GAAP 稀釋 EPS','2Q27',2.18,2.48,'美元','2.33 ± 0.15 美元')],'note':'出自 1Q27 財報新聞稿（2026-10-21），期間是 2026 年 10～12 月。'}
D['events']=[{'date':'2027-01-27','t':'2Q27 財報（預估日期，公司尚未公告；去年是 2026-01-28）','est':1}]
D['waterfall']={'q':'1Q27','rows':[{'n':'營收','v':8219.4,'t':1},{'n':'營業成本','v':-3920.6},{'n':'毛利','v':4298.9,'t':1},{'n':'研發','v':-666.4},{'n':'銷管','v':-348.7},{'n':'營業利益','v':3283.7,'t':1},{'n':'業外收支','v':28.5},{'n':'所得稅','v':-559.1},{'n':'淨利','v':2753.1,'t':1}],'note':'1Q27（2026 年 7～9 月）財報新聞稿損益表（原單位千美元，換成百萬並四捨五入）。'}
rev={r['q']:r['rev'] for r in Q}
cs={}
for q in seq('3Q20','1Q27'):
    l=PR[q]['csbg_all']; cs[q]=l[0]/1e3
cs['4Q19']=PR['4Q20']['csbg_all'][2]/1e3; cs['1Q20']=PR['1Q21']['csbg_all'][2]/1e3; cs['2Q20']=PR['2Q21']['csbg_all'][2]/1e3
sg=[]
for q in seq('4Q19','1Q27'):
    s=PR[q].get('sys_all') if PR.get(q) else None
    v=round(rev[q]-cs[q],3)
    if s and s[0]: assert abs(s[0]/1e3-v)<0.6,(q,s[0],v)
    sg.append({'q':q,'sys':v,'csbg':round(cs[q],3)})
D['segments']={'title':'營收拆分：新設備與客戶支援','unit':'百萬美元','keys':[{'k':'sys','n':'系統（新設備）'},{'k':'csbg','n':'客戶支援（零件、服務、升級、Reliant 成熟製程設備）'}],'quarters':sg,'note':'出自各季財報新聞稿的營收表。公司從 2020 年起揭露，最早可回推到 4Q19（比較欄）；2020～2023 年部分季度新聞稿只列客戶支援，系統營收＝總營收 − 客戶支援（公司只分這兩類）。'}
cnv=[22,11,9,8,15,17,16,17,None,22,14,10,11,16,14,11,17,21,25,14,17,33,27,29,32,34,37,35,32,37,37,26,31,31,30,24,22,26,48,40,42,39,37,31,31,35,43,35,34,26,35]
cn=dict(zip(seq('3Q14','1Q27'),cnv)); assert len(cnv)==len(seq('3Q14','1Q27'))
G=json.load(open('/home/user/sec/raw/lrcx/companyfacts.json'))['facts']['us-gaap']['InventoryNet']['units']['USD']
inv={f['end']:f['val']/1e6 for f in sorted(G,key=lambda f:f['filed'])}; end={x['q']:x['end'] for x in X['Q']}
D['extra']={'title':'中國占比與存貨','note':'中國占營收比例取自各季財報新聞稿的地區表（3Q14 起；以客戶晶圓廠所在地計，含外商在中國的工廠）；存貨取自資產負債表。',
 'keys':[{'k':'cn','n':'中國占營收','unit':'%','pct':True,'dec':0,'chart':'line','desc':'出口管制的最大曝險；2023～2024 年中國廠提前拉貨時一度到 48%'},{'k':'inv','n':'期末存貨','unit':'百萬美元','dec':0,'chart':'bar','zero':True,'desc':'存貨增速長期快過營收，常是設備景氣反轉的前兆'}],
 'quarters':[{'q':q,'cn':cn[q],'inv':round(inv[end[q]],1) if end[q] in inv else None} for q in cn]}
D['categories']={'struct':'3D 結構的蝕刻與沉積','policy':'出口管制與反壟斷','capital':'回購、股利與分割','ma':'併購','profit':'獲利'}
D['story']={'t':'晶片往 3D 長，蝕刻與沉積次數跟著變多','why':'3D NAND 疊更多層、HBM 要打穿晶片、邏輯晶片改用環繞式閘極，靠的都是「挖」與「鋪」，正是科林研發的本業。AI 帶動記憶體與先進封裝擴產，讓它的營業利益率在 1Q27 到 40%。但設備業是循環股，而且約三分之一營收來自中國，管制隨時可能改變。','cats':['struct']}
D['milestones']=[
 M('2026-11-05','capital','董事會核准 250 億美元回購額度',S+'707549/000070754926000057/lrcx-20261103.htm'),
 M('2026-10-21','profit','1Q27 營收 82.2 億美元、營業利益率 40.0%、EPS 2.19 美元，營收與獲利都創新高',P),
 M('2026-08-13','struct','宣布 5 年投資超過 30 億美元擴建全球研發實驗室，加快 AI 晶片製程開發','https://finviz.com/news/382169/lam-research-announces-plans-to-invest-more-than-3b-to-expand-global-lab-network-increase-innovation-velocity-in-the-ai-era'),
 M('2025-09-15','struct','與 JSR／Inpria 和解並交叉授權，合作乾式光阻（Aether）與下一代圖案化材料','https://www.jsr.co.jp/jsr_e/news/2025/20250916.html'),
 M('2025-09-09','struct','推出 VECTOR TEOS 3D 沉積設備，鎖定先進封裝與晶粒堆疊','https://www.nasdaq.com/press-release/lam-research-introduces-vectorr-teos-3d-address-critical-advanced-packaging'),
 M('2025-02','struct','推出 ALTUS Halo（鉬金屬沉積）與 Akara（電漿蝕刻），對應環繞式閘極與 3D NAND','https://siliconsemiconductor.net/article/121172/Lam_Research_ushers_in_new_era_of_semiconductor_metallisation_'),
 M('2024-10-02','capital','股票 1 股拆 10 股生效（10-03 起以新價格交易）；2024-05-21 同時公布 100 億美元回購',S+'707549/000070754924000076/lrcx_exx991xmayx21x2024.htm'),
 M('2024-07-31','struct','推出 Lam Cryo 3.0 低溫蝕刻，瞄準 AI 時代的高層數 3D NAND','https://www.prnewswire.com/news-releases/lam-research-introduces-lam-cryo-3-0-cryogenic-etch-technology-to-accelerate-scaling-of-3d-nand-for-the-ai-era-302211557.html'),
 M('2022-10-19','policy','美國擴大對中國的晶片設備管制，執行長在電話會議說 2023 年營收會少 20～25 億美元','https://ca.news.yahoo.com/lam-research-warns-2-5-222416496.html',unc=1,note='待確定：路透報導執行長的電話會議發言，書面新聞稿沒有寫金額'),
 M('2016-10-05','policy','因反壟斷疑慮，與科磊（KLA）終止合併（2015-10-21 宣布）',S+'0000707549/000119312516731756/d271204dex991.htm'),
 M('2014-Q2','capital','開始發放季股利，每股 0.18 美元（分割前）',U('4Q14')),
 M('2012-06-04','struct','完成與諾發系統（Novellus）合併，取得沉積設備產品線，成為「蝕刻＋沉積」公司',S+'0000707549/000119312512258810/d358975dex991.htm')]
D['sources']=[B.SRC('1Q27 財報新聞稿（8-K 附件 99.1）',P,'最新一季損益、資產負債、現金流、地區與系統／支援營收、財測'),B.SRC('FY2026 10-K',K,'產品、客戶、競爭、風險'),B.SRC('SEC EDGAR XBRL（companyfacts）','https://data.sec.gov/api/xbrl/companyfacts/CIK0000707549.json','歷史損益、現金流、EPS、存貨'),B.SRC('Lam Research 投資人關係','https://investor.lamresearch.com','新聞稿、電話會議')]
D['notes']={'unavailable':['待確認：逐字稿尚未取得（1Q27 電話會議 2026-10-21）：本頁只用書面新聞稿與 10-K','待確認：3Q16 中國占營收比例：這一季的新聞稿沒有抓到（公司當時把 8-K 標成另一個項目），營收等數字取自 10-Q／10-K，比例留空','1Q10 以前：SEC 結構化資料不完整，不收；中國占比 3Q14 以前沒有整理'],
 'general':'會計年度到 6 月最後一個星期日，例如 1Q27＝2026 年 7～9 月。每個會計年度的季度數字取「該年 10-K 首次申報當時」的版本；第四季營收、毛利、營業利益、淨利、現金流＝10-K 全年 − 前三季；第四季 EPS 取第四季財報新聞稿。2024-10-02 的 1 拆 10：1Q25 以前各季 EPS 與每股股利都已除以 10，才能和調整後股價比較。1Q10、2Q10 毛利用 10-K 時期的分類（重組費用部分改列成本），比當時新聞稿少約 200 萬美元。3Q16 財報公布日 2016-04-20 已用公司新聞稿確認。每股股利是當季宣布金額，股價調整另計。'}
save('lrcx',D)
