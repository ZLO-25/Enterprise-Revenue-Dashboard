# 資料格式 v1（`data/<代號>.json`）

每家公司一個 JSON。**共用欄位每家都一樣**，所以首頁、跨公司比較、長期指標、通用頁面模板都不用改程式就能用；**公司專屬的東西放在選用區塊**（`segments`、`extra`）或以代號命名的區塊。

```
data/<代號>.json
├─ asOf            資料截至日 YYYY-MM-DD
├─ company         代號、名稱、交易所、幣別、單位、公布節奏（頁面標頭用）
├─ quarters[]      ★ 共用季度資料（每家一樣的欄位）
├─ annual{}        公司公布的全年數字（鍵為年份）
├─ guidance        公司財測（items[] 形式）
├─ events[]        之後的公布日
├─ waterfall       最新一季從營收到淨利的拆解
├─ milestones[]    重要事件時間軸
├─ story           核心故事線（必填）：哪些事件類別屬於公司最重要的那條線
├─ sources[]       頁面「資料來源」清單
├─ notes           取不到的欄位、一般注意事項
├─ segments        （選用）營收拆分：分部加總＝營收
├─ extra           （選用）公司專屬指標：表格＋圖
├─ monthly         （選用）月營收（目前只有台積電舊格式使用）
└─ fabs            （選用）建廠時程（台積電）
```

資料流：

```
data/<代號>.json ──► assets/adapters.js（轉接層：各種格式 → 標準季度序列 N）
                          │
                          ├─► assets/longterm.js  LT.metrics(N)：TTM、CAGR、利潤率變化、連續年增、FCF 率
                          │                        LT.freshness(D)：資料新鮮度
                          ├─► templates/home.frag.html   首頁卡片、記分板、比較圖、新鮮度表
                          └─► templates/generic.frag.html 通用公司頁（v1 直接可用）
```

## 共用欄位

### `asOf`
`"2026-10-25"`。排程每次執行都改成當天；只有 `asOf` 變動不算實質變動。

### `company`
| 欄位 | 說明 |
| --- | --- |
| `code` | 小寫代號，同 `companies.json` |
| `name`、`nameEn`、`ticker`、`exchange` | 顯示用 |
| `currency` | `USD`、`TWD`… |
| `unit` | 金額單位中文，例 `百萬美元`；所有金額欄位都用這個單位 |
| `epsUnit` | 每股單位，例 `美元` |
| `fiscalYearEnd` | `12-31`；會計年度不是曆年時請在 SOURCES.md 說明季度標籤的對應 |
| `lede` | （選用）頁面開頭一段說明 |
| `cadence[]` | （選用，最多 3 筆）`{when, what, which}` 公布節奏 |

### `quarters[]`（依時間排序，標籤 `nQyy`，例 `3Q26`）
| 欄位 | 必填 | 說明 |
| --- | --- | --- |
| `q` | ★ | 季度標籤 |
| `rev` | ★ | 營收 |
| `gp` | | 毛利 |
| `gm` | ★ | 毛利率 %（`gp ÷ rev × 100`，小數 1 位） |
| `opInc` | | 營業利益 |
| `om` | ★ | 營業利益率 % |
| `ni` | | 歸屬母公司淨利 |
| `eps` | ★ | 稀釋 EPS |
| `ocf` | | 營業現金流（單季） |
| `capex` | | 資本支出（正數） |
| `fcf` | | `ocf − capex`；沒填會自動算 |
| `dps` | | 每股現金股利；不配息 `null` |
| `shOut` | | 期末流通股數（百萬股，已換成今天的股數基準，2026-11 新增） |
| `dilSh` | | 稀釋加權股數（百萬股，同上；第四季多半沒有單季值） |
| `cash` | | 現金與投資（正數；口徑寫在 SOURCES.md） |
| `debt` | | 有息負債（正數；不含營業租賃） |
| `buyback` | | 當季回購金額（正數，現金流量表） |
| `sbc` | | 當季股票酬勞費用（正數，單位同公司金額；現金流量表 `ShareBasedCompensation` 年初累計相減成單季）。第 9 個欄位，只由 `python3 tools/bs_merge.py --only sbc <代號>` 寫；非 SEC 申報公司（台積電、三星、台達電、ASML、萬潤）全部 `null`，`notes.unavailable` 寫「待確認：股票酬勞（sbc）：來源不是 SEC XBRL，尚未從年報讀取」。單季股票酬勞 ÷ 單季營收 > 60% 或為負值時不使用，寫原因 |
| `equity` | | 股東權益（歸屬母公司，可為負） |
| `pretax` | | 稅前淨利 |
| `tax` | | 所得稅費用 |

