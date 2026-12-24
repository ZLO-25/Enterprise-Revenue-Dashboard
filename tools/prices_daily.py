"""每日收盤價＋用公式算出的本益比、市值…（GitHub Actions 執行，不經過 Claude，不花 token）。

做什麼：
  1. 依 companies.json 每家的 price 設定，用 yfinance 抓近 5 年日線 Close（auto_adjust=False：已調整股票分割、不扣股利；
     跟每月本益比 prices-monthly 同一個口徑，才和網站已換算成今天股數的 EPS 對得上）
  2. 「還沒收盤」的當天不收：交易所當地時間還沒過收盤 + 20 分鐘，就把今天那根丟掉（盤中價不是收盤價）
  3. 台股（twse／tpex 設定）：最新一天另對證交所／櫃買中心官方收盤價核對，差超過 0.5% → 那天收盤價改 null、寫待確認，
     頁面退回前一個核對過的交易日；來源連不上 → 照收、標「未核對」
  4. 用 tools/daily_calc.py 的公式算：每日本益比、預估本益比、市值、股價營收比、EV/Sales、FCF 殖利率、距論點卡估值上限
  5. 寫 data/daily/<代號>.json（頁面打開時直接讀這個檔，不必重建網站）
資料誠實規則：價格只來自來源原值，不估計、不內插；算不出來的數字是 null 並寫原因。

用法：
  python3 tools/prices_daily.py                 # 抓價＋計算（Actions 用）
  python3 tools/prices_daily.py --recalc        # 不上網，只用現有收盤價重算（財報季度更新後；push 觸發）
  python3 tools/prices_daily.py --company nvda
  python3 tools/prices_daily.py --restore-from <提交編號>…   # 抓價時，順便從舊提交的同一個檔補回 Yahoo 日線漏掉的日期
  python3 tools/prices_daily.py --stale-check   # 有公司最新收盤價落後超過 4 天（台股、韓股 12 天）→ 結束碼 1（每天最後一班用，紅燈＋GitHub 寄信）
                                                # 同時檢查最近 10 天有沒有缺交易日（個股＋ETF）
"""
import datetime as dt, json, os, subprocess, sys, time, urllib.request
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import daily_calc as DC, health as H, pe as PE  # noqa: E402

TOL = 0.005
DAYS = 5 * 365 + 40   # 抓近 5 年（多 40 天讓 5 年前那一天一定有價）
SOURCE = "Yahoo Finance 日線 Close（已依股票分割調整、不含股利調整）"
# 交易所時區與收盤時間（當地）；Yahoo 代號字尾判斷
EXCH = {".TW": ("Asia/Taipei", 13, 30), ".TWO": ("Asia/Taipei", 13, 30), ".KS": ("Asia/Seoul", 15, 30), ".AS": ("Europe/Amsterdam", 17, 30)}
US = ("America/New_York", 16, 0)


def log(*a):
    print(*a, flush=True)


def jload(path, default=None):
    try:
        return json.load(open(path, encoding="utf8"))
    except FileNotFoundError:
        return default


def dfile(code):
    return os.path.join(ROOT, "data", "daily", code + ".json")


def exch(sym):
    for suf, v in EXCH.items():
        if sym.endswith(suf):
            return v
    return US


def closing_quote(yf, sym, d, tz, hh, mm):
    """日線還是空的那一天：用 Yahoo 報價的 regularMarketPrice（一般交易時段最後成交價＝收盤價），
    只在報價時間是同一天、而且已過收盤時間時採用；否則回傳 None（那天不收，下一班再試）。"""
    try:
        info = yf.Ticker(sym).info
        p, t = info.get("regularMarketPrice"), info.get("regularMarketTime")
        if p is None or not t:
            return None
        lt = dt.datetime.fromtimestamp(t, ZoneInfo(tz))
        if lt.date() != d or lt.hour * 60 + lt.minute < hh * 60 + mm - 1:
            return None
        log(f"   {sym} {d} 日線收盤還是空的，改用收盤後報價 {p}（{lt:%H:%M}）")
        return float(p)
    except Exception as e:  # noqa: BLE001
        log(f"   {sym} 收盤後報價讀取失敗：{type(e).__name__}")
        return None


