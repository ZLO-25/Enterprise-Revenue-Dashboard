"""網站冒煙測試（CI 用）：用瀏覽器打開首頁、3 個個股頁、市值排名頁、系統健康頁，頁面有 JavaScript 錯誤就失敗；個股頁還要有 #buffett，指標小辭典要有新名詞。
量化回測（首頁 #dca）：跑一次預設回測、切三種顯示篩選；再開 #monthly（每月定期投入）、#vol（大跌與回本）各跑一次，線不對或有 JavaScript 錯誤就失敗（quant()）。個股頁要有「回測這檔」連結。
用法：python3 tools/smoke_test.py [--shots DIR]   （需要 playwright 與 chromium；先 python3 tools/build.py）
外部字型／CDN 載入失敗不算錯誤（CI 可能沒外網），只看頁面自己的 JavaScript 例外與 console.error。"""
import functools, http.server, json, os, re, sys, threading
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = ["/", "/tsmc/", "/nvda/", "/pltr/", "/mcap/", "/etf/", "/13f/", "/status/", "/calendar/", "/futures/", "/futures/intraday/", "/macro/", "/trend/"]
COMPANY_PAGES = ("/tsmc/", "/nvda/", "/pltr/")   # 個股頁（含舊版型台積電、PLTR）必須有巴菲特＋蒙格檢查表 #buffett
IGNORE = ("Failed to load resource", "net::ERR", "fonts.googleapis", "fonts.gstatic")


def quant(pg, base, w, errs):
    """量化回測（首頁 #dca）：載入、用預設參數跑一次回測、切「兩者／只看單筆／只看定期定額」，檢查畫出來的線對不對。
    價格資料（quant/data/）與 Plotly（quant/vendor/）都在 repo 裡，不需要外網。"""
    try:
        pg.goto(base + "/#dca", wait_until="load")
        pg.wait_for_selector("#form-dca button[type=submit]", timeout=20000)
        pg.wait_for_function("document.querySelectorAll('[data-picker=dca] .chip').length > 0", timeout=20000)
        pg.click("#form-dca button[type=submit]")
        pg.wait_for_selector("#chart-dca-value .main-svg", timeout=30000)
    except Exception as e:   # 載入或回測逾時
        errs.append(f"量化回測沒有畫出資產價值圖：{str(e).splitlines()[0]}")
        return
    # 線名是「代號 單筆」「代號 定期定額」（app.js／view-mode.js）
    for v, want in (("ls", ("單筆",)), ("dca", ("定期定額",)), ("both", ("單筆", "定期定額"))):
        try:
            pg.click(f"#dca-view-seg button[data-v={v}]", timeout=5000)
        except Exception:
            errs.append(f"找不到顯示篩選按鈕 {v}（#dca-view-seg）")
            return
        pg.wait_for_timeout(500)
        got = pg.evaluate("""() => ({
            names: document.querySelector('#chart-dca-value').data.map((t) => t.name.split(' ').slice(1).join(' ')),
            pressed: document.querySelector('#dca-view-seg button[aria-pressed=true]')?.dataset.v,
            buys: !!document.querySelector('#chart-dca-buys') })""")
        if not got["names"] or set(got["names"]) != set(want):
            errs.append(f"顯示篩選 {v}：資產價值圖的線是 {sorted(set(got['names']))}，應該是 {list(want)}")
        if got["pressed"] != v:
            errs.append(f"顯示篩選 {v}：按鈕 aria-pressed 是 {got['pressed']}")
        if got["buys"] != (v != "ls"):
            errs.append(f"顯示篩選 {v}：扣款紀錄面板{'不該' if v == 'ls' else '應該'}出現")
    over = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
    if w == 390 and over > 2:
        errs.append(f"量化回測手機版有橫向捲動（多 {over}px）")
    # 每月定期投入（#monthly）：用網址參數（只帶標的）開頁，自動跑一次；要有資產價值圖、每檔 5 張卡片（第 5 張是夏普率／Sortino，2026-11-29）
    try:
        pg.goto(base + "/#monthly?t=SPY,QQQ", wait_until="load")
        pg.wait_for_selector("#chart-monthly-value .main-svg", timeout=30000)
        pg.wait_for_selector("#chart-monthly-pnl .main-svg", timeout=30000)
    except Exception as e:
        errs.append(f"每月定期投入沒有畫出圖：{str(e).splitlines()[0]}")
        return
    got = pg.evaluate("""() => ({ cards: document.querySelectorAll('#out-monthly .cards .card').length,
        lines: document.querySelector('#chart-monthly-value').data.map((t) => t.name) })""")
    if got["cards"] != 10:
        errs.append(f"每月定期投入：2 檔應有 10 張卡片，實際 {got['cards']}")
    # 「最難熬的時候」：每檔一張卡片，裡面要有「資產從高點回落最多的一次」
    worst = pg.evaluate("""() => [...document.querySelectorAll('#out-monthly .q-worst')].map((e) => e.textContent.includes('資產從高點回落最多的一次'))""")
    if len(worst) != 2 or not all(worst):
        errs.append(f"每月定期投入：最難熬的時候應有 2 張卡片、各含「資產從高點回落最多的一次」，實際 {worst}")
    if not any("投入本金" in n for n in got["lines"]):
        errs.append(f"每月定期投入：圖上沒有投入本金線（{got['lines']}）")
    over = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
    if w == 390 and over > 2:
        errs.append(f"每月定期投入手機版有橫向捲動（多 {over}px）")
    # 波動與風險（#vol）：大跌與回本表要出現，換門檻會重畫
    try:
        pg.goto(base + "/#vol?t=SPY,QQQ", wait_until="load")
        pg.wait_for_selector("#vol-dd-body table.data", timeout=30000)
        pg.click("#vol-dd-seg button[data-d='30']", timeout=5000)
        pg.wait_for_timeout(500)
        txt = pg.text_content("#vol-dd-body") or ""
        if "跌 30% 以上共" not in txt:
            errs.append("波動與風險：換成 30% 門檻後，大跌與回本摘要沒有更新")
    except Exception as e:
        errs.append(f"波動與風險沒有畫出大跌與回本：{str(e).splitlines()[0]}")
        return
    over = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
    if w == 390 and over > 2:
        errs.append(f"波動與風險手機版有橫向捲動（多 {over}px）")


