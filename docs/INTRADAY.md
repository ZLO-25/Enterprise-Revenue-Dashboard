# 期貨盤中 K（futures/intraday/）

給維護的人（Claude）看的說明。ZL 2026-12-25 決定：第一階段用 Yahoo 免費行情，不訂閱、不開電腦；第二階段再做 IBKR 自動下單，所以行情來源要能換。

## 流程
```
Cloudflare Worker ── 開盤時每小時 12、42 分 ──▶ GitHub Actions futures-intraday
                                                     │ tools/intraday_update.py
                    Yahoo 30 分 K（約晚 10 分鐘）────▶│ 檢查、合併、加密
                                                     ├──▶ 分支 intraday-data ──▶ 網頁解鎖後讀取
                                                     └──▶ 碰到關鍵價位 ──▶ ntfy／Telegram（都沒有才用 Gmail）
```
| 檔案 | 做什麼 |
|---|---|
| `assets/levels.js` | 關鍵價位、碰價的唯一計算處（瀏覽器與 Node 共用） |
| `assets/intraday.js`、`templates/intraday.frag.html` | 頁面（只畫） |
| `tools/intraday_update.py` | 抓取、合併、加密、通知 |
| `tools/intraday_touch.cjs` | 讓 Python 用 `levels.js` 判斷碰價 |
| `worker/core.js` 的 `marketHours`、`onCron` | 準時叫醒，休市不叫 |
| 分支 `intraday-data` | `mym.enc.json`、`mnq.enc.json`、`state.enc.json`（已通知的紀錄），永遠只有一個提交 |

## 資料
- 加密格式與 `data/futures` 相同（`FUTURES_PASSWORD`、`data/futures/key.json`）。外層只有時間，沒有價格。
- 內容：`b30`＝30 分 K（`[UTC 秒, 開, 高, 低, 收, 量]`，留約 400 天）；`days`＝比 `b30` 更早的日 K。60 分 K 與近期日 K 由 `b30` 合成，不另存。
- Yahoo 的 30 分 K 只給最近 60 天，超過的靠這個分支自己累積，**刪掉就救不回來**。
- 交易日從芝加哥 17:00 起算。連續近月合約沒有調整換月價差，換月後 7 天頁面會提醒。

## 關鍵價位
`levels.js` 的 `PARAM` 標「自訂」的四個值（轉折 3 根、最小間距 0.15、太近不畫 0.05、重疊 0.10，後三個乘上近 20 日平均振幅）是本站先選的，ZL 還沒確認。
通知條件在 `alertable`：昨高、昨低一定通知，轉折價位要和別種價位重疊。用 2026-10 到 12 的 43 個交易日回算，每個商品平均每天 1.6～1.7 則，最多 4 則。改條件前先重算這個數字。

## 換行情來源
只要換 `tools/intraday_update.py` 的 `yahoo_fetch(代號, 週期, 期間)`，回傳 `[[UTC 秒, 開, 高, 低, 收, 量]…]`，並改 `SYMBOLS` 與 `source` 的說明文字。

## 出問題時
- **健康頁黃燈（超過 6 個開盤小時沒有新 K 棒）**：多半是 Worker 沒部署或 token 過期，只剩 GitHub 自己的備援排程。看 `docs/ALERTS.md` 的部署說明。
- **「存檔解不開」**：換過 `FUTURES_PASSWORD`。程式刻意不覆蓋，免得累積的歷史不見。用舊密碼解開、新密碼重新加密後再推；確定不要歷史才刪掉分支讓它重建。
- **抓到的是空的、不合理的 K 棒太多**：Yahoo 改格式或擋住了。舊檔照用，先看 log 的根數，再決定換來源。
