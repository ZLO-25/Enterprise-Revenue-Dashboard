/* 期貨盤中 K 頁（futures/intraday/）：MYM、MNQ 的 30 分、60 分、日 K，自動關鍵價位，碰價紀錄。
   解鎖、解密、格式沿用 assets/futures.js（FUT）；價位計算全部在 assets/levels.js（LV），這裡只畫。
   資料在獨立分支 intraday-data（{ b30: [[t,o,h,l,c,v]…], days: [[日期,…]…] }），由 tools/intraday_update.py 寫入。
   圖上時間是台北時間：Lightweight Charts 只畫 UTC，所以盤中 K 的時間先加 8 小時再交給它。 */
const INTRADAY = (() => {
  const SYMS = [['mym', '微型小道瓊 MYM'], ['mnq', '微型小那指 MNQ']];
  const PER = [['30', '30 分'], ['60', '60 分'], ['D', '日 K']];
  const GROUPS = [['prev', '昨日高低', '--ink-2'], ['swing', '轉折支撐壓力', '--s2'], ['range', '5 日區間', '--s3'], ['ma', '日 K 均線', '--s4'], ['gate', '上下關', '--s7']];
  const MAS = [5, 10, 20, 50, 100], TZ = 8 * 3600, LS = 'erd-intraday-v1', REFRESH = 5 * 60e3;
  const $ = (id) => document.getElementById(id), two = (n) => String(n).padStart(2, '0');
  const obj = ([t, o, h, l, c, v]) => ({ t, o, h, l, c, v });
  const color = (g) => GROUPS.find((x) => x[0] === g)[2];
  const pick = (v, list, d) => list.includes(v) ? v : d;
  const st = { s: 'mym', p: '60', g: ['prev', 'swing'], ma: [5, 10, 20] };
  let cfg, chart = null, shown = '', now = null;
  const data = {};

  function restore() {
    let x = {}; try { x = JSON.parse(localStorage.getItem(LS)) || {}; } catch (e) { /* 沒存過 */ }
    st.s = pick(x.s, SYMS.map((a) => a[0]), st.s); st.p = pick(x.p, PER.map((a) => a[0]), st.p);
    if (Array.isArray(x.g)) st.g = x.g.filter((k) => GROUPS.some((a) => a[0] === k));
    if (Array.isArray(x.ma)) st.ma = x.ma.filter((n) => MAS.includes(n));
  }
  const save = () => { try { localStorage.setItem(LS, JSON.stringify(st)); } catch (e) { /* 私密視窗 */ } };
  const parts = (t) => { const d = new Date((t + TZ) * 1e3); return { d: `${two(d.getUTCMonth() + 1)}/${two(d.getUTCDate())}`, m: `${two(d.getUTCHours())}:${two(d.getUTCMinutes())}` }; };
  const stamp = (t) => { const p = parts(t); return `${p.d} ${p.m}`; };

  function seg(id, list, on) {
    $(id).innerHTML = list.map(([k, n, c]) => `<button type="button" data-k="${k}" aria-pressed="${on(k)}">${c ? `<i style="background:${T(c)}"></i>` : ''}${n}</button>`).join('');
  }
  function controls() {
    seg('idSym', SYMS, (k) => k === st.s); seg('idPer', PER, (k) => k === st.p);
    seg('idMa', MAS.map((n) => [n, 'MA' + n, FUT.MA_COLOR(n)]), (k) => st.ma.includes(k));
    seg('idGrp', GROUPS, (k) => st.g.includes(k));
  }

  /* 讀一個商品。回傳有沒有拿到新內容；解不開或讀不到就丟出說明文字 */
  async function load(code) {
    const key = await FUT.keyFromStore(); if (!key) return false;
    let f; try { f = await FUT.getJSON(cfg.base + code + '.enc.json'); } catch (e) { throw new Error(/ 404$/.test(e.message) ? '還沒有資料：自動抓取還沒跑過第一次。' : '讀不到資料，請檢查網路後重新整理。'); }
    if (data[code] && data[code].iv === f.iv) return false;
    let d; try { d = await FUT.decrypt(f, key); } catch (e) { throw new Error('資料解不開：密碼可能換過。請到「看盤 K 棒」頁上鎖後重新解鎖。'); }
    const b30 = d.b30.map(obj), days = d.days.map(obj).concat(LV.toDaily(b30));
    data[code] = { ...d, iv: f.iv, b30, b60: LV.to60(b30), days };
    return true;
  }

  function state(d) {
    const last = d.b30[d.b30.length - 1], late = Math.round((Date.now() / 1e3 - last.t) / 60), out = [];
    out.push(`最新一根 K 棒從台北 ${stamp(last.t)} 開始。`);
    if (late > 24 * 60) out.push(`<span class="warn">已經 ${Math.floor(late / 1440)} 天沒有新 K 棒，可能是週末、假日，或自動更新停了。</span>`);
    else if (late > 100) out.push(`<span class="warn">已經 ${Math.floor(late / 60)} 小時沒有新 K 棒，可能是休市，或自動更新慢了。</span>`);
    const today = LV.tradeDate(last.t), roll = (d.rolls || []).filter((r) => r.date <= today).pop();
    if (roll && (Date.parse(today) - Date.parse(roll.date)) / 864e5 <= 7) out.push(`<span class="warn">${roll.date.slice(5).replace('-', '/')} 前後換月（推算），換月的跳空會讓昨高昨低、均線和轉折價位失準。</span>`);
    $('idState').innerHTML = out.join(' ');
  }

  function draw(keep) {
    controls();
    const d = data[st.s]; $('idGrid').hidden = !d; if (!d) return;
    const LW = LightweightCharts, q = d.dp, f = (n) => FUT.fmt(n, q), day = st.p === 'D';
    const bars = st.p === '30' ? d.b30 : st.p === '60' ? d.b60 : d.days, time = (b) => day ? b.t : b.t + TZ;
    const price = d.b30[d.b30.length - 1].c, today = d.days[d.days.length - 1].t;
    const L = LV.levels(d.days.slice(0, -1), d.b60, price).list.filter((x) => st.g.includes(x.g));
    const ma = st.ma.slice().sort((a, b) => a - b).map((n) => [n, LV.sma(bars.map((b) => b.c), n)]), kd = LV.kd(bars);
    const range = keep && chart ? chart.timeScale().getVisibleLogicalRange() : null, grew = keep ? bars.length - keep : 0;
    if (chart) chart.remove();
    const up = T('--kup'), dn = T('--kdn'), grid = T('--grid'), axis = T('--axis'), pf = { type: 'price', precision: q, minMove: d.tick };
    chart = LW.createChart($('idChart'), {
      autoSize: true, crosshair: { mode: 0 }, localization: { locale: 'zh-TW' },
      layout: { background: { color: 'transparent' }, textColor: T('--muted'), fontSize: 12, attributionLogo: true, panes: { separatorColor: axis, enableResize: false } },
      grid: { vertLines: { color: grid }, horzLines: { color: grid } }, rightPriceScale: { borderColor: axis },
      timeScale: { borderColor: axis, timeVisible: !day, secondsVisible: false, rightOffset: 4 },
    });
    const line = (color, pane, extra) => chart.addSeries(LW.LineSeries, { color, lineWidth: 2, priceLineVisible: false, crosshairMarkerVisible: false, ...extra }, pane);
    const pts = (vals) => bars.map((b, i) => vals[i] == null ? { time: time(b) } : { time: time(b), value: vals[i] });
    const c = chart.addSeries(LW.CandlestickSeries, { upColor: up, downColor: dn, borderUpColor: up, borderDownColor: dn, wickUpColor: up, wickDownColor: dn, priceFormat: pf, priceLineColor: T('--ink-2') }, 0);
    c.setData(bars.map((b) => ({ time: time(b), open: b.o, high: b.h, low: b.l, close: b.c })));
    ma.forEach(([n, v]) => line(T(FUT.MA_COLOR(n)), 0, { lastValueVisible: false, priceFormat: pf }).setData(pts(v)));
    L.forEach((x) => c.createPriceLine({ price: x.p, color: T(color(x.g)), lineWidth: x.with.length ? 2 : 1, lineStyle: x.g === 'swing' ? 0 : 2, title: x.n, axisLabelVisible: true }));
    const kf = { type: 'price', precision: 1, minMove: 0.1 };
    line(T('--s1'), 1, { priceFormat: kf, title: 'K' }).setData(pts(kd.K));
    line(T('--s2'), 1, { priceFormat: kf, title: 'D' }).setData(pts(kd.D));
    chart.panes()[0].setStretchFactor(0.78); chart.panes()[1].setStretchFactor(0.22);
    const n = bars.length;
    chart.timeScale().setVisibleLogicalRange(range ? { from: range.from + grew, to: range.to + grew } : { from: n - Math.round($('idChart').clientWidth / 8), to: n + 4 });

    const at = new Map(bars.map((b, i) => [time(b), i]));
    const leg = (i) => {
      const b = bars[i];
      $('idLeg').innerHTML = `<span>${day ? FUT.dstr(b.t) : stamp(b.t)}</span>` + [['開', b.o], ['高', b.h], ['低', b.l], ['收', b.c]].map(([k, v]) => `<span>${k} <b>${f(v)}</b></span>`).join('') +
        ma.map(([k, v]) => `<span><i style="background:${T(FUT.MA_COLOR(k))}"></i> MA${k} <b>${f(v[i])}</b></span>`).join('') + `<span>K <b>${FUT.fmt(kd.K[i], 1)}</b></span><span>D <b>${FUT.fmt(kd.D[i], 1)}</b></span>`;
    };
    leg(n - 1);
    chart.subscribeCrosshairMove((p) => { let t = p.time; if (t && t.year) t = `${t.year}-${two(t.month)}-${two(t.day)}`; leg(at.get(t) ?? n - 1); });

    const cur = `<tr class="now"><td>現價</td><td>${f(price)}</td><td></td></tr>`; let done = false;
    $('idLv').innerHTML = L.map((x) => {
      const pre = !done && x.p < price ? (done = true, cur) : '', g = x.p - price;
      return pre + `<tr><td><i style="background:${T(color(x.g))}"></i> ${x.n}<small>${x.with.length ? '與' + x.with.join('、') + '重疊' : x.how}</small></td><td>${f(x.p)}</td><td>${g >= 0 ? '+' : '−'}${f(Math.abs(g))}</td></tr>`;
    }).join('') + (done ? '' : cur);
    /* 通知看的是全部種類，所以先全部算再篩選；重疊與否才會和手機收到的一致 */
    const ev = LV.touches(d.b30, d.days, today, new Set(GROUPS.map((x) => x[0]))).filter((e) => st.g.includes(e.g));
    $('idTouchT').textContent = `${today.slice(5).replace('-', '/')} 交易日的碰價紀錄`;
    $('idEv').innerHTML = ev.map((e) => `<tr><td>${stamp(e.t - 1800)}–${parts(e.t).m}</td><td>${e.dir === 'up' ? '往上碰到' : '往下碰到'}${e.n}${LV.alertable(e) ? ' <span class="fresh">通知</span>' : ''}${e.with.length ? `<small>與${e.with.join('、')}重疊</small>` : ''}</td><td>${f(e.p)}</td></tr>`).join('') || '<tr><td colspan="3">這個交易日還沒碰到勾選的價位。</td></tr>';
    $('idSpan').hidden = false;
    $('idSpan').innerHTML = `<b>範圍</b>：30 分 K 從 ${FUT.dstr(LV.tradeDate(d.b30[0].t))} 開始，日 K 從 ${FUT.dstr(d.days[0].t)} 開始；最後抓取 ${stamp(Date.parse(d.fetchedAt) / 1e3)}（台北）。`;
    state(d); shown = st.s + st.p; now = n;
  }

  async function show(refresh) {
    const code = st.s;
    if (!await FUT.keyFromStore()) {
      $('idBody').hidden = true; $('idLock').hidden = false;
      FUT.lockForm($('idLock'), cfg.futBase, () => show());
      return;
    }
    $('idLock').hidden = true; $('idBody').hidden = false;
    if (!refresh && data[code]) draw(); else if (!refresh) { controls(); $('idGrid').hidden = true; $('idState').textContent = '讀取中…'; }
    try {
      const fresh = await load(code);
      if (code !== st.s) return;
      if (fresh || !chart || shown !== st.s + st.p) draw(refresh && shown === st.s + st.p ? now : 0); else state(data[code]);
    } catch (e) {
      if (code === st.s) $('idState').innerHTML = `<span class="warn">${FUT.esc(e.message)}</span>`;
    }
  }

  function init(c) {
    cfg = c; restore();
    $('idCtrl').addEventListener('click', (e) => {
      const b = e.target.closest('button'); if (!b) return;
      const id = b.parentElement.id, k = b.dataset.k, flip = (a, v) => a.includes(v) ? a.filter((x) => x !== v) : a.concat(v);
      if (id === 'idSym') st.s = k; else if (id === 'idPer') st.p = k; else if (id === 'idMa') st.ma = flip(st.ma, +k); else st.g = flip(st.g, k);
      save();
      if (id === 'idSym') show(); else draw(id === 'idPer' ? 0 : now);
      const again = document.querySelector(`#${id} [data-k="${k}"]`); if (again) again.focus();
    });
    const redraw = () => { if (data[st.s] && chart) draw(now); };
    matchMedia('(prefers-color-scheme: dark)').addEventListener('change', redraw);
    new MutationObserver(redraw).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
    const tick = () => { if (!document.hidden && !$('idBody').hidden) show(true); };
    setInterval(tick, REFRESH);
    document.addEventListener('visibilitychange', tick);
    show();
  }
  return { init };
})();