取不到的欄位填 `null`，**不要估計**。驗證會檢查 `gm`、`om` 與金額自洽、`fcf = ocf − capex`、`capex ≥ 0`。

### `annual{}`
```json
"2025": { "rev": 1234.5, "gp": 800.0, "opInc": 300.0, "ni": 250.0, "eps": 1.23, "ocf": 400.0, "capex": 50.0 }
```
只放公司公布的全年數字；驗證會比對四季加總（誤差 ≤ 0.6 或 0.1%）。通用頁面的年度表以 `annual` 優先，沒有的欄位用四季加總。

### `guidance`
```json
{ "issued": "2026-08-01", "items": [
    { "label": "下一季營收", "period": "3Q26", "lo": 1500, "hi": 1520, "unit": "百萬美元", "note": "" },
    { "label": "全年營收", "period": "2026", "lo": 5900, "hi": 5950, "unit": "百萬美元", "note": "上修一次" } ],
  "note": "" }
```
`lo`、`hi` 相同代表單一數字；只有一端給 `null`。頁面會算中點。

### `events[]`
`{ "date": "2026-11-02", "t": "3Q26 財報", "est": 1 }`。公司尚未公告的日期加 `est:1`，並在 `t` 註明「預估」。**這是每日排程判斷「誰到期」的唯一依據**：日期早於今天、還在清單裡＝還沒處理；處理完要從 `events` 移除並加入下一個公布日（`validate.py` 會擋住早於 `asOf` 的舊項目）。新鮮度判斷：**確定的公布日已過，或預估日（`est`）已過 7 天，資料卻沒更新 → 首頁顯示「待更新」**。

### `waterfall`
```json
{ "q": "2Q26", "rows": [
  { "n": "營收", "v": 1935.5, "t": 1 }, { "n": "營業成本", "v": -296.9 }, { "n": "毛利", "v": 1638.6, "t": 1 },
  { "n": "營業費用", "v": -726.6 }, { "n": "營業利益", "v": 912.0, "t": 1 },
  { "n": "業外收支", "v": 169.3 }, { "n": "所得稅", "v": -15.4 }, { "n": "非控制權益", "v": -4.1 },
  { "n": "淨利（歸屬普通股股東）", "v": 1061.9, "t": 1 } ], "note": "" }
```
`t:1` 是小計；減項用負數。驗證會檢查每個小計 ＝ 前一個小計 ＋ 中間各項，以及第一列營收 ＝ 最新一季 `rev`。

### `milestones[]`
`{ "d", "cat", "t", "src", "st": "p"|"f", "unc"?: 1, "note"? }`
- `d` 只能是 `YYYY-MM-DD`、`YYYY-MM`、`YYYY-Qn`、`YYYY-Hn`、`YYYY`
- `cat` 建議：`contract`、`product`、`listing`、`index`、`profit`、`ma`、`capacity`、`mgmt`；可在頂層 `categories{}` 自訂中文名稱
- `st`：`p` 已發生、`f` 規劃中；`unc:1` 待確定（只有媒體報導），`note` 要以「待確定：」開頭
- `src` 必填（一手來源優先）

### `story`（核心故事線，必填）
`{ "t": "AI 資料中心晶片世代", "why": "一句話：為什麼這條線決定公司價值", "cats": ["arch"] }`
- 每家公司都要有。`cats` 列出屬於這條線的 milestones 類別；自訂類別要在 `categories{}` 給中文名稱。
- 屬於這些類別的事件至少 3 筆（`tools/validate.py` 的 `check_story` 會擋），頁面會標「核心」並多一個「核心故事」篩選鈕。
- 選線的方法：先看論點卡（data/thesis）和最近兩季簡報在講什麼，再把那條線從起點補到最新一季，每筆都要有來源。

### `sources[]`、`notes`
```json
"sources": [ { "n": "SEC EDGAR", "url": "https://...", "note": "損益、現金流、EPS" } ],
"notes": { "unavailable": [ "總客戶數只在部分季度揭露" ], "general": "……" }
```

## 選用區塊

