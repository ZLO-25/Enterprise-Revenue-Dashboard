# 企業財報追蹤板：給 Claude 的專案規則

全程用繁體中文。說明要讓使用者能拿去教別人：先用自己的話重述目標，多用 ASCII 圖。

## 觸發句
使用者說「加入新公司：XXX」「新增公司 XXX」「add new company: XXX」（可一次多家）時：
照 [`docs/NEW_COMPANY_PROMPT.md`](docs/NEW_COMPANY_PROMPT.md) 的「完整模板」執行，等同使用者貼了整份模板並填了公司名稱。

## 資料誠實規則（所有工作都適用，包含每日排程）
- 每個數字都要能追到來源（主管機關申報文件或公司公告），而且真的讀到那個數字。
- 讀不到、算不出來、來源對不起來的數字：填 `null`，在 `notes.unavailable`（台積電、PLTR 舊格式則寫進回報）加一行，以「待確認：」開頭說明哪一季、哪個欄位、為什麼。
- 不估計、不內插、不從記憶補數字。
- 內容分四種來源，頁面每一句都要標：書面（申報文件、新聞稿）、口頭（電話會議；2026-11 起允許收錄，必附逐字稿連結與發言人，只摘要，不寫進書面財測欄位、不參與核對）、分析師預估（只能用事前快照，不回補）、觀點（Claude 的判斷）。讀不到逐字稿寫「待確認：逐字稿尚未取得」，不用新聞報導代替。
- 只有媒體報導、公司未證實的事件：`unc:1`，`note` 以「待確定：」開頭。
- 寫重大事件（換人、調查、併購）前先查之後有沒有後續申報；說明「原因」要先重現或讀到原始資料，沒有就寫「待確認」。
- `python3 tools/validate.py` 沒過就不發佈；不可以為了通過核對去改數字或放寬核對。

## 本益比與股價（新增）
- 股價檔 `data/prices/<代號>.json` **只由 GitHub Actions（prices-monthly）寫入**，Claude 不手填、不修改。本益比與預估本益比**不存檔、不手填**，由 `tools/pe.py` 在建置時算出。
- 每個季度都要有 `rd`（那一季 EPS 第一次公開的日期）與 `rdB`；讀不到填 `null` 並在 `notes.unavailable` 寫「待確認：<季度> 的財報公布日（rd）：原因」，不可用季度結束後幾天推算。
- 每日收盤價 `data/daily/<代號>.json` **只由 GitHub Actions（prices-daily）寫入**（每天多班、含重試；財報季度更新 push 後會自動重算）。裡面的每日本益比、市值、P/S、EV/Sales、距估值門檻都是 `tools/daily_calc.py` 的公式算的，Claude 不手填、不重算、不需要觸發。Yahoo 漏掉已存過的日期時沿用存檔（檔內 `kept`）；已經被蓋掉的用 prices-daily 的 `restore_from`（舊提交編號）由 Actions 補回。首頁「本益比（今日）」欄讀的摘要 `data/daily/_pe.json` 也只由 prices-daily 寫（抄各檔 calc.latest；讀不到時用建置時的值）。
- 個股頁「股價試算」（`assets/whatif.js`，ZL 2026-12-11 要的）：只在瀏覽器裡換股價重算，不存檔、不進燈號／訊號／提醒，頁面標「試算，不是預測」。`tools/daily_calc.py` 的公式改了要同步改它，共用案例 `tools/tests/whatif_cases.json` 兩邊都要過。
- 個股 K 棒 `data/kbar/` **只由 GitHub Actions（prices-daily，`tools/kbar_update.py`）寫入**，AES 加密（密碼與期貨共用 `FUTURES_PASSWORD`），Claude 不手改、不手填、不在本機產生。
- 期貨盤中 K（`futures/intraday/` 頁，[`docs/INTRADAY.md`](docs/INTRADAY.md)）：資料在獨立分支 `intraday-data`，**只由 GitHub Actions（futures-intraday，`tools/intraday_update.py`）寫入**，加密，Claude 不手改、不在本機產生。關鍵價位只在 `assets/levels.js` 算，網頁與碰價通知共用。
- ETF（`etf/` 頁，[`docs/ETF.md`](docs/ETF.md)）：清單 `data/etf/config.json` 由 Claude 維護；`data/etf/latest.json`、`data/etf/daily/` **只由 GitHub Actions（prices-daily 的 `tools/etf_update.py`）寫入**。
- VIX（恐慌指數）每日收盤 `data/market/vix.json` **只由 GitHub Actions（prices-daily 的 `tools/vix_update.py`）寫入**（Cboe 官方每日檔與 Yahoo ^VIX 取較新者、互相核對）；首頁「市場情緒」那一行直接讀它，區間說明標「教學」。全部歷史收盤與 20 日平均的 `data/market/vix-history.json`（走勢圖用，歷史只增不減）同樣只由 Actions 寫，Claude 不手填、不修改。總經儀表板的 VIX 另外來自 FRED，用來算方向燈。
- 首頁「市場大事」`data/market/news.json` 是 Claude 維護的（每日檢查 ⑬ 與每週新聞），**只用 `python3 tools/daily.py market save` 寫**（`tools/market_news.py` 把關：最多 5 則、來源必填、不寫買賣建議）；規則在 `docs/SCHEDULE_PROMPT.md`「⑬ 市場大事」。
- 預估本益比（分析師預估）只有每月快照，**不回填**；它是網站上唯一不是財報／公司公告的數字，一律標「分析師預估」。

