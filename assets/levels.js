/* 盤中 K 棒整理與「自動關鍵價位」計算。純函式，只有這一份：盤中 K 頁（assets/intraday.js）與碰價通知（tools/intraday_touch.cjs）共用。
   K 棒格式：{ t: 開始時間（UTC 秒）, o, h, l, c, v }
   標「自訂」的參數是本站先選的值，不是通用標準。 */
(function (root) {
  const PARAM = {
    pivot: 3,          // 自訂：左右各 3 根都比它低（高）才算轉折高（低）點
    lookbackDays: 5,   // 看最近幾個交易日
    keep: 3,           // 支撐、壓力各留幾條
    minGap: 0.15,      // 自訂：兩條距離小於「近 20 日平均振幅 × 0.15」就取後來那條
    near: 0.05,        // 自訂：離現價小於平均振幅 × 0.05 的轉折價位不畫
    cluster: 0.10,     // 自訂：不同種類的價位差距在平均振幅 × 0.10 以內算重疊
  };
  const fmtCT = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Chicago', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', hourCycle: 'h23' });
  /* CME 交易日：芝加哥 17:00 開始的夜盤算隔天 */
  const dayCache = new Map();
  function tradeDate(t) {
    const hr = Math.floor(t / 3600);
    if (dayCache.has(hr)) return dayCache.get(hr);
    const p = Object.fromEntries(fmtCT.formatToParts(new Date(hr * 3600e3)).map(x => [x.type, x.value]));
    let d = `${p.year}-${p.month}-${p.day}`;
    if (+p.hour >= 17) d = new Date(Date.parse(d + 'T00:00:00Z') + 864e5).toISOString().slice(0, 10);
    dayCache.set(hr, d);
    return d;
  }
  function group(bars, keyOf, tOf) {
    const out = []; let cur = null, k0 = null;
    for (const b of bars) {
      const k = keyOf(b);
      if (k !== k0) { cur = { t: tOf(b, k), o: b.o, h: b.h, l: b.l, c: b.c, v: b.v || 0 }; out.push(cur); k0 = k; }
      else { cur.h = Math.max(cur.h, b.h); cur.l = Math.min(cur.l, b.l); cur.c = b.c; cur.v += b.v || 0; }
    }
    return out;
  }
  const to60 = (b30) => group(b30, b => Math.floor(b.t / 3600), (b, k) => k * 3600);
  const toDaily = (b30) => group(b30, b => tradeDate(b.t), (b, k) => k);
  function sma(cl, n) { const out = Array(cl.length).fill(null); let s = 0; for (let i = 0; i < cl.length; i++) { s += cl[i]; if (i >= n) s -= cl[i - n]; if (i >= n - 1) out[i] = s / n; } return out; }
  /* KD(9,3,3)：與現有期貨頁 assets/futures.js 同一算法 */
  function kd(bars, n = 9) {
    const K = [], D = []; let k = 50, d = 50;
    for (let i = 0; i < bars.length; i++) {
      if (i < n - 1) { K.push(null); D.push(null); continue; }
      let hi = -Infinity, lo = Infinity; for (let j = i - n + 1; j <= i; j++) { hi = Math.max(hi, bars[j].h); lo = Math.min(lo, bars[j].l); }
      const rsv = hi === lo ? 50 : (bars[i].c - lo) / (hi - lo) * 100;
      k = k * 2 / 3 + rsv / 3; d = d * 2 / 3 + k / 3; K.push(k); D.push(d);
    }
    return { K, D };
  }
  const avgRange = (days, n = 20) => { const x = days.slice(-n); return x.reduce((s, b) => s + b.h - b.l, 0) / x.length; };

  /* 轉折價位：支撐 = 被收盤突破的前高；壓力 = 被收盤跌破的前低。回傳由舊到新 */
  function swing(b60, price, R, P = PARAM) {
    const days = [...new Set(b60.map(b => tradeDate(b.t)))].slice(-P.lookbackDays), from = days[0];
    const w = b60.filter(b => tradeDate(b.t) >= from), k = P.pivot;
    const run = (up) => {
      const val = (b) => up ? b.h : -b.l, close = (b) => up ? b.c : -b.c;
      let L = [];
      for (let i = k; i < w.length - k; i++) {
        const v = val(w[i]);
        let ok = true;
        for (let j = i - k; j <= i + k && ok; j++) if (j !== i && (j < i ? val(w[j]) >= v : val(w[j]) > v)) ok = false;
        if (!ok) continue;
        const br = w.findIndex((b, j) => j > i && close(b) > v);
        if (br < 0) continue;                                   // 還沒被突破＝最後一條，不畫
        L.push({ p: up ? w[i].h : w[i].l, t: w[i].t, brokenAt: w[br].t });
      }
      const s = up ? 1 : -1, out = [];
      L = L.filter(x => s * (price - x.p) > P.near * R);         // 支撐在現價下方、壓力在現價上方，太近不畫
      for (let i = L.length - 1; i >= 0 && out.length < P.keep; i--) {   // 由新往舊；多方支撐要越來越高、空方壓力要越來越低
        const prev = out[out.length - 1];
        if (!prev || s * (prev.p - L[i].p) > P.minGap * R) out.push(L[i]);
      }
      return out.reverse();
    };
    return { support: run(true), resist: run(false) };
  }

  /* 全部關鍵價位。days＝已收盤的日 K（不含進行中的今天）、b60＝到目前為止的 60 分 K、price＝現價 */
  function levels(days, b60, price, P = PARAM) {
    const y = days[days.length - 1], R = avgRange(days), rg = y.h - y.l, out = [];
    const add = (g, n, p, how) => out.push({ g, n, p, how });
    add('prev', '昨高', y.h, '前一個交易日最高');
    add('prev', '昨低', y.l, '前一個交易日最低');
    add('prev', '昨中值', (y.h + y.l) / 2, '（昨高＋昨低）÷ 2');
    add('gate', '上關', y.l + rg * 1.382, '昨低＋振幅 × 1.382');
    add('gate', '下關', y.h - rg * 1.382, '昨高－振幅 × 1.382');
    const cl = days.map(b => b.c);
    [5, 10, 20, 50, 100].forEach(n => { if (cl.length >= n) add('ma', '日' + n + 'MA', cl.slice(-n).reduce((a, b) => a + b, 0) / n, `最近 ${n} 天收盤平均`); });
    const five = days.slice(-5);
    add('range', '5日高', Math.max(...five.map(b => b.h)), '最近 5 天區間上緣');
    add('range', '5日低', Math.min(...five.map(b => b.l)), '最近 5 天區間下緣');
    const d = swing(b60, price, R, P);
    d.support.forEach((x, i) => out.push({ g: 'swing', n: '支撐' + (i + 1), p: x.p, t: x.t, how: '被突破的前高（60 分 K）' }));
    d.resist.forEach((x, i) => out.push({ g: 'swing', n: '壓力' + (i + 1), p: x.p, t: x.t, how: '被跌破的前低（60 分 K）' }));
    out.forEach(a => { a.with = out.filter(b => b !== a && b.g !== a.g && Math.abs(a.p - b.p) <= P.cluster * R).map(b => b.n); });
    return { list: out.sort((a, b) => b.p - a.p), R };
  }

  /* 某個交易日「盤中第一次碰到」每個價位的時間。價位只用那天開盤前的資料算，不偷看未來。 */
  function touches(b30, days, date, groups, P = PARAM) {
    const before = b30.filter(b => tradeDate(b.t) < date), today = b30.filter(b => tradeDate(b.t) === date);
    if (!before.length || !today.length) return [];
    const L = levels(days.filter(b => b.t < date), to60(before), before[before.length - 1].c, P).list.filter(x => groups.has(x.g));
    const ev = []; let prev = before[before.length - 1].c;
    const hit = new Set();
    for (const b of today) {
      for (const x of L) {
        if (hit.has(x.n)) continue;
        const lo = Math.min(b.l, prev), hi = Math.max(b.h, prev);     // 把跳空也算進去
        if (lo <= x.p && x.p <= hi) { hit.add(x.n); ev.push({ t: b.t + 1800, g: x.g, n: x.n, p: x.p, dir: prev < x.p ? 'up' : 'down', with: x.with }); }
      }
      prev = b.c;
    }
    return ev;
  }
  /* 會發通知的價位（少而準）：昨高、昨低一定算；轉折價位要和別種價位重疊才算 */
  const alertable = (e) => e.n === '昨高' || e.n === '昨低' || (/^(支撐|壓力)/.test(e.n) && e.with.length > 0);
  const api = { PARAM, alertable, tradeDate, to60, toDaily, sma, kd, avgRange, swing, levels, touches };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.LV = api;
})(typeof globalThis !== 'undefined' ? globalThis : this);