### `segments`（營收拆分，通用頁面畫堆疊長條）
```json
{ "title": "營收拆分：政府與商業", "unit": "百萬美元",
  "keys": [ { "k": "gov", "n": "政府" }, { "k": "com", "n": "商業" } ],
  "quarters": [ { "q": "3Q19", "gov": 96.8, "com": 93.7 } ], "note": "" }
```
驗證：各分部加總 ＝ 該季 `rev`（誤差 ≤ 0.15 或 0.2%）。

### `extra`（公司專屬指標，通用頁面畫表格＋圖）
```json
{ "title": "客戶與合約", "note": "公司於財報新聞稿揭露",
  "keys": [ { "k": "customers", "n": "客戶數", "chart": "bar", "zero": true },
            { "k": "nrr", "n": "淨留存率", "unit": "%", "pct": true, "chart": "line", "desc": "怎麼看這個指標" },
            { "k": "tcv", "n": "當季成交 TCV", "unit": "百萬美元", "dec": 1 } ],
  "quarters": [ { "q": "1Q26", "customers": 1007, "nrr": 124.0, "tcv": 1500.2 } ] }
```
`chart` 給 `"bar"` 或 `"line"` 才畫圖；`pct` 以 % 顯示；`dec` 小數位；`zero` Y 軸從 0 開始。沒揭露填 `null`。

### `glossary[]`（選用）
`[["名稱", "English", "說明", "公式"]]`，會接在通用小辭典後面。

## 舊格式
台積電用 `tsmc-legacy`（月營收百萬元、資本支出十億元等），由 `assets/adapters.js` 轉成標準序列；新公司一律用 v1，不要再新增格式。若真的需要新格式：在 `ADAPTERS` 加一個函式（約 15 行）、在 `tools/validate.py` 的 `SCHEMA_CHECKS` 加核對，其他都不用動。

## 本益比相關欄位（2026-11 新增）

```
 data/<代號>.json  quarters[].eps ─┐
 data/<代號>.json  quarters[].rd  ─┼─► tools/pe.py ─► valuation（建置時算出，放進頁面資料，不存檔）
 data/prices/<代號>.json          ─┘
   monthly[]  每月最後交易日收盤價（GitHub Actions 寫）
   forward[]  每月分析師預估快照（GitHub Actions 寫，不回填）
```

### `quarters[].rd` / `rdB`（財報公布日）
- `rd`：`YYYY-MM-DD`，那一季 EPS 第一次公開的日期；讀不到填 `null`，並在 `notes.unavailable` 加「待確認：<季度> 的財報公布日（rd）：原因」。最新一季不可為 `null`。
- `rdB`：`f` 10-Q／10-K 申報日（較晚、偏保守）、`p` 財報新聞稿日、`c` 公司法說會日、`t` 證交所 BWIBBU 財報生效日。
- 依季度遞增；與由 `fiscalYearEnd` 推得的季度結束日相差 5～120 天（`validate.py` 檢查）。台積電的 `quartersEarly` 不加。

### `data/prices/<代號>.json`
```json
{"symbol":"AAPL","currency":"USD","source":"Yahoo Finance …","fetched":"2026-11-12",
 "monthly":[{"m":"2026-10","d":"2026-10-30","c":123.45,"x":"twse"}],
 "forward":[{"m":"2026-11","asOf":"2026-12-02","fy1End":"2027-09-25","fy2End":"2028-09-25","eps1":8.1,"eps2":9.0,"n1":30,"n2":28}]}
```
- `c`：分割調整後、不含股利調整的收盤價；`c:null` 必須有 `why:"待確認：…"`。`x:"twse"` 表示已對證交所收盤價核對（差 ≤ 0.5%）；`x:"tpex"` 表示已對櫃買中心收盤價核對（上櫃股票）。
- `forward[]`：`why` 有值代表那個月沒有可用預估（待確認）；有數字的一旦寫入不再覆寫；標待確認的在月底後 10 天內每一班都會再試。`eps2:null`（`n2` 也是 null）表示月底剛好年度結束（差 7 天內）：Yahoo 要等第四季財報公布才換年，這時它的「下年度」就是未來 12 個月，存成 `eps1`，本益比直接用這一年。數字只是格式範例，不是真實股價。

### `companies.json` 的 `price`
`{"yahoo":"AAPL","from":"2008-10","currency":"USD","twse":"2330"}`（`twse` 只有上市台股填；上櫃股票改填 `tpex`）；未上市填 `null`。