## 常用指令
```
python3 tools/validate.py       # 核對設定與所有啟用中的公司
python3 tools/build.py          # 產生網站與合併版 Artifact（dist/artifacts/all.html）
python3 tools/new_company.py …  # 新增公司腳手架（本益比需要 --yahoo/--price-from 或 --no-price）
python3 tools/pe.py             # 本益比計算的固定測試案例
python3 tools/daily_calc.py     # 每日估值公式的固定測試案例
python3 tools/prices_update.py --check  # 股價是否已到最新（只有 GitHub Actions 會真的抓）
node --test tools/tests/levels.test.js   # 期貨關鍵價位的固定測試案例
python3 tools/daily.py          # 每日排程今天的工作清單與狀態（set／try／done 改 data/calendar.json）
python3 tools/daily.py story    # 各公司核心故事線與類別（寫 milestones 前先對；屬於故事線的事件 cat 用 story.cats）
python3 tools/daily.py brief    # 每日排程的一頁摘要（清單＋股價＋論點卡轉差＋本益比＋今天要讀哪些附件）
python3 tools/daily.py inbox [代號]      # SEC 收件匣：Actions（daily-prep）預抓的財報新聞稿 data/inbox/<代號>/pr-*.txt＋XBRL 核對表（快報、核對先看，tools/sec_inbox.py）
python3 tools/daily.py catchup        # 週日排程最後一步：每日檢查有缺跑或積壓時，說要不要補觸發
python3 tools/daily.py major-done <申報編號> --note "原因"   # 重大申報看過、不用寫進時間軸
python3 tools/daily.py macro          # 總經一週摘要：換燈、觀念提醒的新增與消失、警訊計數、資料健康（每週日排程用；只讀檔，tools/macro_brief.py）
python3 tools/daily.py trend-facts    # 世界趨勢月報的事實表（網站財報數字一頁，tools/trend_facts.py）
python3 tools/company_brief.py <代號>  # 分析用的公司一頁摘要（不要整份讀 data/<代號>.json；含巴菲特＋蒙格檢查表摘要）
python3 tools/buffett.py <代號>        # 檢查表指標（盈餘殖利率對公債、十年成績單、回購、保留盈餘、股票酬勞與扣酬勞後現金流…）原始輸出
python3 tools/bs_merge.py --only sbc <代號>…   # 把 data/bs-raw/ 的股票酬勞（sbc）單獨合併（SEC 抓取要用 GitHub Actions 的 bs-fetch，field 填 sbc；非 SEC 公司加 --no-source）
python3 tools/f13_check.py     # 13F 資料檢查（總值、列數、CUSIP 對照；只讀 data/13f，Actions 抓完會跑）
python3 tools/capex_chain.py    # AI 資本支出鏈：四家雲端大廠資本支出合計（日曆季）與賣方營收年增率，印最近 8 季；另印每家與每層的 3／5／10 年資本支出趨勢（近 4Q 年化，單一計算處）
python3 tools/tw_sbc.py <tw-raw 分支的 raw/<股票代號>/fs> <代號>   # 台股股票酬勞：讀現金流量表「股份基礎給付酬勞成本」產生 data/bs-raw/ 提案，再跑上一行合併（報表沒列這一行不當成 0）
```

## 合併 PR 的規則
- CI 每天也會對主分支跑一次（健康頁「主分支每日測試」），因為每日資料直接進 main、不經過 PR。
- **合併前必須看到 CI（`.github/workflows/ci.yml`）是綠燈**：資料核對、建置、單元測試、JavaScript 語法、瀏覽器冒煙測試。CI 紅燈就先修，不可略過。
- 合併後刪除該 PR 的分支（PR 頁面可 Restore branch）。保留清單：`sec-raw`、`tw-raw`（Actions 的原始資料）、`intraday-data`（期貨盤中 K 的累積存檔，刪了 60 天以前的 30 分 K 救不回來）、`rollback/*`、`shadow/*`、`pr-shots-*`。注意：這個雲端環境的 proxy 不允許刪分支，要請 ZL 在 GitHub 刪，或把 repo 設定「合併後自動刪除 head 分支」打開。
- 單元測試放在 `tools/tests/`（`python3 -m unittest discover -s tools/tests`）；新增邏輯要附測試。

