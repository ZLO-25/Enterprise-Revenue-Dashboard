"""微型小道瓊（MYM）、微型小那指（MNQ）的 30 分 K：抓取、存檔、加密、碰價通知（GitHub Actions 的 futures-intraday 執行，不經過 Claude）。

流程：
  1. 解開上一版存檔（獨立分支 intraday-data 的 <代號>.enc.json）
  2. 抓 Yahoo Finance 連續近月合約（MYM=F、MNQ=F，未調整）的 30 分 K：
       平常抓最近 1 個月；第一次、或中斷超過 3 天就抓最近 60 天（Yahoo 的上限），第一次另外用 60 分 K（最多 730 天）合成更早的日 K
  3. 檢查：開高低收合理、時間在整點或半點、沒有重複、不是未來的時間；不合格的那一根不採用
  4. 合併：同一時間以新抓的為準；存檔裡有、這次沒抓到的保留。30 分 K 留約 400 天，更早的合成日 K 後才移除，所以歷史只增不減
  5. 壓縮＋AES-256-GCM 加密後寫出；沒有新的 K 棒就不寫
  6. 碰價：tools/intraday_touch.cjs（計算在 assets/levels.js，和網頁同一份）→ 同一天同一個價位只通知一次；剛發生的才通知

密碼用 GitHub Secret FUTURES_PASSWORD（與期貨、K 棒共用；金鑰參數 data/futures/key.json）。沒有密碼就停止，絕不寫出明文。
log 只印根數、時間與管道結果，不印代號、價格、金鑰（公開 repo 的 Actions log 誰都看得到）。
資料誠實：價格只來自來源原值，不估計、不內插；換月日是推算，頁面會標明。

用法：
  FUTURES_PASSWORD=... python3 tools/intraday_update.py --dir <分支內容的資料夾> [--no-notify]
結束碼：0 全部成功；1 有商品抓不到或沒有密碼（抓到的照樣寫出，抓不到的沿用舊檔）
"""
import datetime as dt, json, os, signal, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import alerts as A             # noqa: E402  加解密與發送管道共用
import futures_update as FU    # noqa: E402  CME 交易日、換月推算共用

SYMBOLS = [
    {"code": "mym", "name": "微型小道瓊", "ticker": "MYM", "yahoo": "MYM=F", "exchange": "CBOT MYM", "dp": 0, "tick": 1},
    {"code": "mnq", "name": "微型小那指", "ticker": "MNQ", "yahoo": "MNQ=F", "exchange": "CME MNQ", "dp": 2, "tick": 0.25},
]
KEEP_DAYS = 400          # 30 分 K 留幾天（日曆日）
FULL_AFTER = 3 * 86400   # 存檔最後一根比現在早這麼多，就改抓 60 天，不留洞
NOTIFY_WITHIN = 2 * 3600 # 碰到之後多久以內才通知（資料延遲＋排程間隔；更早的當成過時，不吵人）
TIME_LIMIT = 8 * 60      # 整支程式的總時限（秒）
PAGE_URL = A.SITE + "futures/intraday/"


def log(*a):
    print(*a, flush=True)


def yahoo_fetch(sym, interval, period):
    """→ [[t, o, h, l, c, v]…]（t＝K 棒開始時間，UTC 秒）。用 yfinance（直接打 API 在 Actions 常被 429 擋）。"""
    import logging
    import yfinance as yf
    logging.getLogger("yfinance").setLevel(logging.CRITICAL + 1)   # 它的錯誤訊息會印出代號
    err = None
    for i in range(3):
        try:
            df = yf.Ticker(sym).history(period=period, interval=interval, auto_adjust=False, actions=False, prepost=True, raise_errors=True)
            if len(df):
                return [[int(ix.timestamp()), *(float(r[k]) for k in ("Open", "High", "Low", "Close")), r["Volume"]] for ix, r in df.iterrows()]
        except Exception as e:  # noqa: BLE001
            err = type(e).__name__
        time.sleep(8 * (i + 1))
    raise RuntimeError(f"抓不到資料（{err or '回傳是空的'}）")


def clean(rows, step, now):
    """檢查並整理成依時間排序的 K 棒。回傳 (採用的, 不採用的根數)。空值（休市的空格）直接略過，不算錯。"""
    out, bad = {}, 0
    for t, o, h, l, c, v in rows:
        if any(x is None or x != x for x in (o, h, l, c)):
            continue
        vol = int(v) if v is not None and v == v and v > 0 else None
        b = [int(t), round(o, 4), round(h, 4), round(l, 4), round(c, 4), vol]
        if t % step or t > now or not FU.sane([None, *b[1:5], vol or 0]):
            bad += 1
            continue
        out[b[0]] = b
    return [out[t] for t in sorted(out)], bad


def trade_date(t):
    return FU.cme_trade_date(t).isoformat()