### valuation（`tools/pe.py` 輸出）
`monthly[] = {m,d,c,eps4,pe,why,ntm,fpe,fwhy,few}`；`why`：`loss` 近四季 EPS ≤ 0、`short` 已公布未滿四季、`missing` EPS 或公布日待確認、`price` 股價待確認。
`stats = {latest, med5, med10, pct10, fpeLatest, …}`：中位數與百分位只用有本益比的月份；少於 12 個月不算中位數、少於 24 個月不算百分位。
預估本益比：`NTM = w×eps1 + (1−w)×eps2`，`w = min(fy1End − 月底, 365) ÷ 365`；`NTM ≤ 0` 不計算；分析師少於 3 人照算但標「預估人數少」。

## 每日排程狀態（2026-11 新增）

```
 events[]（data/<代號>.json，公布日）──┐
 data/sec-feed.json（Actions 每天寫）──┼─► python3 tools/daily.py ─► 今天的工作清單
 data/calendar.json（狀態檔）──────────┘
```

`data/calendar.json`：`{"version":1,"lastRun","lastSuccess","companies":{"<代號>":{"state","target","tries","since","flashDate","note"}}}`。沒有紀錄的公司＝`waiting`。

| state | 意思 | 下一步 |
| --- | --- | --- |
| `waiting` | 沒有進行中的事 | 公布日隔天進入快報 |
| `flash` | 快報完成（書面數字、財測已上線，標「初版」） | 補完：電話會議重點、一頁總結定稿 |
| `completed` | 補完完成 | 核對：10-Q／XBRL，解除待確認；完成後 `set <代號> verified` 回到 `waiting` |
| `stuck` | 連續 5 次沒成功 | 停止自動重試、首頁標待更新、每日回報置頂，等使用者說「繼續 <代號>」 |

只用 `tools/daily.py`（`set`／`try`／`done`）改這個檔案，不手改。`companies.json` 每家有 `tz`（公布時區 US／TW／KR…），美股另有 `cik`（SEC 申報清單用）。

### `data/sec-feed.json`
`{"fetched","companies":{"<代號>":{"earnings8k":[{date,acc,doc}],"periodic":[{date,form,period,acc,doc}],"major":[…]}}}`：最近 3 筆 8-K Item 2.02（財報新聞稿）與 10-Q／10-K 申報，由 `.github/workflows/sec-feed.yml` 每週二至六 07:05（台北）寫入，Claude 不手填。已實測 GitHub Actions 讀得到 data.sec.gov（容器內讀不到）。

`major[]`（2026-12 起，規則唯一出處 `tools/major.py`）＝最近 120 天財報以外的重要申報：`{date, form, item?, kind, label, who?, high, quote?, url, acc, doc, unread?}`
- `kind`：`exec` 高階主管異動（8-K 5.02）、`auditor` 換會計師、`nonreliance` 財報不可再依賴、`bankruptcy`、`listing` 下市通知、`late` 延後申報（NT 10-Q／K）、`controls` 季報年報裡公司對揭露控制的結論
- `high:true` 才會出現在首頁、個股頁與每日摘要 ⑫。`exec` 要讀到「執行長／財務長 離任、任命或復職」那一句才是 true；`controls` 要讀到「not effective」才是 true。`quote` 是原文那一句（查證用）
- `unread:true`＝這次沒讀到原文，不判斷，下次再讀。台股、韓股、ASML（交 6-K）沒有這些資料
- 處理完的定義：該公司 `milestones[].src` 含同一個申報編號，或 `data/calendar.json` 的 `majorDone` 有它（`daily.py major-done`）

## 一頁季度摘要、財測歷史、市場預期（2026-11 新增，階段 2）

```
 公布日隔天（快報）          補完（1～3 天內）            核對（10-Q 出來後）
 ───────┬──────────────────┬──────────────────────────┬─────────────────────
        ▼                  ▼                          ▼
 summary.status="flash"   summary.status="final"      解除 notes.unavailable
 成績單、展望（書面）     ＋管理層說法、問答（口頭）   的待確認
 頁面標「初版 MM/DD」     頁面標「定稿 MM/DD」
```

### 四種來源標籤（每一句都要標，驗證會擋）
| tag | 名稱 | 意思 | 附帶要求 |
| --- | --- | --- | --- |
| `w` | 書面 | 申報文件或公司新聞稿 | 可附 `src:{n,url}` |
| `o` | 口頭 | 電話會議上講的 | **必附** `src:{n,url,speaker}`（逐字稿連結與發言人） |
| `e` | 分析師預估 | 市場共識 | 附快照日；只能用事前快照（`data/consensus/`），不可事後補 |
| `v` | 觀點 | Claude 的判斷，不是事實 | 不附來源；風險、論點燈號都用這個 |