## 到價提醒（alerts）
- 說明在 [`docs/ALERTS.md`](docs/ALERTS.md)。`data/alerts/rules.enc.json` **只由 Cloudflare Worker（`worker/`）寫入**，`data/alerts/state.enc.json` **只由 GitHub Actions（alerts-daily，`tools/alerts.py`）寫入**，皆為加密檔，Claude 不手改、不手建、不在本機產生；`data/alerts/config.json`（小幫手網址）由 alerts-worker-deploy 寫。
- Actions log 不可印代號、價格、金鑰（公開 repo）；ntfy 內容不可含價格。Gmail 每天寄每日行情報告（含提醒），ntfy／Telegram 只在有到價時發。
- 新增通知管道或改信件內容要同步改 `tools/tests/test_alerts.py`；到價判斷改了要同時改 `tools/alerts.py` 與 `assets/alerts.js`，共用案例在 `tools/tests/alerts_cases.json`。

## 大師持股（13F）
- 說明在 [`docs/F13.md`](docs/F13.md)。`data/13f/config.json`（經理人、tracked 的 CUSIP 對照）由 Claude 維護；`data/13f/<id>.json`、`latest.json`、`by-company.json` **只由 GitHub Actions（f13-quarterly，`tools/f13_fetch.py`）寫入**，Claude 不手填、不修改。
- 13F 只是參考（落後最多 45 天、只有多單），不進論點卡、估值門檻與每日檢查。本站公司只認 config 的 CUSIP 對照，不用名稱猜；CUSIP 要看過申報原文確認才填。issue「13F 大師持股檢查：有問題」照 `docs/F13.md` 的「有問題時」處理。

## 每日準備與系統健康
- GitHub 排程固定晚 4～6 小時、每個工作一天只跑 1～3 次（實測 2026-11），加備援班沒用。每日檢查用 `python3 tools/daily.py brief --wait-prep` 手動觸發 Actions 的 `daily-prep`（SEC 清單、預估快照、叫醒股價與期貨、算健康狀態）並等它做完。
- 重大申報監看：`tools/major.py`（由 `sec_feed.py` 呼叫，只由 Actions 跑）看換執行長／財務長、換會計師、財報不可依賴、延後申報、內控無效，寫進 `data/sec-feed.json` 的 `major[]`；首頁與個股頁直接讀，摘要 ⑫ 列出還沒寫進 milestones 的。判斷規則改了要同時改 `tools/tests/test_major.py`。
- SEC 收件匣：`tools/sec_inbox.py`（只由 Actions 的 daily-prep 跑）寫 `data/inbox/`（新聞稿文字＋XBRL 核對表）並重算 `data/bs-raw/`；只是「準備」與「核對」，不自動改 `data/<代號>.json`。
- 所有自動工作登記在 `data/status/jobs.json`（頻率、做法、重試；Claude 維護，文字照 workflow 與程式實際寫的）；新增 workflow 或 Claude 排程要同時登記，`tools/tests/test_jobs.py` 會擋。重試用 `tools/retry.sh <次數> <第一次等待秒數> <指令…>`。
- 系統健康：`python3 tools/status.py` → `data/status/latest.json`（只由 Actions 寫，網站「系統健康」頁讀它）；紅燈才開 issue。「有跑但其實壞掉」也要亮：資料是空的、跑到時間上限被取消、沒設通知管道、issue 開著沒處理。新增檢查時看**資料內容**，不要只看 workflow 有沒有成功。新的抓取程式要有四樣：總時限、抓到空的算失敗、沿用舊資料並標日期、健康頁一列。估值門檻被穿越的訊號：`tools/signals.py` → `data/daily/_signals.json`（只由 Actions 寫）。

