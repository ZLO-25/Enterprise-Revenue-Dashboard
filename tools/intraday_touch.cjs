/* 碰價判斷（tools/intraday_update.py 呼叫；計算全部在 assets/levels.js，和網頁同一份）。
   stdin：{ b30: [[t,o,h,l,c,v]…], days: [[日期,o,h,l,c,v]…] }（已接好的全部資料）
   stdout：{ date: 目前交易日, events: [{ t, n, p, dir, with }] }，只留「會發通知」的價位。t＝碰到的那根 30 分 K 的結束時間 */
const LV = require('../assets/levels.js');
const obj = ([t, o, h, l, c, v]) => ({ t, o, h, l, c, v });
const inp = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const b30 = inp.b30.map(obj), date = b30.length ? LV.tradeDate(b30[b30.length - 1].t) : null;
const days = inp.days.map(obj).concat(LV.toDaily(b30)).filter((b) => b.t < date);
const events = date && days.length ? LV.touches(b30, days, date, new Set(['prev', 'gate', 'ma', 'range', 'swing'])).filter(LV.alertable) : [];
process.stdout.write(JSON.stringify({ date, events }));
