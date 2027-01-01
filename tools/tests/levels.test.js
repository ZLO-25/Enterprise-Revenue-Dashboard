const test = require('node:test'), A = require('node:assert/strict'), LV = require('../../assets/levels.js');
const T0 = Date.UTC(2026, 11, 20, 23, 0) / 1000;           // 週日台北 07:00＝芝加哥 17:00，週一交易日開始
const bar = (i, o, h, l, c) => ({ t: T0 + i * 3600, o, h, l, c, v: 1 });
test('交易日：芝加哥 17:00 起算隔天，夏令與冬令都對', () => {
  A.equal(LV.tradeDate(T0), '2026-12-21'); A.equal(LV.tradeDate(T0 - 1800), '2026-12-20');
  A.equal(LV.tradeDate(Date.UTC(2026, 6, 6, 22, 0) / 1000), '2026-07-07');       // 夏令 17:00 CDT
  A.equal(LV.tradeDate(Date.UTC(2026, 6, 6, 21, 30) / 1000), '2026-07-06');
});
test('30 分合成 60 分', () => {
  const x = LV.to60([{ t: T0, o: 1, h: 5, l: 1, c: 2, v: 3 }, { t: T0 + 1800, o: 2, h: 3, l: 0, c: 1, v: 4 }, { t: T0 + 3600, o: 1, h: 1, l: 1, c: 1, v: 1 }]);
  A.deepEqual(x[0], { t: T0, o: 1, h: 5, l: 0, c: 1, v: 7 }); A.equal(x.length, 2);
});
test('昨高低、中值、上下關的公式', () => {
  const days = [{ t: '2026-12-18', o: 100, h: 110, l: 90, c: 105 }];
  const m = Object.fromEntries(LV.levels(days, [bar(0, 105, 106, 104, 105)], 105).list.map(x => [x.n, x.p]));
  A.equal(m['昨高'], 110); A.equal(m['昨低'], 90); A.equal(m['昨中值'], 100);
  A.ok(Math.abs(m['上關'] - 117.64) < 1e-9); A.ok(Math.abs(m['下關'] - 82.36) < 1e-9);
});
test('轉折價位：被突破的前高變支撐；沒突破的最後一個高點不畫', () => {
  const path = [100, 102, 104, 110, 106, 104, 103, 108, 114, 125, 118, 116, 115];      // 110 被突破，125 沒有
  const b = path.map((p, i) => bar(i, p, p + 1, p - 1, p));
  const d = LV.swing(b, 115, 20);
  A.deepEqual(d.support.map(x => x.p), [111]); A.equal(d.resist.length, 0);
});
/* 合成的 30 分 K（固定亂數，不是真實行情）：n 個交易日，跳過每日休息 */
function synth(n) {
  let x = 7, px = 1000; const rnd = () => (x = x * 48271 % 2147483647) / 2147483647 - 0.5, out = [];
  for (let i = 0; i < n * 48; i++) {
    if (i % 48 >= 46) continue;
    const o = px, c = o + rnd() * 6, h = Math.max(o, c) + Math.abs(rnd()) * 3, l = Math.min(o, c) - Math.abs(rnd()) * 3;
    out.push({ t: T0 + i * 1800, o, h, l, c, v: 1 }); px = c;
  }
  return out;
}
test('提醒只用開盤前的價位，不偷看當天之後的資料', () => {
  const b30 = synth(12), days = LV.toDaily(b30), date = days[8].t, G = new Set(['prev', 'swing', 'range', 'ma', 'gate']);
  const cut = b30.filter(b => LV.tradeDate(b.t) <= date);
  const full = LV.touches(b30, days, date, G), half = LV.touches(cut, days.filter(d => d.t <= date), date, G);
  A.deepEqual(full, half); A.ok(full.length > 0);
});
test('會發通知的價位：昨高昨低一定算，轉折價位要有重疊', () => {
  const e = (n, w = []) => LV.alertable({ n, with: w });
  A.deepEqual([e('昨高'), e('昨低'), e('昨中值'), e('支撐1'), e('支撐1', ['日20MA']), e('壓力2', ['5日高']), e('日5MA', ['昨高'])], [true, true, false, false, true, true, false]);
});
