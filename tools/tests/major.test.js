// node --test tools/tests/major.test.js
const test = require('node:test');
const assert = require('node:assert/strict');
const M = require('../../assets/major.js');

const T = '2026-12-22';
const L = [
  { date: '2026-11-12', form: '8-K', kind: 'exec', label: '高階主管或董事異動', who: '執行長', acc: '0001045810-26-000082', url: 'https://www.sec.gov/a', high: true },
  { date: '2026-12-09', form: '10-Q', kind: 'controls', label: '公司說內部控制（揭露控制）無效', acc: '0001045810-26-000101', url: 'https://www.sec.gov/b', high: true },
  { date: '2026-12-08', form: '8-K', kind: 'exec', label: 'x', acc: '1', url: 'https://www.sec.gov/c', high: false },
  { date: '2026-09-01', form: '8-K', kind: 'exec', label: '太舊', acc: '2', url: 'https://www.sec.gov/d', high: true },
];
const MS = [{ d: '2026-11-12', t: '黃仁勳辭去職務', src: 'https://www.sec.gov/Archives/edgar/data/1045810/000104581026000082/x.htm' }];

test('首頁：一家公司一行，只看最近 10 天，連到個股頁的提醒框', () => {
  const r = M.home({ companies: { nvda: { major: L }, tsmc: {}, off: { major: L } } }, T, (c) => c === 'nvda' ? { name: '輝達', href: 'nvda/' } : null);
  assert.equal(r.length, 0);                                    // 12/09 到 12/22 已經 13 天
  const r2 = M.home({ companies: { nvda: { major: L } } }, '2026-12-15', () => ({ name: '輝達', href: 'nvda/' }));
  assert.deepEqual(r2, [{ d: '2026-12-09', text: '輝達 有重大申報：公司說內部控制（揭露控制）無效（12/09）', href: 'nvda/#major' }]);
});

test('個股頁：有中文說明就用時間軸那句，不重要與太舊的不列', () => {
  const h = M.html(L, MS, null, null, T);
  assert.match(h, /黃仁勳辭去職務/);
  assert.match(h, /內部控制（揭露控制）無效/);
  assert.doesNotMatch(h, /太舊/);
  assert.doesNotMatch(h, /結論可能過時/);                       // 沒有分析卡就不提分析
});

test('個股頁：分析寫完之後才發生的事、股價變動 20% 以上，提醒結論可能過時', () => {
  const h = M.html(L, MS, { date: '2026-11-20' }, { then: 180, now: 141.44, d: '2026-12-21' }, T);
  assert.match(h, /11\/20 寫的.*結論可能過時/s);
  assert.match(h, /跌 21%/);
  assert.ok(h.indexOf('內部控制') < h.indexOf('分析之前就有的') && h.indexOf('分析之前就有的') < h.indexOf('黃仁勳'));   // 分析之前的事分開列
  assert.doesNotMatch(M.html(L, MS, { date: '2026-12-20' }, { then: 100, now: 119, d: '2026-12-21' }, T), /結論可能過時/);
});

test('什麼都沒有就不顯示', () => {
  assert.equal(M.html([], [], { date: '2026-12-01' }, { then: 100, now: 110, d: T }, T), '');
  assert.equal(M.html(null, null, null, null, T), '');
});

test('內容有特殊字元時要跳脫', () => {
  assert.doesNotMatch(M.html([{ date: '2026-12-20', form: '8-K', label: '<img src=x>', acc: '9', url: 'https://x', high: true }], [], null, null, T), /<img/);
});