def home_layout(pg, w, errs):
    """首頁左右兩欄（2026-12-30）：寬螢幕右欄是「今天該看什麼」＋「市場大事」，捲動時固定；放不下就一欄；任何寬度都不可左右捲、表格不可超出框。"""
    vp = pg.viewport_size
    wides = ((1920, True, 2), (1920, False, 2), (1440, False, 2), (1440, True, 1), (1300, False, 1), (1160, False, 1)) if w > 700 else ((390, False, 1),)
    for ww, sb, cols in wides:
        pg.set_viewport_size({"width": ww, "height": 900})
        pg.wait_for_timeout(250)
        pg.evaluate("v => { document.documentElement.classList.toggle('sb-open', v); scrollTo({ top: 0, behavior: 'instant' }); }", sb)
        pg.wait_for_timeout(400)
        g = pg.evaluate("""() => { const r = s => document.querySelector(s).getBoundingClientRect(), a = r('#homeSide'), m = r('.home-main'), D = document.documentElement;
            const t = r('#coTbl'), x = r('.co-box'); scrollTo({ top: 3000, behavior: 'instant' });
            const o = { two: a.left >= m.right, above: a.bottom <= m.top + 1, over: D.scrollWidth - D.clientWidth, tbl: t.width - x.width, pin: r('#homeSide').top,
                        inside: ['today', 'market'].every(i => document.getElementById(i).closest('#homeSide')) };
            scrollTo({ top: 0, behavior: 'instant' }); return o; }""")
        tag = f"首頁版面 {ww}px（選單{'展開' if sb else '收合'}）"
        if g["two"] != (cols == 2) or (cols == 1 and not g["above"]) or not g["inside"]:
            errs.append(f"{tag} 應為 {cols} 欄：{g}")
        if cols == 2 and not 0 <= g["pin"] <= 40:
            errs.append(f"{tag} 捲動後右欄沒有固定在畫面上：{g}")
        if g["over"] > 2 or g["tbl"] > 1:
            errs.append(f"{tag} 內容超出寬度：{g}")
    if w > 700:   # 分隔線：拖曳會改寬度並記住、超過上限會停、點兩下恢復預設、鍵盤可用
        pg.set_viewport_size({"width": 1920, "height": 900})
        pg.evaluate("document.documentElement.classList.remove('sb-open')")
        pg.wait_for_timeout(300)
        side = lambda: pg.evaluate("(a => Math.round(a.offsetWidth + parseFloat(getComputedStyle(a).marginRight)))(document.getElementById('homeSide'))")
        saved = lambda: pg.evaluate("localStorage.getItem('erd.home.sideW')")

        def drag(dx):
            r = pg.evaluate("(() => { const b = document.getElementById('homeSplit').getBoundingClientRect(); return [b.left + b.width / 2, 450]; })()")
            pg.mouse.move(*r); pg.mouse.down(); pg.mouse.move(r[0] + dx, 450, steps=5); pg.mouse.up(); pg.wait_for_timeout(200)
        bar = pg.evaluate("""() => { const a = document.getElementById('homeSide'), cs = getComputedStyle(a); return { cls: a.classList.contains('soft-scroll'), sw: cs.scrollbarWidth, more: a.classList.contains('more-down'), need: a.scrollHeight > a.clientHeight + 4 }; }""")
        if not bar["cls"] or bar["sw"] != "auto" or bar["more"] != bar["need"]:
            errs.append(f"首頁右欄的捲軸樣式或淡出狀態不對（scrollbar-width 一設就會變回系統捲軸）：{bar}")
        w0 = side(); drag(-120); w1, s1 = side(), saved()
        pg.reload(wait_until="load"); pg.wait_for_timeout(600)
        pg.evaluate("document.documentElement.classList.remove('sb-open')"); pg.wait_for_timeout(300); wr = side(); drag(-3000); w2 = side(); left = pg.evaluate("document.querySelector('.home-main').offsetWidth")
        drag(3000); w3 = side(); pg.focus("#homeSplit"); pg.keyboard.press("ArrowLeft"); w4 = side(); pg.dblclick("#homeSplit", position={"x": 14, "y": 450}); pg.wait_for_timeout(200); w5, s5 = side(), saved()
        if abs(w1 - w0 - 120) > 2 or wr != w1 or s1 != str(w1) or left < 618 or w2 <= w1 or w3 != 300 or w4 != 316 or w5 != w0 or s5 is not None:
            errs.append(f"首頁分隔線異常：預設 {w0}、拖 120 → {w1}（存 {s1}、重新整理後 {wr}）、拖到底 {w2}（左欄 {left}）、縮到底 {w3}、方向鍵 {w4}、點兩下 {w5}（存 {s5}）")
    pg.evaluate("document.documentElement.classList.remove('sb-open')")
    pg.set_viewport_size(vp)
    pg.wait_for_timeout(300)