口頭內容只放 `summary`（`mgmt`、`qa`、`outlook.items`），**不寫進 `guidance`（書面財測欄位）、不參與核對**。只摘要、不整段照抄，重要原話最多引一兩句。讀不到逐字稿：`pending` 寫「待確認：逐字稿尚未取得」，不用新聞報導代替。

### `summary`（只放最新一季；每家公司一份）
```json
"summary": {
  "q": "3Q27", "status": "flash|final", "flashDate": "2026-11-18", "finalDate": null,
  "headline": { "t": "一句話結論", "tag": "w" },
  "scorecard": [ { "k": "rev|gm|om|eps", "guideLabel": "下一季營收",
                   "cons": { "v": 109006.8, "snap": "2026-11-16", "n": 44, "basis": "調整後", "actualAlt": null } } ],
  "scorecardNote": "口徑說明",
  "outlook": { "dir": "up|flat|down|na", "items": [ { "t": "…", "tag": "w" } ] },
  "mgmt": [ { "t": "…", "tag": "o", "src": { "n": "逐字稿來源", "url": "https://…", "speaker": "CFO" } } ],
  "qa":   [ { "q": "分析師最在意的問題", "a": "回答摘要", "tag": "o", "src": { … } } ],
  "risks": [ { "t": "…", "tag": "v" } ], "next": "下一季要看什麼（觀點）",
  "pending": [ "待確認：逐字稿尚未取得" ]
}
```
- 「實際」直接讀 `quarters[]`；「公司上季財測」由程式從 `guidanceHistory` 找 `period == q` 的項目，**不用手填**；「市場預期」`cons` 從 `data/consensus/<代號>.json` 的快照抄，`snap` 必須是檔案裡存在的日期且不晚於 `flashDate`，`v` 的單位和 `quarters` 一樣（營收百萬）。
- 口徑：Yahoo 的 EPS 預估 `epsBasis` 是 `normalized`（調整後／非 GAAP）或 `gaap`。網站 EPS 是 GAAP 稀釋，所以 `normalized` 時要在 `cons.actualAlt` 填公司公布的非 GAAP EPS（新聞稿來的）來比，`basis` 寫「調整後」；沒有非 GAAP 數字的公司才直接比 GAAP，並在 `scorecardNote` 寫明。營收沒有口徑問題。
- 下一次財報進來時：把舊的 `summary` 精簡成 `{q,status,flashDate,finalDate,headline}` 放進 `summaryHistory[]`（由舊到新），再寫新的 `summary`。舊季度不回補。

### `guidanceHistory[]`
公司每次發布新財測時，**先把舊的整份 `guidance`（`issued`＋`items`）原封不動 append 進 `guidanceHistory`，再寫新的 `guidance`**。由舊到新排序，且每筆 `issued` 早於目前 `guidance.issued`。從 2026-11 開始累積，不回補更早的（資料檔原本只存最新一份，舊的已經找不回）。

### `data/consensus/<代號>.json`（GitHub Actions 寫，Claude 不手填）
`{"code","snapshots":[{date,period,epsAvg,epsLow,epsHigh,epsN,epsBasis,revAvg,revLow,revHigh,revN,cur}]}`。`tools/consensus.py` 每週二至六 07:40（台北，`consensus-daily.yml`）在「財報公布日前 14 天內」存一張；公布日（台北時間）當天早上為止。營收是原幣「元」（不是百萬）。舊快照不改、不補、不用今天的預估填過去。公司還沒公布但資料沒更新、或已有更新的 8-K Item 2.02 時不拍。分析師少於 3 位照存，頁面標「預估人數少」。已實測 Yahoo 有當季（`0q`）預估。

