/* 趨勢月報的 Markdown 轉換：縮排清單要變成第二層；任何寫法都不可以卡在無窮迴圈（2027-01 月報事件）。 */
const test = require('node:test'), assert = require('node:assert'), fs = require('fs'), path = require('path'), vm = require('vm');
const ROOT = path.join(__dirname, '..', '..');
const src = fs.readFileSync(path.join(ROOT, 'templates', 'trend.frag.html'), 'utf8');
const a = src.indexOf('  const esc = '), b = src.indexOf('  const issues = D.issues');
assert.ok(a > 0 && b > a, '找不到轉換程式的範圍');
const code = src.slice(a, b) + '\nrenderLines;';
const render = (md) => vm.runInNewContext(`${code}\nrenderLines(MD.split("\\n"))`, { MD: md }, { timeout: 2000 });

test('縮排清單＝上一項的第二層', () => {
  assert.equal(render('- A\n  - a1\n  - a2\n- B'), '<ul><li>A<ul><li>a1</li><li>a2</li></ul></li><li>B</li></ul>');
});
test('縮排的標題、引言、清單單獨出現也不會卡住', () => {
  for (const s of ['  # x', '  > x', '  - x', '#### x', '文字\n  > y\n  - z']) assert.ok(render(s).length > 0, s);
});
test('收錄的每一期月報都轉得完', () => {
  const dir = path.join(ROOT, 'reports', 'trend');
  const fsx = fs.readdirSync(dir).filter(f => f.endsWith('.md'));
  assert.ok(fsx.length >= 3);
  for (const f of fsx) assert.ok(render(fs.readFileSync(path.join(dir, f), 'utf8')).length > 500, f);
});