def wide_layout(pg, path, errs):
    """寬螢幕版面（2026-12-30）：大師持股與 ETF 一排 3 張、總經目錄在右側固定、行事曆右欄；卡片裡的表格不可被切掉。"""
    vp = pg.viewport_size
    # 選單收合、捲動後：左上角浮動的 ☰ 按鈕不可蓋到章節連結或內容；1440px 也要一排 3 張
    for ww in (1280, 1360, 1440):
        pg.set_viewport_size({"width": ww, "height": 900})
        pg.wait_for_timeout(300)
        o = pg.evaluate("""() => { const f = document.querySelector('.sb-fab').getBoundingClientRect(), cols = s => { const e = document.querySelector(s); return e ? getComputedStyle(e).gridTemplateColumns.split(' ').length : 0; };
            const x = e => { const g = document.createRange(); g.selectNodeContents(e); return g.getBoundingClientRect().left; };
            return { fab: f.right, nav: x(document.querySelector('.homelink')), h1: x(document.querySelector('main h1')), n: Math.max(cols('.f13-grid'), cols('.ef-grid')) }; }""")
        if o["nav"] < o["fab"] or o["h1"] < o["fab"]:
            errs.append(f"{ww}px ☰ 按鈕蓋到內容：{o}")
        if ww == 1440 and o["n"] not in (0, 3):
            errs.append(f"1440px 應一排 3 張卡片：{o}")
    pg.set_viewport_size({"width": 1700, "height": 900})
    pg.wait_for_timeout(500)
    pin = pg.evaluate("""() => { const e = document.querySelector('.pg > .secnav, .cl-side'); if (!e) return null; scrollTo({ top: 2000, behavior: 'instant' }); const t = e.getBoundingClientRect().top; scrollTo({ top: 0, behavior: 'instant' }); return t; }""")
    if pin is not None and not 0 <= pin <= 80:
        errs.append(f"1700px 右欄捲動後沒有固定在畫面上（top {pin}）")
    g = pg.evaluate("""() => { const L = s => { const e = document.querySelector(s); return e && e.getBoundingClientRect(); }, cols = s => { const e = document.querySelector(s); return e ? getComputedStyle(e).gridTemplateColumns.split(' ').length : 0; };
        const m = L('main'), n = L('.secnav'), a = L('.cl-side'), u = L('#upcoming');
        return { f13: cols('.f13-grid'), etf: cols('.ef-grid'), toc: !!n && n.left >= m.right, cal: !!a && a.left >= u.right && Math.abs(a.top - u.top) < 2,
                 cut: [...document.querySelectorAll('.f13-card .f13-scroll, .ef-grid .ef-scroll')].filter(e => e.scrollWidth > e.clientWidth + 2).length, over: document.documentElement.scrollWidth - innerWidth }; }""")
    has = lambda f: os.path.exists(os.path.join(ROOT, "data", *f.split("/")))
    if (path == "/13f/" and has("13f/latest.json") and g["f13"] != 3) or (path == "/etf/" and has("etf/latest.json") and g["etf"] != 3) or (path == "/macro/" and not g["toc"]) or (path == "/calendar/" and not g["cal"]):
        errs.append(f"1700px 寬螢幕版面不對：{g}")
    if g["cut"] or g["over"] > 2:
        errs.append(f"1700px 表格被切掉或頁面可左右捲：{g}")
    pg.set_viewport_size(vp)
    pg.wait_for_timeout(300)


