// node --test tools/tests/whatif.test.js　　案例和 tools/daily_calc.py 共用（test_whatif.py 確認那一邊）
const test = require('node:test');
const assert = require('node:assert/strict');
const W = require('../../assets/whatif.js');
const T = require('./whatif_cases.json');

const near = (a, b, tol, m) => b == null ? assert.equal(a, null, m) : assert.ok(a != null && Math.abs(a - b) <= tol + 1e-9, `${m}: ${a} vs ${b}`);
const sum = (k) => T.quarters.reduce((s, q) => s + q[k], 0), last = T.quarters[3];
const base = { c: T.base, eps4: T.prices['40.0'].eps4, med5: T.med5, bond: 4.5, ntm: 5, hi52: 60, lo52: 30, caps: T.prices['40.0'].caps,
  inp: { sh: last.shOut, rev: sum('rev'), debt: last.debt, cash: last.cash, fcf: sum('ocf') - sum('capex') } };

test('換任何一個股價，都和 daily_calc.py 直接用那個股價算出來的一樣', () => {
  for (const [p, w] of Object.entries(T.prices)) {
    const r = W.calc(base, +p, 0);
    near(r.pe, w.pe, 0.05, p + ' pe'); near(r.mcap, w.mcap, 0.05, p + ' mcap'); near(r.ps, w.ps, 0.005, p + ' ps'); near(r.evS, w.evS, 0.005, p + ' evS'); near(r.fcfY, w.fcfY, 0.005, p + ' fcfY');
    near(r.vsMed5, w.vsMed5, 0.35, p + ' vsMed5');   // daily_calc 先把本益比四捨五入到 1 位再比
    w.caps.forEach((c, i) => { const m = r.caps[i]; assert.equal(m.ok, c.ok, p + c.k); near(m.room, c.room, 0.1 + (100 + Math.abs(c.room)) * (c.k === 'pe' ? 0.05 : 0.005) / c.now, p + ' room ' + c.k);   // daily_calc 先把倍數四捨五入（本益比 1 位、其他 2 位）再除：容許的就是這個捨入誤差
       near(m.px, c.px, 0.005, p + ' px ' + c.k); });
  }
});

test('虧損：本益比不適用，市值與 P/S 照算', () => {
  const r = W.calc(Object.assign({}, base, { eps4: T.loss.eps4 }), T.base, 0);
  assert.equal(r.pe, null); assert.equal(r.vsMed5, null);
  near(r.ps, T.loss.ps, 0.005, 'ps');
  assert.equal(r.caps[0].ok, null);
});

test('EPS 變動只影響本益比，不影響市值、P/S、FCF 殖利率', () => {
  const a = W.calc(base, 40, 0), b = W.calc(base, 40, 100);
  near(b.pe, a.pe / 2, 1e-9, 'pe'); assert.equal(b.mcap, a.mcap); assert.equal(b.ps, a.ps); assert.equal(b.fcfY, a.fcfY); assert.equal(b.fpe, a.fpe);
  near(b.caps[0].px, a.caps[0].px * 2, 1e-9, '門檻價跟著 EPS 走');
});

test('缺資料就留空，不估', () => {
  const r = W.calc({ c: 40, eps4: 4, caps: [], inp: { sh: null, rev: 100 } }, 50, 0);
  assert.equal(r.mcap, null); assert.equal(r.ps, null); assert.equal(r.evS, null); assert.equal(r.fcfY, null); assert.equal(r.vsMed5, null); assert.equal(r.fpe, null);
  assert.equal(r.pe, 12.5);
  assert.equal(W.calc({ c: 40, eps4: 4 }, 50, 0).mcap, null);
});

test('快速鍵：門檻價、5 年中位數、52 週高低；中位數失真（>200 倍）不給', () => {
  const q = W.quick(base, 0);
  assert.ok(Math.abs(q[0].px - 12 * base.eps4) < 1e-9);
  assert.ok(q.some(x => /5 年中位數/.test(x.t) && Math.abs(x.px - 18 * base.eps4) < 1e-9));
  assert.ok(!W.quick(Object.assign({}, base, { med5: 350 }), 0).some(x => /中位數/.test(x.t)));
});

test('輝達實際數字（2026-12-21 收盤 141.44、近四季 EPS 9.31）', () => {
  const nv = { c: 141.44, eps4: 9.31, med5: 55.2, caps: [{ k: 'pe', name: '本益比', op: '<=', thr: 37 }], inp: { sh: 24000, rev: 361893, fcf: 148682 } };
  const r = W.calc(nv, 200, 0);
  assert.equal(r.pe.toFixed(1), '21.5'); assert.equal((r.mcap / 1e6).toFixed(2), '4.80'); assert.equal(r.ps.toFixed(1), '13.3'); assert.equal(r.fcfY.toFixed(1), '3.1'); assert.equal(r.caps[0].room.toFixed(0), '72');
});