def fetch_rows(sym, frm=None, full=False):
    """full=True（ETF 頁用）：從 frm（沒有就 1990-01）抓到今天的全部歷史，不只近 5 年。"""
    import yfinance as yf
    tz, hh, mm = exch(sym)
    now = dt.datetime.now(ZoneInfo(tz))
    done_today = now.hour * 60 + now.minute >= hh * 60 + mm + 20
    err = None
    for i in range(4):
        try:
            start = ((frm or "1990-01") + "-01") if full else (now.date() - dt.timedelta(days=DAYS)).isoformat()
            df = yf.Ticker(sym).history(start=start, end=(now.date() + dt.timedelta(days=2)).isoformat(), auto_adjust=False, actions=False)   # end 明寫到後天：不寫的話 Yahoo 最新一天可能沒包含
            if df is None or df.empty:
                raise RuntimeError("沒有日線資料")
            tail = [(str(x.date()), round(float(v), 4)) for x, v in df["Close"].tail(3).items()]
            log(f"   {sym} Yahoo 最後三天：{tail}（當地 {now:%Y-%m-%d %H:%M}，今天{'已' if done_today else '未'}收盤）")
            rows = []
            for ts, row in df.iterrows():
                d = ts.date()
                if frm and d.isoformat() < frm + "-01":
                    continue                      # 設定的 from（上市月）之前：不收（避免上市前、SPAC 時期的價格）
                if d > now.date() or (d == now.date() and not done_today):
                    continue                      # 還沒收盤：盤中價不收
                c = row["Close"]
                if c != c:                        # NaN：Yahoo 日線收盤後幾個小時內常常還是空的 → 改用收盤後的報價（見下）
                    if d == now.date() or d == max(x.date() for x in df.index):
                        c = closing_quote(yf, sym, d, tz, hh, mm)
                    if c is None or c != c:
                        continue
                rows.append([d.isoformat(), round(float(c), 4)])
            if not rows:
                raise RuntimeError("沒有已收盤的日線")
            return rows
        except Exception as e:  # noqa: BLE001
            err = e
            time.sleep(10 * (i + 1))
    raise RuntimeError(f"{sym} 抓取失敗：{err}")


def keep_saved(old, new, tol=TOL):
    """Yahoo 日線有時會漏掉前幾天才給過的某一天（2026-12-22 實際發生）。已存檔、這次卻沒回來的日期 → 沿用存檔的原值，不讓覆寫蓋掉。
    old、new：[[日期, 收盤]…]。只沿用「前後最近的共同日期收盤都一致（差 ≤ tol）」的列：對不上代表口徑變了（例如分割調整），寧可缺也不混用。
    早於 new 起點的不管（視窗往前移）；存檔是 null（沒通過官方核對）的不沿用。回傳 (合併後的列, 沿用的日期)。"""
    if not old or not new:
        return new, []
    n = {r[0]: r[1] for r in new}
    o = {r[0]: r[1] for r in old}
    common = sorted(d for d in n if n[d] is not None and o.get(d) is not None)
    same = lambda d: abs(o[d] / n[d] - 1) <= tol
    kept = []
    for d in sorted(o):
        if d in n or o[d] is None or d < new[0][0]:
            continue
        before = [x for x in common if x < d][-1:]
        after = [x for x in common if x > d][:1]
        if before and all(same(x) for x in before + after):
            kept.append(d)
        else:
            log(f"   {d} 存檔有、來源沒有，但前後收盤對不上（口徑可能變了），不沿用")
    return sorted(new + [[d, o[d]] for d in kept], key=lambda r: r[0]), kept


def git_json(ref, path):
    """某個提交裡的 JSON 檔（補回用）；沒有就 None。path 是絕對路徑。"""
    r = subprocess.run(["git", "show", f"{ref}:{os.path.relpath(path, ROOT)}"], cwd=ROOT, capture_output=True, text=True)
    return json.loads(r.stdout) if r.returncode == 0 else None


def restore_refs(a):
    """--restore-from 後面的提交編號（可多個）；讀不到的提交直接報錯，不默默略過。"""
    if "--restore-from" not in a:
        return []
    refs = []
    for x in a[a.index("--restore-from") + 1:]:
        if x.startswith("--"):
            break
        refs.append(x)
    for x in refs:
        subprocess.run(["git", "cat-file", "-e", x + "^{commit}"], cwd=ROOT, check=True)
    return refs


def merge_saved(rows, old, path, refs):
    """新抓的列＋目前存檔＋指定舊提交的存檔。回傳 (列, 不是這次來源給的日期)。"""
    got = {r[0] for r in rows}
    for x in [old] + [git_json(r, path) for r in refs]:
        rows, _ = keep_saved((x or {}).get("rows"), rows)
    kept = [r[0] for r in rows if r[0] not in got]
    if kept:
        log(f"   {os.path.basename(path)} 來源缺、沿用存檔：{'、'.join(kept[-5:])}")
    return rows, kept