## 總經儀表板（macro/）
- 說明在 [`docs/MACRO.md`](docs/MACRO.md)。指標清單、四階段對照表、外部連結在 `data/macro/config.json`（Claude 維護）；`data/macro/latest.json` **只由 GitHub Actions（macro-weekly，`tools/macro_fetch.py`）寫入**，Claude 不手填、不修改；美元・利率・通膨對照圖的 `data/macro/overlay.json` 同樣只由 macro-weekly（`tools/macro_overlay.py`）寫。daily-prep 平日每天叫醒它一次，18 小時內沒抓過就重抓（2026-11-22 起，日資料才不會落後好幾天）。
- 愛榭克（Izaax）的判讀來自書摘、他本人的公開文章、分享會聽眾筆記與讀書筆記（他部落格要登入的文章沒有讀、不引用）：頁面標「整理，不是原話」，不可用引號假裝引述、不可補來源裡沒有的門檻。每一則「他怎麼想」（`concepts`）都要指到 `about.sources` 的出處；本站自己的說明標「教學」。這一頁不判定現在是哪個景氣階段。
- 觀念提醒（`reminders`）成立與否、警訊計數、基期、停更與連結失效，全部只在 `tools/macro_fetch.py` 算（Actions 跑），頁面只畫。方向燈門檻在 `config.json` 的 `light`。長期運作的檢修表在 `docs/MACRO.md`。
- 「AI 資本支出鏈」由 `tools/capex_chain.py` 在建置時用各公司財報加總，不存檔；缺一家就留空標待確認。

## 文件
- `docs/BACKLOG.md` 還沒做的改善、等 ZL 決定的事、「新建議該放哪裡」的判斷圖、通盤檢查的做法。ZL 問「還有什麼可以改」或給一批建議時先看這份；有日期的事放 `data/watchlist.json`
- `docs/ADDING_A_COMPANY.md` 新增公司流程
- `docs/DATA_SCHEMA.md` 資料格式 v1
- `docs/SCHEDULE_PROMPT.md` 每日排程指令（公司無關，新增公司不用改）。排程本身只是一句「照這份做」，所以改這份就等於改排程，改之前先問使用者
- `docs/schedule/` 每日排程的附件（flash 快報／complete 補完／analysis 公司分析／verify 核對＋論點卡／profile 公司簡介）：SCHEDULE_PROMPT.md 是核心，摘要 ⑪ 列出才讀；步驟細節改附件（2026-11-20 起）
- `docs/WEEKLY_NEWS_PROMPT.md` 每週日 06:00 的大新聞＋總經一週摘要＋token 用量排程（每日檢查不再搜尋新聞）；token 用量紀錄在 `data/token-usage.json`，週報表在 `reports/token-usage.md`（只用 `python3 tools/daily.py tokens ...` 改）
- `docs/TREND_PROMPT.md` 世界科技趨勢月報排程指令（每月 2 日；輸出 reports/trend/）
- `companies/<代號>/SOURCES.md` 各公司來源與更新步驟

## 巴菲特＋蒙格（觀念與指標）
- 觀念清單、四關、三個賣出理由、指標對應都在 [`docs/BUFFETT_MUNGER.md`](docs/BUFFETT_MUNGER.md)，頁面文字與 prompt 以它為準。
- **不可捏造巴菲特或蒙格的原話**：一律意譯，標「意譯，不是原話」與「觀點」；不用引號假裝引述，不寫年份、信件出處、數字典故。只能用清單裡的觀念。
- 檢查表指標只有 `tools/buffett.py` 一個計算處（建置時算，前端只畫）；算不出來寫原因。能力圈與「反過來想」只有提問，不做表單。
- 論點卡：`role`（core／aux）、`warnWhen`／`breakWhen` 兩層、type 含 option；compounder 要通過十年紀錄資格。分析結論五選一，預設不動。

## 風險指標（夏普率等）
- 年化報酬、最大回撤、夏普率、Sortino 只在 `assets/risk.js` 算（回測、ETF、個股頁共用；前端算、0 token），無風險利率讀 `quant/data/rates.json`（只由 Actions rates-weekly 寫）。只是參考，不進論點卡、估值門檻、每日檢查。說明在 `docs/QUANT.md`。

## 手機版面
- 參考用章節（教學、數據表、小辭典、來源）在 `<section>` 加 `data-fold`：手機預設收合、桌機照常展開（`assets/fold.js`；章節一定要有 `.sec-head h2`）。新頁面沿用，冒煙測試會檢查。
- 回測股價的來源錯誤只在 `quant/config/price-fixes.json` 修，要有查證紀錄（`docs/QUANT.md`）。

## 回測頁的歷次股災回顧
- 事件清單在 `quant/config/crashes.json`（Claude 維護，只放名稱與時間視窗）；跌幅、天數、回本時間**一律由 `quant/js/engine.js` 的 `crashInWindow()` 用指數歷史資料算**，不手填、不引用社群貼文或媒體的數字。算不出來就顯示沒有資料或待確認。說明在 `docs/QUANT.md`。

## 公司分析 skill
使用者說「分析 X」「X 財報快評」「趨勢分析」時，用 `.claude/skills/long-term-company-analysis/`。作者觀點檔放在專案資料夾，不進 repo（repo 公開、內容含付費文章轉述）。