## 論點卡 data/thesis/<代號>.json
- `status`：`draft`（Claude 草稿；2026-11-25 起也放進頁面，標「草稿・待 ZL 確認」）／`approved`（ZL 確認）。巴菲特檢查表、每日估值門檻、估值訊號、每日回報燈號只用 approved；approved 的每個 `metrics[].by` 必須是 `"ZL"`（validate 會擋）。
- 欄位：`oneLiner`、`metrics[{k,name,op,thr,group,role,note,by}]`（k 為 tools/thesis.py 認得的指標）、`warnWhen`（季度警示）、`breakWhen`（論點破了，結構性）、`risks[]`、`history[]`。
- `role`：`core`（預設）／`aux`（輔助觀察，成長要配上報酬率才有價值）。aux 燈號照算照顯示，但論點破了、今天該看什麼、每日摘要的「體質轉差」只看 core；lights-log 的 `g` 欄 aux 記為 `aux`。
- `warnWhen`＝黃燈先觀察，不是賣出理由；`breakWhen`＝結構性條件（ROE 連續下滑、毛利率三年累計下滑超過 5 個百分點等），才需要重新考慮持有。頁面另外顯示程式算的「結構檢查」三項事實（`buffett.structure`）。
- 燈號 g／y／r／n 由 `python3 tools/thesis.py` 依最新資料算出，不手填；每日排程用 `--record` 把燈號變化寫進 history 並在回報提及。
- 新增公司：先寫 draft，等 ZL 確認再改 approved。

### 論點卡的分類與規則（2026-11-12 定案）
- 卡片 `type`：compounder（穩健複利，**要通過十年紀錄資格**：`buffett.record.tenYearOk`，validate 會擋）／growth（高成長）／cyclical（循環股）／turnaround（轉機／早期）／option（選擇權：還沒有穩定獲利，買的是一個可能性）；`caveat` 是固定加註（循環股：「綠燈代表景氣在上半場，不代表便宜或安全」；特斯拉：只檢查汽車與能源本業）。
- 每個指標有 `group`：`biz`（體質）或 `val`（估值）；卡片分兩區顯示，`breakWhen` 只引用體質指標。`by`：體質門檻 `ZL`；`analyst`（分析師建議，ZL 可改；估值門檻與分析師調整過的門檻都用它）。
- 新指標 key：`revYoyQ`（單季營收年增）、`gmQchg`（單季毛利率減前一季，百分點）、`eySpread`（盈餘殖利率減十年期公債，百分點；TWD 用台灣、USD 用美國，其他幣別算不出來）。compounder 與 cyclical 的估值區放 `eySpread >= 0`；compounder 與 growth 的體質區以 ROE（`roe >= 15`）或 ROIC 為第一個核心指標；只有 compounder 的 `revYoy` 降為 aux。
- 指標數量 3～8 個（核心與輔助合計）。
- 估值門檻：本益比上限＝A、B 取低者（A＝近五年月本益比中位數，若 本益比÷g<1 放寬到 75 百分位；B＝g×1.5 高成長／g×2.5 穩健複利；g＝3、5 年 EPS CAGR 取低者、上限 25%）；循環股用 EV/Sales ≤ 近五年 75 百分位；轉機／早期不放估值指標。


## 公司分析 data/analysis/<代號>.json（2026-11-17 新增）

個股頁標題「XXX 財報追蹤板」正下方的「分析結論」區塊（assets/analysis.js）。平常只顯示結論＋重點，按 more 展開全文。
由 `.claude/skills/long-term-company-analysis/` 產生，財報補完後每日排程自動寫（docs/schedule/analysis.md）。**整份是觀點**，數字只能來自本站資料（財報、公司公告），新聞標 `m`（媒體，待確定）。

```
{ "code": "tsmc", "q": "3Q26",                  // 分析的是哪一季（必須是資料裡有的季度）
  "date": "2026-11-17", "mode": "快評",          // 快評／深度／快評（電話會議待補）
  "skill": "long-term-company-analysis v10.1",
  "verdict": "不動",                             // 不動（預設）／加碼／減碼／觀察／太難，跳過（五選一；舊字樣「續抱」只允許出現在 history）
  "reason": null,                                // 選填：減碼必須是 "A"（護城河壞了）／"B"（管理層變了）／"C"（貴到離譜而且有更好的去處）；太難，跳過必須是 "filters"；其他結論 null
  "conclusion": "一句話結論",
  "points": [ {"t": "重點，可用 **粗體**", "tag": "w|o|e|v|m"} ],   // 3～7 點；w 書面 o 口頭 e 分析師預估 v 觀點 m 媒體
  "verify": ["下一季要驗證的事"],                 // 1～3 點
  "full": "完整分析（Markdown：標題、清單、表格、``` ASCII 圖）",
  "pending": ["待確認：…"],
  "history": [ {"q","date","verdict","conclusion"} ] }   // tools/analysis_save.py 自動接上，不手寫