def stale_cache(b, base):
    """「舊檔混新檔」（2026-11-20 事故）：GitHub Pages 檔案 max-age=600，使用者瀏覽器可能留著舊的 engine.js 或 view.html。
    用 route 攔截模擬 HTTP 快取：指定的檔案一直回舊版，直到 loader.js 開始自動復原（Playwright 看不到 cache:"reload" 的標頭，
    所以用「有人用 fetch 去抓 loader.js」當作復原開始的訊號；正常載入 loader.js 是 <script>，不是 fetch）。
    舊版內容在測試內自己做（拿現在的檔案改壞），不依賴 git 歷史。回傳錯誤清單。"""
    engine = open(os.path.join(ROOT, "quant/js/engine.js"), encoding="utf8").read()
    view = open(os.path.join(ROOT, "quant/view.html"), encoding="utf8").read()
    old_engine = re.sub(r"export function drawdownEpisodes\b", "function drawdownEpisodes_old", engine)   # 少了一個 export
    old_view = view.replace('id="form-monthly"', 'id="form-monthly-old"')                                  # 少了 #form-monthly
    assert old_engine != engine and old_view != view
    errs = []

    def run(name, stale, heals, expect_ok, expect_navs, init=None):
        """stale：{路徑: (舊內容, content-type, 只有無 ?v= 的網址才舊)}；heals：被強制重抓後是否換回新版；expect_navs：頁面主文件載入次數（含自動重新整理）"""
        ctx = b.new_context()
        if init:
            ctx.add_init_script(init)
        pg = ctx.new_page()
        healed, navs, fetched = [False], [0], set()
        pg.on("request", lambda r: navs.__setitem__(0, navs[0] + 1) if r.resource_type == "document" and r.frame == pg.main_frame else None)

        def route(r):
            req = r.request
            u = re.match(r"https?://[^/]+/([^?#]*)(\?[^#]*)?", req.url)
            path, query = u.group(1), u.group(2) or ""
            if req.resource_type == "fetch" and path.startswith("quant/"):
                fetched.add(path + ("?v" if "v=" in query else ""))
                if path == "quant/loader.js" and heals:
                    healed[0] = True   # 復原開始：之後所有請求都拿到新檔（模擬強制重抓更新了快取）
            if path in stale and req.resource_type != "document" and not healed[0]:
                body, ctype, unversioned_only = stale[path]
                if not (unversioned_only and "v=" in query):
                    return r.fulfill(body=body, content_type=ctype)
            r.continue_()
        ctx.route("**/*", route)
        try:
            pg.goto(base + "/#dca", wait_until="load")
            pg.wait_for_timeout(500)
            if expect_ok:
                pg.wait_for_selector("#form-dca button[type=submit]", timeout=20000)
                pg.wait_for_function("document.querySelectorAll('[data-picker=dca] .chip').length > 0", timeout=20000)
                pg.click("#form-dca button[type=submit]")
                pg.wait_for_selector("#chart-dca-value .main-svg", timeout=30000)
            else:
                pg.wait_for_function("document.getElementById('quant-dca-view').innerText.includes('Ctrl+F5')", timeout=20000)
                pg.wait_for_timeout(1500)   # 再等一下，確認沒有繼續重新載入
        except Exception as e:
            errs.append(f"舊檔混新檔「{name}」：{str(e).splitlines()[0]}")
        if heals and expect_navs > 1:   # 復原要同時重抓有版本與無版本的網址
            for path in stale:
                for want in (path, path + "?v"):
                    if want not in fetched:
                        errs.append(f"舊檔混新檔「{name}」：自動復原沒有重抓 {want}")
        if navs[0] != expect_navs:
            errs.append(f"舊檔混新檔「{name}」：頁面載入 {navs[0]} 次，應該是 {expect_navs} 次（自動復原只能重新整理一次）")
        ctx.close()

    js = lambda t: (t, "application/javascript", False)
    # (a) 舊的、沒有版本號的 engine.js 還在快取：新版 app.js 的 import 帶 ?v=，根本不會用到它 → 不需要重新整理
    run("a 無版本舊 engine.js", {"quant/js/engine.js": (old_engine, "application/javascript", True)}, True, True, 1)
    # (b) 連帶 ?v= 的 engine.js 都是舊的（快取卡在同一個網址）：第一次載入失敗 → 強制重抓 → 重新整理一次後正常
    run("b 舊 engine.js 自動復原", {"quant/js/engine.js": js(old_engine)}, True, True, 2)
    # (c) view.html 是舊的：新 app.js 找不到新元素 → 同上
    run("c 舊 view.html 自動復原", {"quant/view.html": (old_view, "text/html", False)}, True, True, 2)
    # (d) 永遠是舊的（強制重抓也救不了）：只重新整理一次，然後顯示 Ctrl+F5 的說明，不會無限重載
    run("d 救不回來時不無限重載", {"quant/js/engine.js": js(old_engine)}, False, False, 2)
    # (e) sessionStorage 可讀不可寫（舊版 Safari 無痕）：旗標寫不進去就不重新整理，直接顯示說明（否則會無限重載）
    run("e 旗標寫不進去時不重載", {"quant/js/engine.js": js(old_engine)}, True, False, 1,
        init="Storage.prototype.setItem = function () { throw new Error('QuotaExceededError'); };")
    return errs


