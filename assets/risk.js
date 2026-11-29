/* 風險指標（年化報酬、最大回撤、夏普率、Sortino）：全站唯一的計算處
 *
 *   回測頁（quant/）、ETF 頁（etf/）、個股頁「今日股價」都呼叫這支檔，所以同一段價格算出來的數字一定一樣。
 *   純函式、不碰畫面。瀏覽器：window.ERDRisk；Node（測試 quant/tests/risk.test.mjs）：module.exports。
 *
 *   每一期報酬 r = 今天的值 ÷ 上一個值 − 1
 *   每一期無風險報酬 rf = (1 + 年利率)^(相隔日曆天 ÷ 365.25) − 1   ← 依當時的利率，不是用今天的利率
 *   超額報酬 e = r − rf
 *
 *   年化報酬 ＝ (期末 ÷ 期初)^(1 ÷ 年數) − 1
 *   最大回撤 ＝ 從之前最高點往下跌最深的幅度（負數）
 *   夏普率   ＝ e 的平均 ÷ e 的標準差 × √(每年幾期)          → 每承受 1 份波動，換到幾份超額報酬
 *   Sortino  ＝ e 的平均 ÷ √(平均(min(e, 0)²)) × √(每年幾期)  → 只把「輸給無風險利率」的那些期當成風險
 *
 *   無風險利率（quant/data/rates.json，只由 GitHub Actions rates-weekly 寫入）：
 *     美元 → us_tbill3m（FRED TB3MS，美國 3 個月期國庫券月平均）
 *     台幣 → tw_policy（台灣央行重貼現率；台灣沒有可用的長期短天期國庫券序列，用它代替，頁面會寫）
 *     其他幣別 → 沒有資料：夏普率、Sortino 不算，寫原因（不拿美元利率硬套）
 *   最近 1～2 個月 TB3MS 還沒公布時沿用最後一個月（最多 2 個月，頁面註明）；更早沒有資料 → 不算、寫原因。
 */