def to_daily(bars):
    """盤中 K → 日 K [日期, o, h, l, c, v]（交易日＝芝加哥 17:00 起算隔天）。"""
    out = []
    for t, o, h, l, c, v in bars:
        d = trade_date(t)
        if out and out[-1][0] == d:
            x = out[-1]
            x[2], x[3], x[4] = max(x[2], h), min(x[3], l), c
            x[5] = None if v is None and x[5] is None else (x[5] or 0) + (v or 0)
        else:
            out.append([d, o, h, l, c, v])
    return out


def merge(old, b30, b60=None, now=None):
    """old＝上一版 {"b30", "days"} 或 None。回傳新的 {"b30", "days"}；days 只放比 b30 更早的日子，兩段不重疊。"""
    by = {b[0]: b for b in (old or {}).get("b30", [])}
    by.update({b[0]: b for b in b30})
    bars = [by[t] for t in sorted(by)]
    days = {d[0]: d for d in (old or {}).get("days", [])}
    if not old and bars:
        first = trade_date(bars[0][0])                     # 60 天窗口的第一個交易日通常不完整：整天改用 60 分 K 合成
        days = {d[0]: d for d in to_daily(b60 or []) if d[0] <= first}
        if first in days:
            bars = [b for b in bars if trade_date(b[0]) > first]
    elif days:                                             # 已經收成日 K 的日子不再放回 30 分 K（重抓 60 天時會碰到）
        last = max(days)
        bars = [b for b in bars if trade_date(b[0]) > last]
    if bars:
        cut = (dt.datetime.fromtimestamp(now or bars[-1][0], dt.timezone.utc).date() - dt.timedelta(days=KEEP_DAYS)).isoformat()
        gone = [b for b in bars if trade_date(b[0]) < cut]
        for d in to_daily(gone):
            days.setdefault(d[0], d)
        bars = bars[len(gone):]
    return {"b30": bars, "days": [days[d] for d in sorted(days)]}


def update_symbol(s, old, now, fetch=yahoo_fetch):
    """抓一個商品並合併。回傳 (新內容 dict, 有沒有變)。抓不到就丟出錯誤（呼叫端沿用舊檔）。"""
    first = not old or not old.get("b30")
    stale = first or now - old["b30"][-1][0] > FULL_AFTER
    # 平常抓 1 個月，不抓 5 天：元旦休市時 Yahoo 對 5d 回傳空的，同一時間 1mo、60d 都正常（2027-01-02 實測）。多抓的重疊部分由 merge 去掉
    b30, bad = clean(fetch(s["yahoo"], "30m", "60d" if stale else "1mo"), 1800, now)
    if not b30:
        raise RuntimeError("抓到的是空的")
    if bad > max(3, 0.02 * len(b30)):
        raise RuntimeError(f"不合理的 K 棒太多（{bad} 根），這次整批不採用")
    b60 = clean(fetch(s["yahoo"], "60m", "730d"), 3600, now)[0] if first else None
    new = merge(None if first else old, b30, b60, now)
    log(f"  30 分 K {len(new['b30'])} 根、更早的日 K {len(new['days'])} 根；這次抓 {len(b30)} 根，不採用 {bad} 根")
    changed = first or new["b30"] != old["b30"] or new["days"] != old["days"]
    return new, changed