F13_FIX = {
    "latest.json": {"fetched": "2026-11-28T00:00Z", "managers": {
        "berkshire": {"period": "2026-09-30", "filed": "2026-11-14", "form": "13F-HR", "url": "https://www.sec.gov/x", "amended": False, "holdingsKnown": True, "count": 2, "totalValue": 3000000000,
                      "periods": ["2026-09-30", "2026-06-30"], "top10": [
                          {"cusip": "037833100", "name": "APPLE INC", "cls": "COM", "value": 2000000000, "shares": 10, "type": "SH", "putCall": "", "pct": 66.6667, "chg": "reduce", "chgPct": -4.5, "prev": 11, "code": "aapl"},
                          {"cusip": "X", "name": "SOME VERY LONG ISSUER NAME HOLDINGS CORPORATION INTERNATIONAL", "cls": "COM", "value": 1000000000, "shares": 5, "type": "SH", "putCall": "", "pct": 33.3333, "chg": "new", "chgPct": None, "prev": 0, "code": None}]},
        "pershing": {"period": "2026-09-30", "filed": "2026-11-16", "form": "13F-NT", "url": "https://www.sec.gov/y", "amended": False, "holdingsKnown": False, "count": 0, "totalValue": None,
                     "notice": {"by": [{"name": "PERSHING SQUARE INC.", "cik": "1", "file": "028-25746"}]}, "periods": ["2026-09-30"], "top10": []}}},
    "by-company.json": {"fetched": "x", "period": "2026-09-30", "latestByManager": {"berkshire": "2026-09-30", "pershing": "2026-09-30"}, "notCovered": {},
                        "companies": {"aapl": {"cusipsKnown": True, "managers": [{"id": "berkshire", "period": "2026-09-30", "shares": 10, "value": 2000000000, "pct": 66.6667, "chg": "reduce", "chgPct": -4.5}]},
                                      "nvda": {"cusipsKnown": False, "managers": []}}},
}


