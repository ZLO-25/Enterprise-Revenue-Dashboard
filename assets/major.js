/* 重大申報（換執行長／財務長、換會計師、財報不可依賴、延後申報、內部控制無效…）。
   資料 data/sec-feed.json 的 companies[代號].major[]，只由 GitHub Actions 寫（規則在 tools/major.py）；頁面打開時直接讀最新檔，不必等網站重建，
   讀不到就用建置時放進頁面的 D.major。只涵蓋向 SEC 交 8-K 的公司（台股、韓股、ASML 不在內）。
   兩個地方用：① 個股頁標題下方的提醒框（MAJOR.mount，由 LT.render 呼叫）② 首頁「今天該看什麼」（MAJOR.home）。
   事件時間軸（milestones）已經有同一份申報的中文說明時，直接用那一句；沒有就顯示申報類型，請讀者點原文。 */
const MAJOR = (() => {
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const PAGE_DAYS = 60, HOME_DAYS = 10, PX_MOVE = 20;
  const md = (d) => d.slice(5).replace('-', '/');
  const gap = (a, b) => Math.round((new Date(b + 'T00:00:00Z') - new Date(a + 'T00:00:00Z')) / 86400e3);
  const title = (e) => e.who ? e.who + '異動' : e.label;
  const key = (acc) => String(acc || '').replace(/-/g, '');
  const recent = (list, today, days) => (list || []).filter(e => e.high !== false && !e.unread && e.date <= today && gap(e.date, today) <= days).sort((a, b) => a.date < b.date ? 1 : a.date > b.date ? -1 : 0);
  /* 這份申報在事件時間軸上的中文說明（src 的網址裡有申報編號） */
  const story = (e, ms) => { const m = (ms || []).find(x => e.acc && String(x.src || '').includes(key(e.acc))); return m ? m.t : null; };

  /* 首頁：一家公司一行，最近 HOME_DAYS 天。feed＝sec-feed.json，co(代號) → {name, href} */
  function home(feed, today, co) {
    const out = [];
    Object.entries((feed && feed.companies) || {}).forEach(([code, f]) => {
      const L = recent(f.major, today, HOME_DAYS), c = co(code);
      if (!L.length || !c) return;
      const kinds = [...new Set(L.map(title))];
      out.push({ d: L[0].date, text: `${c.name} 有重大申報：${kinds.slice(0, 2).join('、')}${kinds.length > 2 ? ' 等' : ''}（${md(L[0].date)}）`, href: c.href + '#major' });
    });
    return out.sort((a, b) => a.d < b.d ? 1 : -1);
  }

  /* 個股頁提醒框的內容。A＝分析（可沒有）、px＝{then, now, d}（分析日與最新收盤，可沒有）；沒有要提醒的就回傳空字串 */
  function html(list, ms, A, px, today) {
    const L = recent(list, today, PAGE_DAYS);
    const move = A && px && px.then > 0 && px.now > 0 ? (px.now / px.then - 1) * 100 : null;
    const big = move != null && Math.abs(move) >= PX_MOVE;
    if (!L.length && !big) return '';
    const after = A ? L.filter(e => e.date > A.date).length : 0;
    const warn = A && (after || big);
    const row = (e) => `<li><b>${md(e.date)}</b> ${esc(story(e, ms) || title(e))} <a href="${esc(e.url)}" target="_blank" rel="noopener">${esc(e.form)} 原文</a></li>`;
    const li = (warn ? L.filter(e => e.date > A.date) : L).map(row), before = warn ? L.filter(e => e.date <= A.date).map(row) : [];
    if (big) li.push(`<li><b>股價</b> 分析日（${md(A.date)}）之後${move > 0 ? '漲' : '跌'} ${Math.abs(move).toFixed(0)}%（${px.then} → ${px.now}，${md(px.d)} 收盤），分析裡的本益比已經不是現在的本益比</li>`);
    return `<h3>${L.length ? '重大申報' : '分析之後的變化'} <span class="src-tag src-w" title="申報文件或公司公告">書面</span></h3>
      ${warn ? `<p class="mj-warn">下面的分析是 ${md(A.date)} 寫的，之後又發生了這些事，結論可能過時：</p>` : ''}
      <ul class="sum-list">${li.join('')}</ul>
      ${before.length ? `<p class="mj-old">分析之前就有的：</p><ul class="sum-list">${before.join('')}</ul>` : ''}
      ${L.length ? '<p class="note">最近 60 天向美國證管會（SEC）申報的執行長／財務長異動、換會計師、延後申報、內控無效等事件。這是提醒，不是買賣建議。</p>' : ''}`;
  }

  function mount(N) {
    const D = N && N.D, head = document.querySelector('header.masthead');
    if (!D || !head || document.getElementById('major')) return;
    const today = new Date(Date.now() + 8 * 3600e3).toISOString().slice(0, 10), code = (D.company && D.company.code) || (N.c && N.c.code);
    const el = document.createElement('section'); el.id = 'major'; el.className = 'card mj-card'; el.hidden = true;
    head.after(el);
    const at = D.analysisPx, last = D.daily && D.daily.latest;
    let list = D.major || [], px = at && last ? { then: at.c, now: last.c, d: last.d } : null;
    const paint = () => { const h = html(list, D.milestones, D.analysis, px, today); el.innerHTML = h; el.hidden = !h; };
    paint();
    setTimeout(() => { if (el.previousElementSibling !== head) head.after(el); }, 0);   // 「今日股價」區塊比較晚插入，也放在標題後面：把提醒移回最上面
    const to = () => { if (location.hash === '#major' && !el.hidden) requestAnimationFrame(() => el.scrollIntoView({ block: 'start' })); };
    to();
    if (!window.fetch) return;
    const get = (u) => u ? fetch(u, { cache: 'no-cache' }).then(r => r.ok ? r.json() : null).catch(() => null) : Promise.resolve(null);
    get(D.majorUrl).then(F => { const f = F && F.companies && F.companies[code]; if (f && f.major) { list = f.major; paint(); to(); } });
    if (at) get(D.dailyUrl).then(F => { const l = F && F.calc && F.calc.latest; if (l && l.c && (!px || l.d >= px.d)) { px = { then: at.c, now: l.c, d: l.d }; paint(); } });
  }
  return { mount, home, html, recent, title };
})();
if (typeof module !== 'undefined') module.exports = MAJOR;
