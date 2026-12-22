/* 個股頁「股價試算」：調整股價（或本益比、近四季 EPS），馬上看本益比、市值、P/S、EV/Sales、FCF 殖利率、離論點卡門檻多遠怎麼變。
   ZL 2026-12-11 要的互動功能。只在瀏覽器裡算，不存檔、不影響燈號、訊號與到價提醒；標「試算，不是預測」。
   公式和 tools/daily_calc.py 完全相同（那邊是「今天」的唯一計算處），共用案例 tools/tests/whatif_cases.json：改公式時兩邊都要過。
   輸入來自 daily_calc 的 latest：c 收盤價、eps4 近四季 EPS、ntm 未來 12 個月預估 EPS、med5、bond、caps（估值門檻）、
   inp{sh 期末股數, rev 近四季營收, debt, cash, fcf 近四季自由現金流}（百萬）。缺哪個就只少那一列，不估。 */
const WHATIF = (() => {
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const CAP = 200;   // 本益比超過這個倍數＝EPS 接近零，沒有參考價值（同 PEV.CAP、pe.py 的 PE_REF_MAX）
  const has = (n) => n != null && isFinite(n);

  /* 純計算：price 試算股價、epsPct 近四季 EPS 的變化％（只影響本益比）。算不出來就是 null */
  function calc(L, price, epsPct) {
    const I = L.inp || {}, eps = has(L.eps4) ? L.eps4 * (1 + (epsPct || 0) / 100) : null, o = { price, eps };
    o.chg = L.c > 0 ? (price / L.c - 1) * 100 : null;
    o.pe = eps > 0 ? price / eps : null;
    o.vsMed5 = has(o.pe) && L.med5 ? (o.pe / L.med5 - 1) * 100 : null;
    o.ey = has(o.pe) && o.pe <= CAP ? 100 / o.pe : null;
    o.spread = has(o.ey) && has(L.bond) ? o.ey - L.bond : null;
    o.fpe = L.ntm > 0 ? price / L.ntm : null;
    o.mcap = has(I.sh) ? price * I.sh : null;
    o.ps = has(o.mcap) && I.rev > 0 ? o.mcap / I.rev : null;
    o.evS = has(o.mcap) && I.rev > 0 && has(I.debt) && has(I.cash) ? (o.mcap + I.debt - I.cash) / I.rev : null;
    o.fcfY = has(o.mcap) && o.mcap > 0 && has(I.fcf) ? I.fcf / o.mcap * 100 : null;
    o.caps = (L.caps || []).map(m => {
      const now = o[m.k], r = { k: m.k, name: m.name, op: m.op, thr: m.thr, now: has(now) ? now : null, ok: null, room: null, px: null };
      if (!(now > 0)) return r;
      r.ok = m.op === '<=' ? now <= m.thr : now >= m.thr;
      r.room = m.op === '<=' ? (m.thr / now - 1) * 100 : (now / m.thr - 1) * 100;
      if (m.k === 'pe') r.px = m.thr * eps;
      else if (m.k === 'fpe') r.px = m.thr * L.ntm;
      else if (m.k === 'evS') { const p = (m.thr * I.rev - I.debt + I.cash) / I.sh; r.px = p > 0 ? p : null; }
      else if (m.k === 'fcfY' && I.fcf > 0) r.px = I.fcf / (m.thr / 100) / I.sh;
      return r;
    });
    return o;
  }

  /* 快速鍵：[{t 按鈕文字, px}]；價格相同或算不出來的不列 */
  function quick(L, epsPct) {
    const now = calc(L, L.c, epsPct), Q = [];
    now.caps.forEach(m => { if (m.px) Q.push({ t: `${m.name}門檻 ${m.thr}${m.k === 'fcfY' ? '%' : '×'}`, px: m.px }); });
    if (L.med5 > 0 && L.med5 <= CAP && now.eps > 0) Q.push({ t: `5 年中位數本益比 ${L.med5.toFixed(1)}×`, px: L.med5 * now.eps });
    if (L.hi52) Q.push({ t: '52 週最高', px: L.hi52 });
    if (L.lo52) Q.push({ t: '52 週最低', px: L.lo52 });
    return Q;
  }

  const LO = -60, HI = 150, OPEN_LS = 'erd-whatif-open';
  const S = { px: null, eps: 0 };   // 使用者選的值放模組層：今日股價區塊會重畫一次（換成最新檔），不能把選擇清掉
  let inpSeen = null;

  function mount(box, X, D, fmt) {
    const L0 = X && X.latest;
    if (!box || !L0 || !(L0.c > 0)) return;
    // 每日檔還沒重算過（沒有 inp）時，用建置時算好的那一份；兩邊都沒有就只少市值那幾列
    const src = L0.inp ? L0 : (D.daily && D.daily.latest) || {};
    inpSeen = src.inp || inpSeen;
    const L = Object.assign({}, L0, { inp: inpSeen }), cur = X.currency, dp = cur === 'KRW' ? 0 : 2;
    const { nf, money, sg } = fmt, loss = !(L.eps4 > 0), x = (n) => has(n) ? (n > CAP ? '不適用' : n.toFixed(1) + '×') : '—';
    let open = false; try { open = localStorage.getItem(OPEN_LS) === '1'; } catch (e) { }
    box.innerHTML = `<details class="card wide wi" id="whatif"${open ? ' open' : ''}><summary><b>股價試算</b>：如果股價變了，${loss ? '市值與 P/S' : '本益比'}會變多少？<span class="wi-open">點開調整</span></summary>
      <p class="how">拉動滑桿或直接輸入，數字會馬上重算。<b>這是試算，不是預測</b>：不存檔，也不影響燈號與提醒。</p>
      <div class="wi-in">
        <label>股價<input type="number" id="wiPx" inputmode="decimal" min="0" step="any"><span>${esc({ USD: '美元', TWD: '元', EUR: '歐元', KRW: '韓元' }[cur] || cur)}</span></label>
        ${loss ? '' : '<label>本益比<input type="number" id="wiPe" inputmode="decimal" min="0" step="any"><span>倍</span></label>'}
        <button type="button" class="wi-reset" id="wiReset">回到現價</button>
      </div>
      <label class="wi-rng"><span>比現價 <b id="wiPct"></b></span><input type="range" id="wiR" min="${LO}" max="${HI}" step="1" aria-label="股價比現價高或低多少"></label>
      <div class="wi-q" id="wiQ" role="group" aria-label="快速帶入股價"></div>
      ${loss ? '<p class="how">近四季 EPS 是虧損或還不到四季，本益比不適用，改看市值與 P/S。</p>'
        : '<label class="wi-rng"><span>近四季 EPS 變動 <b id="wiEpsT"></b></span><input type="range" id="wiE" min="-50" max="100" step="5" aria-label="近四季 EPS 變動幅度"></label>'}
      <p class="wi-say" id="wiSay" aria-live="polite"></p>
      <table class="wi-tbl"><thead><tr><th scope="col">指標</th><th scope="col">現在</th><th scope="col">試算</th></tr></thead><tbody id="wiT"></tbody></table>
      <p class="how pe-note">${loss ? '記法：市值 ＝ 股價 × 股數。股價動、營收不動，變的就只有 P/S。營收與現金流都用現在的數字。' : '記法：股價 ＝ 每股盈餘（EPS）× 本益比。股價動、EPS 不動，變的就只有本益比。EPS 滑桿只改本益比那幾列；營收、現金流、預估 EPS 都用現在的數字。'}${L.inp && L.inp.sh ? '' : '<br>待確認：這家公司的期末股數沒有資料，所以市值、P/S、FCF 殖利率沒有試算。'}</p>
    </details>`;
    const $ = (s) => box.querySelector(s), el = $('#whatif'), px = $('#wiPx'), pe = $('#wiPe'), R = $('#wiR'), E = $('#wiE');
    el.addEventListener('toggle', () => { try { localStorage.setItem(OPEN_LS, el.open ? '1' : '0'); } catch (e) { } });
    let qLast = null;
    const show = (v) => +v.toFixed(v >= 1000 ? Math.min(dp, 1) : dp);

    function paint(from) {
      const price = S.px == null ? L.c : S.px, a = calc(L, L.c, 0), b = calc(L, price, S.eps);
      const moved = Math.abs(price - L.c) > 1e-9 || S.eps !== 0;
      if (from !== px) px.value = show(price);
      if (pe && from !== pe) pe.value = has(b.pe) ? +b.pe.toFixed(1) : '';
      R.value = Math.max(LO, Math.min(HI, b.chg));
      $('#wiPct').textContent = Math.abs(b.chg) < 0.05 ? '一樣' : sg(b.chg);
      if (E) { E.value = S.eps; $('#wiEpsT').textContent = S.eps ? `${sg(S.eps, '%')}（${nf(b.eps)}）` : `不變（${nf(L.eps4)}）`; }
      // 內容沒變就不重畫：輸入框失焦（change）發生在按下按鈕的瞬間，這時換掉按鈕會讓那一下點擊落空
      const qh = quick(L, S.eps).map(q => `<button type="button" data-px="${q.px}"><span>${esc(q.t)}</span><b>${nf(q.px, dp)}</b></button>`).join('');
      if (qh !== qLast) { $('#wiQ').innerHTML = qh; qLast = qh; }
      const row = (n, u, v, d) => (u == null && v == null) ? '' : `<tr><th scope="row">${n}</th><td>${u == null ? '—' : u}</td><td class="wi-new">${v == null ? '—' : v}${d ? `<small>${d}</small>` : ''}</td></tr>`;
      const pct = (n) => has(n) ? nf(n, 2) + '%' : null, xx = (n) => has(n) ? x(n) : null;
      const capRow = b.caps.map((m, i) => {
        const u = m.k === 'fcfY' ? '%' : '×', st = (z) => z.ok == null ? null : `<span class="chip ${z.ok ? 'chip-up' : 'chip-down'}">${z.ok ? '在門檻內' : '超出門檻'}</span>`;
        const word = m.ok == null ? '' : m.ok ? `還有 ${nf(Math.abs(m.room), 0)}% 空間` : m.op === '<=' ? `貴了 ${nf((m.now / m.thr - 1) * 100, 0)}%` : `低 ${nf(Math.abs(m.room), 0)}%`;
        return row(`論點卡：${esc(m.name)} ${m.op === '<=' ? '≤' : '≥'} ${m.thr}${u}`, st(a.caps[i]), st(m), word);
      }).join('');
      $('#wiT').innerHTML = row('股價', nf(L.c, dp), nf(price, dp), moved && Math.abs(b.chg) >= 0.05 ? sg(b.chg) : '') +
        (loss ? '' : row('本益比（近四季）', xx(a.pe), xx(b.pe), '') +
          (L.med5 > 0 && L.med5 <= CAP ? row(`比 5 年中位數 ${x(L.med5)}`, a.vsMed5 == null ? null : sg(a.vsMed5), b.vsMed5 == null ? null : sg(b.vsMed5), '') : '') +
          row('盈餘殖利率', pct(a.ey), pct(b.ey), has(b.spread) ? `比公債 ${nf(L.bond, 2)}% ${b.spread >= 0 ? '高' : '低'} ${nf(Math.abs(b.spread), 2)} 個百分點` : '')) +
        row('預估本益比（分析師預估）', xx(a.fpe), xx(b.fpe), '') +
        row('市值', has(a.mcap) ? money(a.mcap, cur) : null, has(b.mcap) ? money(b.mcap, cur) : null, '') +
        row('股價營收比（P/S）', xx(a.ps), xx(b.ps), '') + row('EV/Sales', xx(a.evS), xx(b.evS), '') +
        row('FCF 殖利率', pct(a.fcfY), pct(b.fcfY), '') + capRow;
      const how = Math.abs(b.chg) < 0.05 ? '和現價一樣' : `比現價${b.chg > 0 ? '高' : '低'} ${nf(Math.abs(b.chg), 0)}%`;
      $('#wiSay').innerHTML = loss ? `股價 <b>${nf(price, dp)}</b>（${how}）${has(b.ps) ? `，市值等於近四季營收的 <b>${b.ps.toFixed(1)}</b> 倍（現在 ${a.ps.toFixed(1)} 倍）` : ''}。`
        : `股價 <b>${nf(price, dp)}</b> ＝ EPS ${nf(b.eps)} × 本益比 <b>${b.pe > CAP ? '不適用（EPS 接近零）' : b.pe.toFixed(1)}</b>（${how}）。`;
    }
    const setPx = (v, from) => { if (v > 0 && isFinite(v)) { S.px = v; paint(from); } };
    px.addEventListener('input', () => setPx(parseFloat(px.value), px));
    px.addEventListener('change', () => paint());
    if (pe) { pe.addEventListener('input', () => setPx(parseFloat(pe.value) * L.eps4 * (1 + S.eps / 100), pe)); pe.addEventListener('change', () => paint()); }
    R.addEventListener('input', () => { const p = +R.value; S.px = p === 0 ? null : L.c * (1 + p / 100); paint(R); });
    if (E) E.addEventListener('input', () => { S.eps = +E.value; paint(E); });
    $('#wiQ').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) setPx(+b.dataset.px); });
    $('#wiReset').addEventListener('click', () => { S.px = null; S.eps = 0; paint(); });
    paint();
  }
  return { calc, quick, mount };
})();
if (typeof module !== 'undefined') module.exports = WHATIF;