def f13_fixture(b, base):
    """data/13f 沒有檔案時，用 route 攔截塞假資料（不寫進 repo）：卡片、NT 提示、對照表要畫出來，手機不可橫向捲動，不可有 JS 錯誤。"""
    import json as _json
    errs = []
    for w, h in ((1280, 900), (390, 800)):
        ctx = b.new_context(viewport={"width": w, "height": h})
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(f"例外：{e}"))
        pg.on("console", lambda m: errs.append("console.error：" + m.text) if m.type == "error" and not any(x in m.text for x in IGNORE) else None)

        def route(r):
            name = r.request.url.split("/data/13f/")[-1].split("?")[0]
            if name in F13_FIX:
                return r.fulfill(body=_json.dumps(F13_FIX[name]), content_type="application/json")
            if name == "config.json":
                return r.continue_()
            r.fulfill(status=404, body="")
        ctx.route("**/data/13f/*", route)
        pg.goto(base + "/13f/", wait_until="load")
        try:
            pg.wait_for_selector("#f13Body .f13-card table.f13-tbl", timeout=8000)
            pg.wait_for_selector("#f13Matrix .f13-mx", timeout=8000)
        except Exception as e:
            errs.append(f"{w}px 沒有畫出卡片或對照表：{str(e).splitlines()[0]}")
            ctx.close()
            continue
        txt = pg.text_content("#f13Body") or ""
        if "持股待確認" not in txt:
            errs.append(f"{w}px 13F-NT 卡片沒有「持股待確認」")
        if not pg.query_selector("#f13Body a.f13-star[href='../aapl/']"):
            errs.append(f"{w}px 本站公司沒有 ★ 連結")
        mx = pg.text_content("#f13Matrix") or ""
        if "待確認" not in mx or "66.7%" not in mx:
            errs.append(f"{w}px 對照表內容不對：{mx[:80]}")
        over = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        if over > 2:
            errs.append(f"{w}px 大師持股頁有橫向捲動（多 {over}px）")
        for theme in ("dark", "light"):
            pg.evaluate("t => document.documentElement.setAttribute('data-theme', t)", theme)
            pg.wait_for_timeout(100)
        if w == 390 and os.environ.get("F13_SHOT"):
            pg.screenshot(path=os.environ["F13_SHOT"], full_page=True)
        # 個股頁的 13F 參考一行（讀 by-company.json）
        pg.goto(base + "/aapl/", wait_until="load")
        try:
            pg.wait_for_selector("#f13ref", timeout=8000)
            t = pg.text_content("#f13ref") or ""
            if "1 位大師持有" not in t or "減碼 1" not in t:
                errs.append(f"{w}px 個股頁 13F 一行內容不對：{t[:80]}")
        except Exception as e:
            errs.append(f"{w}px 個股頁沒有 #f13ref：{str(e).splitlines()[0]}")
        ctx.close()
    return errs


