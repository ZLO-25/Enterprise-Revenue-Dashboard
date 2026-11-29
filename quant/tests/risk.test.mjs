// 執行：node --test quant/tests/risk.test.mjs
// 風險指標（assets/risk.js，全站唯一計算處）的固定案例
import { test } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const R = require("../../assets/risk.js");

const near = (a, b, eps = 1e-9) => assert.ok(Math.abs(a - b) < eps, `${a} ≠ ${b}`);
const rates = {
  series: {
    us_tbill3m: { source: "FRED TB3MS", url: "x", points: [["2020-01", 0], ["2020-02", 0], ["2020-03", 0], ["2020-04", 0]] },
    tw_policy: { source: "央行", url: "y", through: "2026-11-23", points: [["2019-06-01", 1.375], ["2020-03-20", 1.125]] },
  },
};

test("無風險利率為 0：夏普率＝平均報酬 ÷ 標準差 × √每年期數", () => {
  const dates = ["2020-01-01", "2020-02-01", "2020-03-01", "2020-04-01"];
  const v = [100, 110, 99, 121];
  const s = R.stats(dates, v, { rf: R.rfFor(rates, "USD") });
  const r = [0.1, 99 / 110 - 1, 121 / 99 - 1];
  const m = r.reduce((a, b) => a + b) / 3;
  const sd = Math.sqrt(r.reduce((a, b) => a + (b - m) ** 2, 0) / 2);
  const years = (Date.UTC(2020, 3, 1) - Date.UTC(2020, 0, 1)) / 86400000 / 365.25;
  const py = 3 / years;
  near(s.sharpe, (m / sd) * Math.sqrt(py));
  near(s.sortino, (m / Math.sqrt((99 / 110 - 1) ** 2 / 3)) * Math.sqrt(py));
  near(s.mdd, 99 / 110 - 1);
  assert.equal(s.mddPeak, "2020-02-01"); assert.equal(s.mddTrough, "2020-03-01");
  near(s.cagr, Math.pow(1.21, 1 / years) - 1);
  assert.equal(s.short, true);
  assert.equal(s.why, null);
});

test("無風險利率依當時的月份扣（4% 年利率、一年 → 扣掉 4%）", () => {
  const rr = { series: { us_tbill3m: { source: "s", points: [["2021-01", 4], ["2021-02", 4]] } } };
  const rf = R.rfFor(rr, "USD");
  const s = R.stats(["2021-01-01", "2021-01-31", "2021-02-15"], [100, 101, 103], { rf });
  near(s.rfAvg, 4);
  assert.ok(s.sharpe > 0);
});

test("最近 2 個月還沒公布 → 沿用並註明；超過 2 個月 → 不算、寫原因", () => {
  const rf = R.rfFor(rates, "USD");
  const ok = R.stats(["2020-04-01", "2020-05-15", "2020-06-20"], [1, 2, 3], { rf });
  assert.equal(ok.carried, true); assert.notEqual(ok.sharpe, null);
  const no = R.stats(["2020-04-01", "2020-07-10", "2020-07-20"], [1, 2, 3], { rf });
  assert.equal(no.sharpe, null); assert.match(no.why, /2020-07 沒有資料/);
});

test("資料起點之前 → 不算；台幣用重貼現率階梯；其他幣別沒有", () => {
  const usd = R.stats(["2019-12-01", "2020-01-15", "2020-02-01"], [1, 2, 3], { rf: R.rfFor(rates, "USD") });
  assert.equal(usd.sharpe, null); assert.match(usd.why, /2019-12 沒有資料/);
  const tw = R.rfFor(rates, "TWD");
  assert.equal(tw.get("2020-03-19").v, 1.375); assert.equal(tw.get("2020-03-20").v, 1.125); assert.equal(tw.get("2019-01-01"), null);
  assert.equal(R.rfFor(rates, "KRW"), null);
  const krw = R.stats(["2020-01-01", "2020-02-01", "2020-03-01"], [1, 2, 3], { rf: null });
  assert.equal(krw.sharpe, null); assert.ok(krw.why);
});

test("start／end 切期間、null 收盤價跳過、資料太少回 error", () => {
  const d = ["2020-01-01", "2020-01-02", "2020-01-03", "2020-01-06", "2020-01-07"];
  const s = R.stats(d, [1, null, 2, 3, 4], { start: "2020-01-02", end: "2020-01-06" });
  assert.ok(s.error);                            // 只剩 2 天
  const t = R.stats(d, [1, null, 2, 3, 4], {});
  assert.equal(t.n, 4); assert.equal(t.start, "2020-01-01");
});

test("滿 3 年不標樣本短", () => {
  const s = R.stats(["2018-01-01", "2019-06-01", "2021-01-02"], [1, 1.2, 1.5], {});
  assert.equal(s.short, false);
});
