/* 手機上把「參考用」的章節預設收合（2026-12-22）。
   ┌ 標記 ─────────────────────────────┐      ┌ 手機（≤720px）──────────────┐
   │ <section id="glossary" data-fold> │ ──▶ │ 指標小辭典          展開 ▾ │
   └───────────────────────────────────┘      └──────────────────────────────┘
   桌機完全不變。點標題那一列就展開；從章節目錄、文中連結或網址 #錨點 跳過來時自動展開，不會跳到空白處。
   沒有 JavaScript 時內容照常全部顯示。樣式在 theme.css 的「手機收合」。 */
const FOLD = (() => {
  const set = (sec, open) => {
    sec.classList.toggle('is-folded', !open);
    const b = sec.querySelector('.fold-btn'); if (!b) return;
    b.setAttribute('aria-expanded', String(open)); b.textContent = open ? '收合 ▴' : '展開 ▾';
  };
  /* 錨點可以是章節本身，也可以是章節裡面的某一張卡 */
  const openFor = (id) => {
    let el = null; try { el = id && document.getElementById(id); } catch (e) { return; }
    const sec = el && el.closest('section[data-fold].is-folded'); if (sec) set(sec, true);
  };
  const init = () => {
    const secs = [...document.querySelectorAll('section[data-fold]')];
    if (!secs.length) return;
    secs.forEach(sec => {
      const head = sec.querySelector('.sec-head'), h2 = head && head.querySelector('h2');
      if (!h2 || head.querySelector('.fold-btn')) return;
      const b = h2.ownerDocument.createElement('button');
      b.type = 'button'; b.className = 'fold-btn'; b.setAttribute('aria-label', '展開或收合：' + h2.textContent.trim());
      h2.appendChild(b); set(sec, false);
      h2.addEventListener('click', e => {
        if (e.target.closest('a') || getComputedStyle(b).display === 'none') return;
        set(sec, sec.classList.contains('is-folded'));
      });
    });
    const fromHash = () => openFor(decodeURIComponent(location.hash.slice(1)));
    /* capture：要搶在捲動之前展開，位置才算得對 */
    document.addEventListener('click', e => {
      const a = e.target.closest && e.target.closest('a[href^="#"],[data-anchor]'); if (!a) return;
      openFor(a.getAttribute('data-anchor') || decodeURIComponent(a.getAttribute('href').slice(1)));
    }, true);
    window.addEventListener('hashchange', fromHash);
    fromHash();
  };
  return { init, openFor };
})();
FOLD.init();
