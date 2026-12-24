# Cadence（CDNS） 資料來源與更新步驟

- 資料檔：`data/cdns.json`（schema `v1`）　頁面：`/cdns/`　模板：`templates/generic.frag.html`（通用模板）
- 單位：**百萬美元**；`eps`、`dps` 為美元。
- 頻率：每季。排程：週二至週六（台北）每日檢查（見 docs/SCHEDULE_PROMPT.md），只補「上次資料之後」的新期間；沒有實質變動就不 commit。
- CIK：`0000813672`。

## 會計年度與期間
會計年度約等於日曆年。2022 年以前是 52／53 週制（結束於最接近 12/31 的星期六），2023 年起是日曆季。`3Q26`＝2026 年 7～9 月。

## 來源（依可信度）
1. **SEC EDGAR XBRL**：`https://data.sec.gov/api/xbrl/companyfacts/CIK0000813672.json`（新增公司時由 GitHub Actions 的 sec-raw 分支下載，原始檔在 sec-raw 分支 `raw/cdns/`）。
2. **財報新聞稿（8-K 附件 99.1）**：損益、資產負債表、現金流、全年財測、地區與產品比例。最新一季 `https://www.sec.gov/Archives/edgar/data/813672/000081367226000116/cdns10262026ex9901.htm`。
3. **財務長書面說明 CFO Commentary（8-K 附件 99.2）**：下一季財測、未履約金額、產品比例。
4. 可信媒體：**只用於事件時間軸**；公司未證實的一律 `unc:1`、note 以「待確定：」開頭。

## 欄位定義（`quarters[]`）
| 欄位 | 來源與口徑 |
| --- | --- |
| `rev` | `Revenues`（舊）→ `RevenueFromContractWithCustomerExcludingAssessedTax` |
| `gp`、`gm` | **本站計算**：營收 − 產品與維護成本 − 服務成本（2013 年以前另減維護成本）。公司不列毛利；無形資產攤銷另列，不算進成本 |
| `opInc`、`om` | `OperatingIncomeLoss` |
| `capex` | `PaymentsToAcquirePropertyPlantAndEquipment` |
| `dps` | 不配息，留空 |
| `extra.rpo` | 期末未履約金額（10-Q／10-K，只到 1 億美元），1Q18 起 |
| `extra.cn` | 中國占營收 %（新聞稿地區表），1Q19 起 |
| `ni` | `NetIncomeLoss` |
| `eps` | `EarningsPerShareDiluted`（GAAP 稀釋）；第四季取第四季財報新聞稿 |
| `ocf` | `NetCashProvidedByUsedInOperatingActivities`（年初累計相減） |
| `rd`、`rdB` | 季末後第一份有稀釋 EPS 的財報 8-K（Item 2.02）申報日，`rdB:"p"` |

**每個會計年度只用一個版本**：季度數字取「該年 10-K 首次申報當時」的版本；第四季＝10-K 全年 − 前三季（四季加總＝全年，全部年度核對過）。
營收、營業利益、淨利、EPS 逐季和當季財報新聞稿核對過，差異列在 `notes.general`。
1Q09～4Q09 取自 2010 年各季新聞稿的去年同期欄與 2009-04-29 新聞稿（XBRL 沒有）。4Q10 用 10-K 版本（營業損失 25.78、EPS −0.14），新聞稿為 9.98、−0.08。

## 資產負債表欄位
配方在 `tools/bs_map.json` 的 `cdns`（`tools/bs_fetch.py` 的規則，新增時用 sec-raw 分支的 companyfacts 跑，之後由 GitHub Actions bs-fetch 更新）。`cash`＝現金及約當現金（公司 2018 年底起不在資產負債表單列短期投資，為了口徑一致全期都不加）；`debt`＝長期優先票據＋一年內到期＋循環信用額度＋可轉債（2010～2015 年）；1Q10～3Q14 只有可轉債與循環貸款，由 XBRL 事實加總。`shOut` 沒有資產負債表數字時用 10-Q 封面股數（Cadence 的封面日期就是季末日，所以 `bs_fetch.cover` 允許同一天）。

## 電話會議（逐字稿）與非 GAAP
官方網路直播在公司投資人關係網站；第三方逐字稿尚未選定，讀不到時寫「待確認：逐字稿尚未取得」。本站 `eps`、`om` 一律 GAAP；公司的非 GAAP 數字只出現在財測備註。

## 更新步驟（每日排程「快報」）
1. 讀 99.1 新聞稿：營收、兩項成本、營業利益、淨利、EPS、現金流；算毛利。
2. 讀 99.2 財務長說明：下一季財測、未履約金額、中國占比、產品比例；更新 `guidance`（舊的先 append 進 `guidanceHistory`）、`extra`、`waterfall`、`events`、`summary`。
3. 核心故事線 `cat:"ai"`：AI 代理（ChipStack、AgentStack、AuraStack、Maestro）、Cerebrus、Millennium、與輝達等的合作。
4. `python3 tools/validate.py cdns` 通過才繼續。

## 股價與財報公布日（本益比用）
| 項目 | 內容 |
|---|---|
| Yahoo 代碼 | `CDNS`（Nasdaq，美元） |
| 股價起點 | 2009-03 |
| 股票分割 | 期間內沒有 |
| EPS 口徑 | GAAP 稀釋 EPS |