def us_holidays(y):
    """紐約證交所固定休市日（VIX 有些休市日仍有數字，要排除）。臨時休市不在內。"""
    D = dt.date
    nth = lambda m, wd, k: D(y, m, 1) + dt.timedelta(days=(wd - D(y, m, 1).weekday()) % 7 + 7 * (k - 1))
    may31 = D(y, 5, 31)
    out = {nth(1, 0, 3), nth(2, 0, 3), may31 - dt.timedelta(days=may31.weekday()), nth(9, 0, 1), nth(11, 3, 4)}
    for m, d in ((1, 1), (6, 19), (7, 4), (12, 25)):
        x = D(y, m, d)
        if x.weekday() == 5 and m == 1:
            continue                              # 元旦在週六：前一天照常開市
        out.add(x + dt.timedelta(days={5: -1, 6: 1}.get(x.weekday(), 0)))
    return {x.isoformat() for x in out}


def find_gaps(groups, vix_dates, today, days=10):
    """最近 days 天缺的交易日。groups＝{市場: {代號: [日期…]}}（市場 US／TW／KS…）。
    美股：Cboe VIX 有收盤、又不是休市日，就應該有價；其他市場：同市場有任何一檔有那一天，就應該有。
    只看每檔自己的頭尾之間（最新一天落後由 stale-check 另外看）。只有一檔的市場沒有對照，查不出來。"""
    lo = (today - dt.timedelta(days=days)).isoformat()
    hol = us_holidays(today.year) | us_holidays(today.year - 1)
    out = []
    for mk, files in groups.items():
        want = {d for ds in files.values() for d in ds if d >= lo}
        if mk == "US":
            want |= {d for d in vix_dates if d >= lo and d not in hol}
        for code, ds in files.items():
            have = set(ds)
            miss = [d for d in sorted(want) if ds and ds[0] < d < ds[-1] and d not in have]
            if miss:
                out.append((code, miss))
    return out


def gaps(today):
    """讀現有檔案跑 find_gaps（個股＋ETF）。"""
    groups = {}
    ecfg = jload(os.path.join(ROOT, "data", "etf", "config.json")) or {}
    items = [(c["code"], c["price"]["yahoo"], dfile(c["code"])) for c in companies()]
    items += [(e["code"], e["yahoo"], os.path.join(ROOT, "data", "etf", "daily", e["code"] + ".json")) for e in ecfg.get("etfs") or []]
    for code, sym, path in items:
        mk = "US" if exch(sym) == US else sym.rsplit(".", 1)[1].replace("TWO", "TW")
        groups.setdefault(mk, {})[code] = [r[0] for r in (jload(path) or {}).get("rows") or []]
    vix = jload(os.path.join(ROOT, "data", "market", "vix-history.json")) or {}
    return find_gaps(groups, [p[0] for p in vix.get("points") or []], today)


def tw_official(kind, stock, d):
    """證交所／櫃買中心官方收盤價（那一天）；None＝官方沒有那天的資料。連不上會丟例外。"""
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import prices_update as PU
    days = (PU.twse_month if kind == "twse" else PU.tpex_month)(stock, d[:7])
    return days.get(d)


def cross_check(pc, rows, old):
    """只核對最新一天；舊的已核對結果沿用（old['check'] 記錄核對過的日期）。回傳 check 說明。"""
    kind = "twse" if pc.get("twse") else ("tpex" if pc.get("tpex") else None)
    if not kind:
        return None
    name = "證交所" if kind == "twse" else "櫃買中心"
    d, c = rows[-1]
    oc = (old or {}).get("check") or {}
    if oc.get("d") == d and oc.get("ok") is not None:
        if oc.get("ok") is False:
            rows[-1][1] = None
        return oc
    try:
        t = tw_official(kind, pc[kind], d)
    except Exception as e:  # noqa: BLE001
        return {"d": d, "ok": None, "src": name, "note": f"未核對：{name}連不上（{type(e).__name__}），先照 Yahoo 收"}
    if t is None:
        return {"d": d, "ok": None, "src": name, "note": f"未核對：{name}還沒有 {d} 的資料"}
    diff = abs(c / t - 1)
    if diff > TOL:
        rows[-1][1] = None
        return {"d": d, "ok": False, "src": name, "note": f"待確認：{d} Yahoo 收盤 {c} 與{name} {t} 差 {diff * 100:.2f}%，這天不採用"}
    return {"d": d, "ok": True, "src": name, "note": f"{d} 收盤價與{name}一致（差 {diff * 100:.2f}%）"}


def calc_for(c, daily):
    D = jload(os.path.join(ROOT, "data", c["code"] + ".json"))
    prices = jload(os.path.join(ROOT, "data", "prices", c["code"] + ".json"))
    th = jload(os.path.join(ROOT, "data", "thesis", c["code"] + ".json"))
    th = th if th and th.get("status") == "approved" else None
    val = PE.compute(D["quarters"], prices) if prices else None
    return DC.compute(H.normq(D, c.get("schema")), D["quarters"], daily, prices, val, th)


def save(code, obj):
    os.makedirs(os.path.dirname(dfile(code)), exist_ok=True)
    with open(dfile(code), "w", encoding="utf8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")


