# 科林研發 Lam Research（LRCX） 資料來源與更新步驟

- 資料檔：`data/lrcx.json`（schema `v1`）　頁面：`/lrcx/`　模板：`templates/generic.frag.html`（通用模板）
- 單位：**百萬美元**；`eps`、`dps` 為美元。
- 頻率：每季。排程：週二至週六（台北）每日檢查（見 docs/SCHEDULE_PROMPT.md），只補「上次資料之後」的新期間；沒有實質變動就不 commit。
- CIK：`0000707549`。

## 會計年度與期間
會計年度結束於 6 月最後一個星期日。`1Q27`＝2026 年 7～9 月。`fiscalYearEnd` 填 `06-30`。

## 來源（依可信度）
1. **SEC EDGAR XBRL**：`https://data.sec.gov/api/xbrl/companyfacts/CIK0000707549.json`（新增公司時由 GitHub Actions 的 sec-raw 分支下載，原始檔在 sec-raw 分支 `raw/lrcx/`）。
2. **財報新聞稿（8-K 附件 99.1）**：損益、資產負債表、現金流、地區比例、系統與客戶支援營收、下一季財測。最新一季 `https://www.sec.gov/Archives/edgar/data/707549/000070754926000052/lrcx_exhibitx991xq1x2027.htm`。
3. 公司新聞稿（investor.lamresearch.com）：新設備、投資。
4. 可信媒體：**只用於事件時間軸**；公司未證實的一律 `unc:1`、note 以「待確定：」開頭。

## 欄位定義（`quarters[]`）
| 欄位 | 來源與口徑 |
| --- | --- |
| `rev` | `Revenues`／`SalesRevenueNet` → `RevenueFromContractWithCustomerExcludingAssessedTax` |
| `gp`、`gm` | `GrossProfit` |
| `opInc`、`om` | `OperatingIncomeLoss` |
| `capex` | `PaymentsToAcquireProductiveAssets`／`PaymentsToAcquirePropertyPlantAndEquipment` |
| `dps` | 當季宣布的每股股利（2024 年分割前 ÷10） |
| `segments` | 系統（新設備）與客戶支援（CSBG），4Q19 起；新聞稿只列客戶支援的季度，系統＝營收 − 客戶支援 |
| `extra.cn`、`extra.inv` | 中國占營收 %（新聞稿地區表；2018 年 6 月以前表格有「出貨、營收」兩欄，用營收）、期末存貨 |
| `ni` | `NetIncomeLoss` |
| `eps` | `EarningsPerShareDiluted`（GAAP 稀釋）；第四季取第四季財報新聞稿 |
| `ocf` | `NetCashProvidedByUsedInOperatingActivities`（年初累計相減） |
| `rd`、`rdB` | 季末後第一份有稀釋 EPS 的財報 8-K（Item 2.02）申報日，`rdB:"p"` |

**每個會計年度只用一個版本**：季度數字取「該年 10-K 首次申報當時」的版本；第四季＝10-K 全年 − 前三季（四季加總＝全年，全部年度核對過）。
營收、營業利益、淨利、EPS 逐季和當季財報新聞稿核對過，差異列在 `notes.general`。
3Q16 的財報 8-K（2016-04-20）標成別的項目，sec-raw 沒抓到，公布日另以公司新聞稿確認。

## 資產負債表欄位
配方在 `tools/bs_map.json` 的 `lrcx`（`tools/bs_fetch.py` 的規則，新增時用 sec-raw 分支的 companyfacts 跑，之後由 GitHub Actions bs-fetch 更新）。`cash`＝現金＋投資（XBRL 概念 2015 年 9 月起由 `ShortTermInvestments` 改為 `Investments`；1Q10～3Q10 投資取自財報新聞稿資產負債表）；`debt`＝長期債務與融資租賃＋一年內到期；股數已換成 2024 年 1 拆 10 後的基準。

## 電話會議（逐字稿）與非 GAAP
官方網路直播在公司投資人關係網站；第三方逐字稿尚未選定，讀不到時寫「待確認：逐字稿尚未取得」。本站 `eps`、`om` 一律 GAAP；公司的非 GAAP 數字只出現在財測備註。

## 更新步驟（每日排程「快報」）
1. 讀新聞稿：損益、現金流、地區比例、系統／客戶支援、財測（營收、毛利率、營業利益率、EPS）。
2. 新增一季；舊財測 append 進 `guidanceHistory`；更新 `segments`、`extra`、`waterfall`、`events`、`summary`。
3. 核心故事線 `cat:"struct"`：新蝕刻／沉積設備、先進封裝、3D NAND、環繞式閘極；出口管制用 `cat:"policy"`。
4. `python3 tools/validate.py lrcx` 通過才繼續。

## 股價與財報公布日（本益比用）
| 項目 | 內容 |
|---|---|
| Yahoo 代碼 | `LRCX`（Nasdaq，美元） |
| 股價起點 | 2009-09 |
| 股票分割 | 2024-10-02 生效 1 拆 10（10-03 起以新價格交易）；1Q25 以前 EPS、股利 ÷10 |
| EPS 口徑 | GAAP 稀釋 EPS |