```
- 存檔一律用 `python3 tools/analysis_save.py <代號> <新分析.json>`（舊結論自動收進 history、跑核對）。
- **不能出現「作者」、作者的預測或作者觀點檔內容**（repo 公開；作者觀點是付費文章轉述，只放專案資料夾的完整版）。validate 會擋。
- 最新一季比 `q` 新時，頁面自動標「最新一季尚未分析」。
- 首頁「公司」表格點 ▸ 展開（或「全部展開」）時，展開列最下方顯示結論＋重點；首頁只帶精簡欄位（`q/date/mode/verdict/conclusion/points`，見 build.py `HOME_ANALYSIS`），不帶 `full`。「看完整分析 →」連到 `<公司>/#analysis-full`，個股頁會自動展開全文。

## 公司簡介 data/profile/<代號>.json（2026-11 新增）

首頁公司列表點 ▸ 展開的「主力產品／解決什麼痛點／護城河」。不參與任何計算。

```
{ "code": "nvda", "status": "draft" | "approved", "updated": "YYYY-MM-DD", "updatedBy": "…",
  "src": { "n": "NVIDIA FY2026 10-K 第 1 項 Business", "url": "…", "date": "YYYY-MM-DD" },
  "products": [ { "n": "產品名", "d": "一句話" } ],   // 書面：依年報業務章節
  "pains":    [ "客戶的問題 → 公司怎麼解決" ],       // 書面
  "claims":   [ "公司自述的競爭優勢" ],               // 書面
  "moat":     [ "Claude 的判斷（含風險）" ],          // 觀點
  "mix":      { "period": "FY2026（…）", "unit": "百萬美元", "total": 0,     // 書面：最新年度申報的部門營收；
                "items": [ { "n": "資料中心", "v": 0 } ],                   // 有 segments 的公司（以及台積電、PLTR）不用填，首頁自動用季度資料
                "src": { "n": "…", "url": "…" }, "notes": [] },
  "notes":    [ "待確認：…" ] }
```
草稿也會顯示，但標「草稿・待 ZL 確認」。營收比例來源順序：segments（近四季）→ 台積電 hpc/sp、PLTR gov/com → profile.mix（全年）。年度申報出來時由每日排程更新（docs/SCHEDULE_PROMPT.md 最後一節）。數字只能寫在年報裡讀到的，並註明出處。

## 每日收盤價 data/daily/<代號>.json（2026-11-18 新增）
只由 GitHub Actions `prices-daily` 寫入（`tools/prices_daily.py`），Claude 不手填。
```
{"symbol":"NVDA","currency":"USD","source":"Yahoo Finance 日線 Close…","fetched":"2026-11-18T22:15Z",
 "rows":[["2026-11-17",204.64],…],            # 近 5 年收盤價（上市未滿 5 年從上市月起）；還沒收盤的當天不收；核對不過的那天是 null
 "check":{"d","ok":true|false|null,"src":"證交所","note":"…"} | null,   # 只有台股有（最新一天對官方收盤價，差 >0.5% → null）
 "calc":{"latest":{d,c,prevD,prevC,chg,hi52,lo52,fromHi,pe,eps4,q,med5,vsMed5,fpe,ntm,fSnap,few,mcap,shQ,shLatest,ps,evS,fcfY,
                   caps:[{k,name,op,thr,now,room,px,ok}],why:{…},
                   inp:{sh,rev,debt,cash,fcf}},     # 近四季營收與自由現金流、期末股數／有息負債／現金（百萬）；只給「股價試算」用
         "series":[[d,c,pe],…]}}             # 由 tools/daily_calc.py 公式算出，頁面只顯示
```
個股頁「股價試算」（`assets/whatif.js`）用同一套公式換一個股價再算一次，只在瀏覽器裡算、不存檔；公式改了要兩邊一起改，共用案例是 `tools/tests/whatif_cases.json`（重產：`python3 tools/tests/test_whatif.py --write`）。
公式見 `tools/daily_calc.py` 開頭。市值的股數用「最近一季有公布期末流通股數」的季度（`shQ`；不是最新一季時 `shLatest:false`，頁面會標出）。
`build.py` 建置時用現在的財報再算一次放進頁面（`D.daily`）當備援；頁面打開時讀 `D.dailyUrl`，兩者取較新的。