def companies(only=None):
    cfg = jload(os.path.join(ROOT, "companies.json"))
    return [c for c in cfg["companies"] if c.get("enabled") and c.get("price") and (not only or c["code"] == only)]


SIG = None


def track_signals(code, L):
    """估值訊號（±15%）記進 data/daily/_signals.json；只寫檔與 log，不開 issue（每週彙整再看，見 docs/WEEKLY_NEWS_PROMPT.md）。"""
    global SIG
    if not L.get("d"):
        return
    import signals
    if SIG is None:
        SIG = signals.load()
    new = signals.update(SIG, code, L["d"], L.get("caps"))
    signals.save(SIG)
    for ev in new:
        log("估值訊號：" + signals.text(ev))


def pe_summary(files):
    """首頁「本益比（今日）」欄用的小檔 data/daily/_pe.json：每家公司只留最新一天的本益比（不重算，直接抄 calc.latest）。
    files＝{代號: data/daily/<代號>.json 的內容}；沒有 calc 的公司略過。"""
    co = {}
    for code, dd in sorted(files.items()):
        L = ((dd or {}).get("calc") or {}).get("latest") or {}
        if not L.get("d"):
            continue
        co[code] = {"d": L["d"], "pe": L.get("pe"), "why": (L.get("why") or {}).get("pe"), "q": L.get("q"), "fetched": dd.get("fetched")}
    return {"note": "由 tools/prices_daily.py 寫入；數字抄自各公司 data/daily/<代號>.json 的 calc.latest", "co": co}


def write_summary():
    path = os.path.join(ROOT, "data", "daily", "_pe.json")
    out = pe_summary({c["code"]: jload(dfile(c["code"])) for c in companies()})
    if jload(path) != out:
        with open(path, "w", encoding="utf8") as f:
            json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
        log(f"首頁本益比摘要：{len(out['co'])} 家")


def main():
    a = sys.argv[1:]
    only = a[a.index("--company") + 1] if "--company" in a else None
    recalc = "--recalc" in a
    if "--stale-check" in a:
        today = dt.datetime.now(ZoneInfo("Asia/Taipei")).date()
        late = []
        for c in companies(only):
            dd = jload(dfile(c["code"]))
            last = dd["rows"][-1][0] if dd and dd.get("rows") else None
            lim = 4 if exch(c["price"]["yahoo"]) in (US, EXCH[".AS"]) else 12   # 台股、韓股有農曆年長假
            if last is None or (today - dt.date.fromisoformat(last)).days > lim:
                late.append(f"{c['code']}（最後 {last}）")
        log("每日收盤價落後（美股／ASML 超過 4 天、台韓股超過 12 天）：" + ("、".join(late) if late else "無"))
        miss = [] if only else gaps(today)
        log("最近 10 天缺交易日：" + ("、".join(f"{c}（{'、'.join(d)}）" for c, d in miss) if miss else "無"))
        return 1 if late or miss else 0
    refs = restore_refs(a)
    rc = 0
    for c in companies(only):
        code, pc = c["code"], c["price"]
        old = jload(dfile(code))
        try:
            if recalc:
                if not old:
                    continue
                daily = {k: old[k] for k in ("symbol", "currency", "source", "fetched", "rows", "check", "kept") if k in old}
            else:
                rows = fetch_rows(pc["yahoo"], pc.get("from"))
                rows, kept = merge_saved(rows, old, dfile(code), refs)
                chk = cross_check(pc, rows, old)
                if pc.get("twse") or pc.get("tpex"):
                    time.sleep(3.2)               # 證交所／櫃買中心限速
                daily = {"symbol": pc["yahoo"], "currency": pc["currency"], "source": SOURCE,
                         "fetched": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "rows": rows, "check": chk}
                if kept:
                    daily["kept"] = kept          # 來源這次沒給、沿用先前存檔的日期
            calc = calc_for(c, daily)
        except Exception as e:  # noqa: BLE001
            log(f"[{code}] 失敗：{e}")
            rc = 1
            continue
        if old and not recalc and old.get("rows") == daily["rows"] and old.get("check") == daily.get("check"):
            daily["fetched"] = old.get("fetched")   # 收盤價沒變（假日、還沒收盤）：不改檔，避免空提交
        out = dict(daily, calc=calc)
        if out == old:
            log(f"[{code}] 沒有變動")
            continue
        save(code, out)
        L = (calc or {}).get("latest") or {}
        track_signals(code, L)
        log(f"[{code}] {L.get('d')} 收 {L.get('c')}  本益比 {L.get('pe')}  市值 {L.get('mcap')}" + (f"  {daily['check']['note']}" if daily.get("check") else ""))
    write_summary()
    return rc


if __name__ == "__main__":
    sys.exit(main())