def touches(content):
    r = subprocess.run(["node", os.path.join(ROOT, "tools", "intraday_touch.cjs")], input=json.dumps({"b30": content["b30"], "days": content["days"]}),
                       capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError("碰價計算失敗")
    return json.loads(r.stdout)


def tpe(t):
    return dt.datetime.fromtimestamp(t, A.TPE).strftime("%H:%M")


def event_text(s, e, price):
    w = "往上碰到" if e["dir"] == "up" else "往下碰到"
    return f"{s['ticker']} {w}{e['n']}" + (f" {A.fmt(e['p'], s['dp'])}" if price else "") + (f"（與{'、'.join(e['with'])}重疊）" if e["with"] else "") + f"，{tpe(e['t'] - 1800)}–{tpe(e['t'])} 那根 K 棒"


def notify(found, state, env, now, send=A.deliver):
    """found＝[(商品, {date, events})]。同一天同一價位只發一次；全部管道失敗就不記，下一班再試。回傳這次發了幾則。"""
    sent, fresh = state.setdefault("sent", {}), []
    for s, r in found:
        if not r["date"]:
            continue
        for e in r["events"]:
            # 價位名稱「支撐1」可能換指別的價格，所以用價格當識別
            k = f"{s['code']}|{r['date']}|{e['p']}"
            if k not in sent and now - e["t"] <= NOTIFY_WITHIN:
                fresh.append((k, s, e))
    old = (dt.datetime.fromtimestamp(now, dt.timezone.utc).date() - dt.timedelta(days=10)).isoformat()
    state["sent"] = sent = {k: v for k, v in sent.items() if k.split("|")[1] >= old}
    if not fresh:
        return 0
    chans = A.configured(env)
    if not chans:
        log(f"有 {len(fresh)} 個價位剛碰到，但還沒設定通知管道")
        return 0
    lines = [event_text(s, e, True) for _, s, e in fresh]
    plan = {"ntfy": ("期貨碰價", "\n".join(event_text(s, e, False) for _, s, e in fresh)),   # ntfy 不寫價格（主題名稱等於密碼）
            "Telegram": "期貨碰價\n" + "\n".join(lines) + "\n" + PAGE_URL}
    if not {"ntfy", "Telegram"} & set(chans):      # Gmail 沒有即時性：有手機推播就不重複寄信
        body = "\n".join(lines) + "\n\n看圖：" + PAGE_URL + "\n資料：Yahoo Finance 延遲行情，只供研究，不構成投資建議。\n"
        plan["Gmail"] = (f"期貨碰價 {len(fresh)} 則", body, "<p>" + "<br>".join(A.esc(x) for x in lines) + f'</p><p><a href="{PAGE_URL}">看圖</a></p><p>資料：Yahoo Finance 延遲行情，只供研究，不構成投資建議。</p>')
    res = send(plan, env, state)
    if not any(res.values()):
        log("通知全部失敗，下一班再試")
        return 0
    for k, _, _ in fresh:
        sent[k] = now
    return len(fresh)


def run(outdir, env=None, now=None, fetch=yahoo_fetch, paths=None, send=A.deliver, do_notify=True):
    env = os.environ if env is None else env
    now = int(now or time.time())
    pw = env.get("FUTURES_PASSWORD")
    if not pw:
        log("沒有 FUTURES_PASSWORD，停止（絕不寫出明文）")
        return 1
    key = A.derive_key(pw, paths or A.Paths())
    os.makedirs(outdir, exist_ok=True)
    iso = dt.datetime.fromtimestamp(now, dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    fails, found = 0, []
    for i, s in enumerate(SYMBOLS, 1):
        path = os.path.join(outdir, s["code"] + ".enc.json")
        log(f"商品 {i}/{len(SYMBOLS)}")
        f = A.jload(path)
        try:
            old = A.dec(f, key) if f else None
        except Exception:  # noqa: BLE001
            # 解不開＝多半換過密碼。不覆蓋：累積的歷史會不見，要人決定
            log("  存檔解不開（換過密碼？），不覆蓋；處理方法見 docs/INTRADAY.md")
            fails += 1
            continue
        try:
            new, changed = update_symbol(s, old, now, fetch)
        except Exception as e:  # noqa: BLE001
            log(f"  失敗，沿用舊檔：{e if isinstance(e, RuntimeError) else type(e).__name__}")
            fails += 1
            continue
        if changed:
            last = new["b30"][-1][0]
            first_day = new["days"][0][0] if new["days"] else trade_date(new["b30"][0][0])
            body = {**{k: s[k] for k in ("code", "name", "ticker", "exchange", "dp", "tick")}, "fetchedAt": iso,
                    "source": {"n": f"Yahoo Finance（{s['yahoo']}，連續近月合約，未調整）", "url": f"https://finance.yahoo.com/quote/{s['yahoo']}/"},
                    "rolls": FU.roll_dates(first_day, trade_date(last)), **new}
            A.write_json(path, {"code": s["code"], "lastBar": dt.datetime.fromtimestamp(last, dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "fetchedAt": iso, **A.enc(body, key)})
        else:
            log("  沒有新的 K 棒，不寫檔")
        found.append((s, new))
    if do_notify and found:
        sp = os.path.join(outdir, "state.enc.json")
        f = A.jload(sp)
        try:
            state = A.dec(f, key) if f else {}
        except Exception:  # noqa: BLE001
            state = {}
        try:
            n = notify([(s, touches(c)) for s, c in found], state, env, now, send)
            log(f"碰價通知 {n} 則")
            if n:
                A.write_json(sp, A.enc(state, key))
        except Exception as e:  # noqa: BLE001
            log(f"碰價通知失敗（{type(e).__name__}）")
            fails += 1
    return 1 if fails else 0


def main():
    a = sys.argv[1:]
    if "--dir" not in a:
        sys.exit(__doc__)
    if hasattr(signal, "SIGALRM"):
        def late(*_):
            log(f"超過總時限 {TIME_LIMIT // 60} 分鐘，停止")
            os._exit(1)
        signal.signal(signal.SIGALRM, late)
        signal.alarm(TIME_LIMIT)
    return run(a[a.index("--dir") + 1], do_notify="--no-notify" not in a)


if __name__ == "__main__":
    sys.exit(main())