## buffett（建置時算，不存檔）
`tools/buffett.py` 在 build.py 算完 valuation／health／thesis 後呼叫，放進 `data["buffett"]`（個股頁 `assets/buffett.js` 讀它；首頁只帶 `type` 與精簡的 `ey`，見 build.py `HOME_KEYS`）。公式與觀念對照見 `docs/BUFFETT_MUNGER.md`。
```
buffett = { type, currency,
  ey:       { ey, pe, m, bond:{v,d,name,src,url}|null, ref|null, spread, series:[[月份, 盈餘殖利率, 公債, 差]], why, bondWhy },
  tenYear:  [{q, eps, epsYoy, roe, roic, gm, npm, fcfNi, capexNi, netDebtNi, bvps, why:{}}],   // 年度點：從最新一季往回每四季一點，最多 11 點
  summary:  { roeOk:{ok,n,of}, roeOk40, epsUp:{up,n}, lossYears, years, bvCagr5, roeTrend3, roicTrend3, gmChg3 },
  buyback:  { rows:[{q, buyback, avgPe, nMonths, med5, where, from, to}], shChg5, buybackYield },
  retained: { kept, ni20, div20, noDiv, preDivQ, mcapNow, mcap0, mcapChg, ratio, m0, mNow, why },
  vsIndex:  { index, rows:[{years, stock, index, diff}], why },        // USD→標普 500、TWD→臺灣加權股價指數，不含股息；EUR／KRW 算不出來
  implied:  { assume, pe, g:{"15","20"}, epsCagr5, why },
  normPe:   { normPe, avgEps, n, why },
  quality:  { q, npm, capexNi, fcfNi, debtYears, netDebtYears, bvCagr5, payout, why:{} },
  owner:    { q, sbc4, rev4, fcf4, fcfRate, sbcRev, fcfSbc, fcfSbcRate, oeYield, bond, oeSpread, sbcRev5med, n5, have, series:[[q, sbcRev, fcfSbcRate]], why:{}, approx },
  structure:{ basis:"roe"|"roic", down3, down3Why, roeDown3, roicDown3, gmDown3, gmChg3, lossNow },
  record:   { quarters, lossYears10, roe40:{ok,n,of}, tenYearOk, why:[] } }
```
- 算不出來的值是 `null`，`why` 是原因代碼（missing／neg／short／noprice／loss／noisy／norates／nobond／noidx／nodps／nosbc），前端 `assets/buffett.js` 轉成中文。
- 回購期間對月份：以該季名目期末日（`fiscalYearEnd`）所在月份為終點，期末日在 15 日（含）以後算當月、14 日以前算前一個月，往前數 12 個月；有本益比的月份少於 6 個不算。
- 保留盈餘測試的股利＝每季 `dps × shOut`；公司從來沒有 `dps` 值（欄位全空）而且 `notes.unavailable` 沒有提到股利時，視為不配息、股利當 0 並標 `noDiv`；欄位全空但 `notes.unavailable` 寫了「每股股利」（有配息、本站沒收錄，例如台達電、萬潤、三星）→ 算不出來（`nodps`），不把股利當 0；近 20 季裡「第一個有值的 `dps` 之前」連續的 null，視為當時還沒開始配息、股利當 0，輸出 `preDivQ`（幾季），頁面寫「x 季以前尚未配息，股利當 0」（例：Alphabet）；第一個有值之後又出現 null → 缺資料，整項算不出來（例：Meta 的 3Q26）；那幾季被 `notes.unavailable` 列為「待確認」，或說明明寫股利未收錄 → 也算不出來，不當 0。
- 股票酬勞與業主盈餘（`owner`，近似）：`sbcRev`＝近四季 `sbc` ÷ 近四季營收；`fcfSbc`＝近四季自由現金流 − 近四季 `sbc`；`fcfSbcRate`＝`fcfSbc` ÷ 營收；`oeYield`＝`fcfSbc` ÷ 最新月底市值（扣股票酬勞後現金流殖利率），`oeSpread`＝`oeYield` − 該幣別十年期公債。最新一季的 `sbc` 常要等 10-Q 才有：最新算不出來時往前退最多兩季，`q` 標明用的是哪一季。`sbcRev5med`＝近 20 季近四季 `sbcRev` 的中位數（至少 8 季）。這是業主盈餘的近似：財報沒有拆維持性與成長性資本支出，所以全部資本支出都扣。論點卡可用的 key：`sbcRev`、`fcfSbcRate`（`tools/thesis.py`，與 `owner` 同一個函式 `sbc_series`）。
- 結構檢查 `structure.down3`：論點卡核心指標有 `roic` 而沒有 `roe` 的卡用 ROIC，其餘用 ROE，`basis` 標明；`roeDown3`、`roicDown3` 兩個都給。