def main():
    shots = sys.argv[sys.argv.index("--shots") + 1] if "--shots" in sys.argv else None
    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a, **k):
            pass
    H = functools.partial(Q, directory=ROOT)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    bad = 0
    with sync_playwright() as p:
        b = p.chromium.launch(**({"executable_path": os.environ["PW_CHROMIUM"]} if os.environ.get("PW_CHROMIUM") else {}))
        for w, h in ((1280, 900), (390, 800)):
            pg = b.new_page(viewport={"width": w, "height": h})
            errs = []
            pg.on("pageerror", lambda e: errs.append(f"例外：{e}"))
            pg.on("console", lambda m: errs.append("console.error：" + m.text) if m.type == "error" and not any(x in m.text for x in IGNORE) else None)
            for path in PAGES:
                errs.clear()
                pg.goto(base + path, wait_until="load")
                pg.wait_for_timeout(1200)
                over = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
                if path in COMPANY_PAGES and not pg.query_selector("#buffett"):
                    errs.append("個股頁沒有 #buffett（巴菲特＋蒙格檢查表）")
                if path in COMPANY_PAGES and len(pg.query_selector_all(".bt-link a")) != 2:
                    errs.append("個股頁沒有「回測這檔」的兩個連結（.bt-link）")
                if path in COMPANY_PAGES and "盈餘殖利率" not in (pg.text_content("#gloss") or ""):
                    errs.append("個股頁的指標小辭典沒有巴菲特＋蒙格的新名詞（BUFFETT.GLOSS）")
                if path == "/status/":
                    # 自動工作、Claude 排程、不定期工作三張表：欄位（頻率）、做法、重試都要有；不定期工作要有灰點
                    for tid in ("stAct", "stRou", "stOnd"):
                        txt = pg.text_content("#" + tid) or ""
                        if "頻率" not in txt or "做法：" not in txt or "重試：" not in txt:
                            errs.append(f"系統健康頁 #{tid} 缺少頻率／做法／重試欄位")
                    if not pg.query_selector("#ondemand .st-dot.gray"):
                        errs.append("系統健康頁沒有「不定期工作」區塊的灰點")
                if path in ("/13f/", "/etf/", "/macro/", "/calendar/") and w == 1280:
                    wide_layout(pg, path, errs)
                if path == "/13f/":
                    txt = pg.text_content("#f13Body") or ""
                    if not os.path.exists(os.path.join(ROOT, "data", "13f", "latest.json")) and "資料尚未抓取" not in txt:
                        errs.append("大師持股頁沒有資料檔時應顯示「資料尚未抓取」")
                if path == "/trend/":
                    if not pg.query_selector("#trBody .tr-card"):
                        errs.append("世界趨勢月報頁沒有 #trBody .tr-card")
                    if not pg.query_selector("#trLedger table"):
                        errs.append("世界趨勢月報頁沒有 #trLedger table")
                if path == "/macro/":
                    buy_txt = pg.text_content("#mxBuyTbl") or ""
                    sup_txt = pg.text_content("#mxSupTbl") or ""
                    if "SpaceX" not in buy_txt or "Anthropic" not in buy_txt:
                        errs.append("總經頁 #mxBuyTbl 缺少 SpaceX 或 Anthropic")
                    if not sup_txt or "台積電" not in sup_txt:
                        errs.append("總經頁 #mxSupTbl 沒有渲染供應鏈資料")
                    if pg.query_selector("#mxBuyTbl a[href*='anthropic']"):
                        errs.append("總經頁 #mxBuyTbl 不應產生指向 anthropic/ 的死連結")
                    for cx_code in ("meta", "tsmc"):
                        pg.click(f"#cxr-{cx_code}", timeout=5000)
                        pg.wait_for_timeout(200)
                        det_vis = pg.evaluate(f"() => !document.getElementById('cxd-{cx_code}').hidden && !!document.querySelector('#cxc-{cx_code} svg')")
                        if not det_vis:
                            errs.append(f"總經頁展開 {cx_code} 資本支出抽屜失敗或缺少 SVG 長條圖")
                    # 切換範圍鈕（近 3 年 / 近 5 年 / 近 10 年 / 全部）確認明細表列數隨之改變（預設近 3 年）
                    cnt12 = pg.evaluate("document.querySelectorAll('#cxd-meta .cx-hist-tbl tr').length")
                    pg.click("#cxd-meta button[data-cr='20']", timeout=5000)
                    pg.wait_for_timeout(150)
                    cnt20 = pg.evaluate("document.querySelectorAll('#cxd-meta .cx-hist-tbl tr').length")
                    pg.click("#cxd-meta button[data-cr='40']", timeout=5000)
                    pg.wait_for_timeout(150)
                    cnt40 = pg.evaluate("document.querySelectorAll('#cxd-meta .cx-hist-tbl tr').length")
                    pg.click("#cxd-meta button[data-cr='0']", timeout=5000)
                    pg.wait_for_timeout(150)
                    cnt_all = pg.evaluate("document.querySelectorAll('#cxd-meta .cx-hist-tbl tr').length")
                    if not (cnt12 < cnt20 < cnt40 <= cnt_all):
                        errs.append(f"總經頁資本支出明細範圍切換異常：3年={cnt12}, 5年={cnt20}, 10年={cnt40}, 全部={cnt_all}")
                    trows = pg.evaluate("document.querySelectorAll('#mxTrendTbl tr').length")
                    tna = pg.evaluate("document.querySelectorAll('#mxTrendTbl .tr-tip').length")
                    if trows < 20 or "四大雲端合計" not in (pg.text_content("#mxTrendTbl") or ""):
                        errs.append(f"總經頁資本支出趨勢表沒有渲染（列數 {trows}）")
                    if tna:
                        pg.evaluate("document.querySelector('#mxTrendTbl .tr-tip').scrollIntoView({block: 'center', behavior: 'instant'})")
                        pg.wait_for_timeout(200)   # 頁面設了平滑捲動，一定要用 behavior instant（否則捲動事件會在點擊後收起提示）
                        pg.click("#mxTrendTbl .tr-tip", timeout=5000)
                        pg.wait_for_timeout(150)
                        if not pg.evaluate("!!document.querySelector('.gl-tip') && !document.querySelector('.gl-tip').hidden && document.querySelector('.gl-tip').textContent.length > 3"):
                            errs.append("總經頁趨勢表「—」點一下沒有顯示原因")
                    over = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
                # 參考用章節：手機預設收合、桌機照常展開（assets/fold.js）
                folds = pg.evaluate("[...document.querySelectorAll('section[data-fold]:not([hidden])')].map(s => [s.id, s.offsetHeight, !!s.querySelector('.fold-btn')])")
                if path in COMPANY_PAGES + ("/macro/",) and len(folds) < 3:
                    errs.append(f"應該有可收合的參考章節（data-fold），只找到 {len(folds)} 個")
                for sid, hh, btn in folds:
                    if not btn or (hh > 120 if w == 390 else hh < 120):
                        errs.append(f"#{sid} {'手機應預設收合' if w == 390 else '桌機應展開'}（高 {hh}px，按鈕 {btn}）")
                if folds and w == 390:
                    pg.evaluate("id => { location.hash = '#' + id; }", folds[0][0])
                    pg.wait_for_timeout(200)
                    if pg.evaluate("id => document.getElementById(id).classList.contains('is-folded')", folds[0][0]):
                        errs.append(f"用錨點 #{folds[0][0]} 跳過來時沒有自動展開")
                if path == "/":
                    # 市場大事：檔案裡有幾則就要畫出幾則，每則都要有來源連結
                    mk = json.load(open(os.path.join(ROOT, "data", "market", "news.json"), encoding="utf8"))["items"]
                    got = pg.evaluate("[...document.querySelectorAll('#mkList li')].filter(l => l.querySelector('.mk-meta a[target=_blank]')).length")
                    if got < len([x for x in mk if x["open"]]) or got > len(mk):
                        errs.append(f"市場大事應有 {len(mk)} 則，實際 {got}")
                    home_layout(pg, w, errs)
                    # 體質記分板：一列一家公司；選「全部」後每一組欄位都不可以比畫面寬
                    pg.click('#scoreSec button[data-sec="全部"]', timeout=5000)
                    rows, want = pg.evaluate("[document.querySelectorAll('#scoreTbl tbody tr').length, Number(document.querySelector('#scoreSec button[data-sec=全部] .n').textContent)]")
                    if rows != want or rows < 20:
                        errs.append(f"記分板應有 {want} 列，實際 {rows}")
                    for g in ("steady", "earn", "price", "grow"):
                        pg.evaluate("g => document.querySelector(`#scoreSeg button[data-g=${g}]`).click()", g)
                        over = max(over, pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth"))
                if w == 390 and over > 2:
                    errs.append(f"手機版有橫向捲動（多 {over}px）")
                if shots:
                    os.makedirs(shots, exist_ok=True)
                    pg.screenshot(path=os.path.join(shots, f"{path.strip('/') or 'home'}-{w}.png"), full_page=False)
                print(("✗" if errs else "✓"), w, path, *errs)
                bad += bool(errs)
            errs.clear()
            quant(pg, base, w, errs)
            print(("✗" if errs else "✓"), w, "/#dca、#monthly、#vol（量化回測）", *errs)
            bad += bool(errs)
        errs = f13_fixture(b, base)
        print(("✗" if errs else "✓"), "大師持股頁（假資料）手機與桌機", *errs)
        bad += bool(errs)
        errs = stale_cache(b, base)
        print(("✗" if errs else "✓"), "量化回測：舊檔混新檔（快取事故）自動復原", *errs)
        bad += bool(errs)
        b.close()
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