(function (root) {
  "use strict";
  var DAY = 86400000;
  var toDay = function (iso) { var p = iso.split("-"); return Math.round(Date.UTC(+p[0], +p[1] - 1, +p[2]) / DAY); };
  var MAX_CARRY = 2;          // 最近幾個月還沒公布時，最多沿用幾個月
  var SHORT_YEARS = 3;        // 不到 3 年標「樣本短」

  /** 依幣別挑無風險利率。回傳 { kind, label, src, url, get(iso) → {v, carried} | null, first, last } 或 null */
  function rfFor(rates, currency) {
    var S = rates && rates.series;
    if (!S) return null;
    var cur = (currency || "").toUpperCase();
    if (cur === "USD" && S.us_tbill3m && S.us_tbill3m.points && S.us_tbill3m.points.length) return monthly(S.us_tbill3m, "美國 3 個月期國庫券", "FRED TB3MS 月平均");
    if (cur === "TWD" && S.tw_policy && S.tw_policy.points && S.tw_policy.points.length) return steps(S.tw_policy, "台灣央行重貼現率（代替，台灣沒有長期的短天期國庫券序列）", "中央銀行開放資料");
    return null;
  }
  function monthly(s, label, short) {
    var m = {}, pts = s.points;
    pts.forEach(function (p) { m[String(p[0]).slice(0, 7)] = p[1]; });
    var first = String(pts[0][0]).slice(0, 7), last = String(pts[pts.length - 1][0]).slice(0, 7);
    var mIdx = function (ym) { return +ym.slice(0, 4) * 12 + (+ym.slice(5, 7) - 1); };
    return {
      kind: "monthly", label: label, src: short || s.source, url: s.url, first: first, last: last,
      get: function (iso) {
        var ym = iso.slice(0, 7);
        if (m[ym] != null) return { v: m[ym], carried: false };
        if (ym > last && mIdx(ym) - mIdx(last) <= MAX_CARRY) return { v: m[last], carried: true };
        return null;
      },
    };
  }
  function steps(s, label, short) {
    var pts = s.points;
    return {
      kind: "changes", label: label, src: short || s.source, url: s.url, first: String(pts[0][0]), last: s.through || String(pts[pts.length - 1][0]),
      get: function (iso) {
        if (iso < pts[0][0]) return null;
        var lo = 0, hi = pts.length - 1;
        while (lo < hi) { var mid = (lo + hi + 1) >> 1; if (pts[mid][0] <= iso) lo = mid; else hi = mid - 1; }
        return { v: pts[lo][1], carried: false };
      },
    };
  }

  /**
   * dates：["YYYY-MM-DD", …]（遞增）；values：同長度的正數（價格或資產淨值，不能有外部資金進出）。
   * opts：{ rf: rfFor(...) 的結果或 null, start, end }（start／end 選填，含頭含尾）
   * 回傳 { start, end, years, n, cagr, mdd, mddPeak, mddTrough, vol, sharpe, sortino, short, rfAvg, carried, why } 或 { error }
   *   why：夏普率、Sortino 算不出來的原因（null＝有算）
   */
  function stats(dates, values, opts) {
    opts = opts || {};
    var D = [], V = [];
    for (var i = 0; i < dates.length; i++) {
      var d = dates[i], v = values[i];
      if (opts.start && d < opts.start) continue;
      if (opts.end && d > opts.end) continue;
      if (v == null || !(v > 0) || !isFinite(v)) continue;   // null 收盤價跳過（不補）
      D.push(d); V.push(v);
    }
    var n = V.length;
    if (n < 3) return { error: "資料不足（少於 3 個交易日）" };
    var d0 = toDay(D[0]), d1 = toDay(D[n - 1]);
    var years = Math.max((d1 - d0) / 365.25, 1 / 365.25);

    // 最大回撤
    var peak = V[0], pk = 0, mdd = 0, from = 0, to = 0;
    for (i = 1; i < n; i++) {
      if (V[i] > peak) { peak = V[i]; pk = i; }
      var dd = V[i] / peak - 1;
      if (dd < mdd) { mdd = dd; from = pk; to = i; }
    }

    var r = [], e = [], rfMissing = null, carried = false, rfSum = 0, prevDay = d0;
    for (i = 1; i < n; i++) {
      var day = toDay(D[i]);
      var ri = V[i] / V[i - 1] - 1;
      r.push(ri);
      if (opts.rf && !rfMissing) {
        var g = opts.rf.get(D[i - 1]);   // 用這一期「開始那天」的利率
        if (!g) rfMissing = D[i - 1];
        else {
          if (g.carried) carried = true;
          rfSum += g.v;
          e.push(ri - (Math.pow(1 + g.v / 100, (day - prevDay) / 365.25) - 1));
        }
      }
      prevDay = day;
    }
    var perYear = r.length / years;
    var mean = function (a) { var s = 0; for (var k = 0; k < a.length; k++) s += a[k]; return s / a.length; };
    var sd = function (a, m) { var s = 0; for (var k = 0; k < a.length; k++) s += (a[k] - m) * (a[k] - m); return Math.sqrt(s / (a.length - 1)); };
    var mr = mean(r);
    var out = {
      start: D[0], end: D[n - 1], years: years, n: n,
      cagr: Math.pow(V[n - 1] / V[0], 1 / years) - 1,
      mdd: mdd, mddPeak: D[from], mddTrough: D[to],
      vol: sd(r, mr) * Math.sqrt(perYear),
      sharpe: null, sortino: null, rfAvg: null, carried: false,
      short: years < SHORT_YEARS, why: null,
    };
    if (!opts.rf) out.why = opts.rfWhy || "沒有這個幣別的無風險利率資料";
    else if (rfMissing) out.why = "無風險利率（" + opts.rf.label + "）在 " + rfMissing.slice(0, 7) + " 沒有資料（資料從 " + opts.rf.first.slice(0, 7) + " 起，到 " + opts.rf.last.slice(0, 7) + "）";
    else {
      var me = mean(e), se = sd(e, me), dn = 0;
      for (i = 0; i < e.length; i++) if (e[i] < 0) dn += e[i] * e[i];
      dn = Math.sqrt(dn / e.length);
      out.sharpe = se > 0 ? (me / se) * Math.sqrt(perYear) : null;
      out.sortino = dn > 0 ? (me / dn) * Math.sqrt(perYear) : null;
      out.rfAvg = rfSum / e.length;
      out.carried = carried;
    }
    return out;
  }

  // ---- 顯示用（三個頁面共用同一套文字，教別人時才一致）----
  var fmt = function (x, d) { return x == null || !isFinite(x) ? "—" : x.toFixed(d == null ? 2 : d); };
  var pct = function (x) { return x == null || !isFinite(x) ? "—" : (x > 0 ? "+" : "") + (x * 100).toFixed(1) + "%"; };
  var TIP = {
    cagr: "年化報酬：把這段期間的總報酬，換算成「平均每年賺幾 %」（複利）。",
    mdd: "最大回撤：從之前最高點往下跌最深的一次。−40% 就是「最慘的時候帳面少了四成」。長期持有的人先問自己：這個跌幅我抱得住嗎？",
    sharpe: "夏普率 ＝（報酬 − 無風險利率）÷ 波動。每承受 1 份上下震盪，換到幾份「比放定存多出來的報酬」。大約 >1 算不錯、<0 代表還輸給無風險利率。缺點：大漲也被算成風險。只拿同類比（ETF 比 ETF、策略比策略）。",
    sortino: "Sortino：和夏普率一樣，但只把「輸給無風險利率」的下跌當成風險，大漲不扣分。大漲股看它比看夏普率公平。",
    short: "樣本短：不到 3 年，夏普率、Sortino 很容易因為一兩段行情大幅跳動，參考就好。",
  };
  /** 一句來源說明（頁面每一區都附） */
  function rfNote(rf, s) {
    if (!rf) return "夏普率、Sortino：" + ((s && s.why) || "沒有這個幣別的無風險利率資料") + "，所以不算。";
    var t = "無風險利率：" + rf.label + (s && s.rfAvg != null ? "（期間平均 " + s.rfAvg.toFixed(2) + "%）" : "") + "，" + rf.src + "。";
    if (s && s.carried) t += "最近一個月還沒公布，沿用上個月。";
    if (s && s.why) t += "夏普率、Sortino：" + s.why + "，所以不算。";
    return t;
  }

  /* 說明小視窗（跟首頁記分板同一種做法）：滑鼠移入顯示、移開消失；鍵盤 Tab 到也會顯示；觸控點一下顯示、再點或點別處收起。
     tip(key) 回傳一個 ⓘ；第一次呼叫時才裝事件（整頁共用一個小視窗）。key 是 TIP 的鍵，或直接給說明文字。 */
  var tipEl = null, tipCur = null, tipAt = 0;
  function installTips() {
    if (tipEl || typeof document === "undefined") return;
    var css = document.createElement("style");
    css.textContent = ".rk-tip{cursor:help;color:var(--muted,#6b6a65);font-size:.85em;margin-left:2px;border-radius:4px;outline-offset:2px}" +
      ".rk-tip:hover,.rk-tip.on{color:var(--ink,#141413)}" +
      ".rk-pop{position:fixed;z-index:80;max-width:min(320px,calc(100vw - 24px));padding:8px 10px;border-radius:8px;border:1px solid var(--line,#ddd);" +
      "background:var(--surface,#fff);color:var(--ink-2,#3d3d3a);font-size:.8rem;line-height:1.55;box-shadow:0 6px 20px rgba(0,0,0,.18);pointer-events:none;text-align:left;font-weight:400;white-space:normal}" +
      ".rk-pop[hidden]{display:none}.rk-short{font-size:.75em;padding:0 5px;border-radius:999px;border:1px solid currentColor;color:var(--warn,#a5620a);margin-left:4px;white-space:nowrap}";
    document.head.appendChild(css);
    tipEl = document.createElement("div"); tipEl.className = "rk-pop"; tipEl.id = "rkTip"; tipEl.setAttribute("role", "tooltip"); tipEl.hidden = true;
    document.body.appendChild(tipEl);
    var show = function (el) {
      if (tipCur) tipCur.classList.remove("on");
      tipAt = Date.now(); tipCur = el; el.classList.add("on");
      var k = el.getAttribute("data-rk"); tipEl.textContent = TIP[k] || k; tipEl.hidden = false;
      var r = el.getBoundingClientRect(), t = tipEl.getBoundingClientRect(), vw = document.documentElement.clientWidth;
      tipEl.style.left = Math.max(12, Math.min(r.left, vw - t.width - 12)) + "px";
      var top = r.bottom + 6 + t.height > window.innerHeight - 8 ? r.top - t.height - 6 : r.bottom + 6;
      tipEl.style.top = Math.max(8, top) + "px";
    };
    var hide = function () { if (tipCur) tipCur.classList.remove("on"); tipCur = null; tipEl.hidden = true; };
    var cell = function (e) { return e.target && e.target.closest ? e.target.closest(".rk-tip") : null; };
    document.addEventListener("pointerover", function (e) { if (e.pointerType === "mouse") { var c = cell(e); if (c && c !== tipCur) show(c); } });
    document.addEventListener("pointerout", function (e) { if (e.pointerType === "mouse") { var c = cell(e); if (c && !c.contains(e.relatedTarget)) hide(); } });
    document.addEventListener("click", function (e) { var c = cell(e); if (!c || e.pointerType === "mouse") return; if (c === tipCur && Date.now() - tipAt > 350) hide(); else show(c); });
    document.addEventListener("focusin", function (e) { var c = cell(e); if (c) show(c); });
    document.addEventListener("focusout", function (e) { if (cell(e)) hide(); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape") hide(); });
    document.addEventListener("pointerdown", function (e) { if (tipCur && !cell(e)) hide(); });
    window.addEventListener("scroll", hide, { passive: true, capture: true });
  }
  var escA = function (t) { return String(t).replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;"); };
  function tip(key) { installTips(); return '<span class="rk-tip" tabindex="0" role="button" aria-label="說明" aria-describedby="rkTip" data-rk="' + escA(key) + '">ⓘ</span>'; }
  /** 樣本短的小標籤 */
  function shortTag(s) { return s && s.short ? '<span class="rk-short">樣本短' + tip("short") + "</span>" : ""; }

  var API = { rfFor: rfFor, stats: stats, rfNote: rfNote, TIP: TIP, fmt: fmt, pct: pct, tip: tip, shortTag: shortTag, SHORT_YEARS: SHORT_YEARS, MAX_CARRY: MAX_CARRY };
  if (typeof module !== "undefined" && module.exports) module.exports = API;
  if (root) root.ERDRisk = API;
})(typeof window !== "undefined" ? window : null);
