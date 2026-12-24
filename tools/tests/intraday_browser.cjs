/* 期貨盤中 K 頁的瀏覽器測試（CI 用；合成資料，不碰 data/，也不連 GitHub）。
   用法（先 python3 tools/build.py）：node tools/tests/intraday_browser.cjs [--shots <資料夾>]
   檢查：未解鎖不顯示價格 → 錯密碼 → 解鎖 → 切商品、週期、均線、價位 → 重新整理後記得選擇 → 背景更新不跳畫面 → 讀不到資料時有說明；
         390px 與 1280px 都沒有整頁水平捲動；淺色、深色各一次；沒有 JavaScript 錯誤。 */
const http = require('http'), fs = require('fs'), path = require('path'), os = require('os'), cp = require('child_process');
const { chromium } = require('playwright');
const ROOT = path.resolve(__dirname, '..', '..'), tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'intraday-fx-'));
const shots = process.argv.includes('--shots') ? process.argv[process.argv.indexOf('--shots') + 1] : null;
const out = cp.spawnSync('python3', [path.join(__dirname, 'intraday_fixture.py'), tmp], { encoding: 'utf8' });
if (out.status !== 0) { console.error(out.stdout, out.stderr); process.exit(2); }
const { password } = JSON.parse(out.stdout.trim().split('\n').pop());
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.json': 'application/json', '.css': 'text/css', '.svg': 'image/svg+xml', '.png': 'image/png' };
const server = http.createServer((req, res) => {
  let p = decodeURIComponent(req.url.split('?')[0]); if (p.endsWith('/')) p += 'index.html';
  const f = p.startsWith('/data/futures/') ? path.join(tmp, 'fut', path.basename(p)) : path.normalize(path.join(ROOT, p));
  if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); res.end(); return; }
  res.writeHead(200, { 'Content-Type': MIME[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(res);
});
let bad = 0;
const ok = (c, m) => { if (!c) { bad++; console.log('  ✗', m); } };
const IGNORE = ['Failed to load resource', 'net::ERR', 'fonts.g'];

(async () => {
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  const url = `http://127.0.0.1:${server.address().port}/futures/intraday/`;
  const br = await chromium.launch(process.env.PW_CHROMIUM ? { executablePath: process.env.PW_CHROMIUM } : {});
  for (const [w, h, scheme] of [[1280, 900, 'light'], [390, 844, 'dark']]) {
    console.log(`${w}px ${scheme}`);
    const cx = await br.newContext({ viewport: { width: w, height: h }, colorScheme: scheme }), pg = await cx.newPage(), errs = [];
    let mode = 'ok', hits = 0;
    pg.on('pageerror', (e) => errs.push(String(e)));
    pg.on('console', (m) => { if (m.type() === 'error' && !IGNORE.some((x) => m.text().includes(x))) errs.push(m.text()); });
    await cx.route('https://raw.githubusercontent.com/**', (r) => {
      hits++;
      const f = path.join(tmp, 'intraday', path.basename(new URL(r.request().url()).pathname));
      return mode === 'ok' ? r.fulfill({ path: f, contentType: 'application/json', headers: { 'Access-Control-Allow-Origin': '*' } }) : r.fulfill({ status: 404, headers: { 'Access-Control-Allow-Origin': '*' } });
    });
    const text = (s) => pg.locator(s).innerText();
    const flat = async (m) => ok(await pg.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth) <= 1, `${m}：整頁有水平捲動`);
    await pg.goto(url);
    await pg.waitForSelector('#idLock input[type=password]');
    ok(await pg.locator('#idBody').isHidden(), '未解鎖時內容要藏起來');
    ok(hits === 0, '未解鎖時不該去讀盤中資料');
    await flat('未解鎖');
    await pg.fill('#idLock input[type=password]', 'wrong-password'); await pg.click('#idLock button[type=submit]');
    await pg.waitForFunction(() => /密碼/.test(document.querySelector('#idLock .err').textContent) || document.querySelector('#idLock .err').textContent.length > 4);
    ok(await pg.locator('#idBody').isHidden(), '錯密碼不可解鎖');
    await pg.fill('#idLock input[type=password]', password); await pg.click('#idLock button[type=submit]');
    await pg.waitForSelector('#idChart canvas', { timeout: 15000 });
    ok((await text('#idLv')).includes('昨高') && (await text('#idLv')).includes('現價'), '關鍵價位表要有昨高與現價');
    ok(/\d{2}\/\d{2} \d{2}:\d{2}/.test(await text('#idState')), '要寫最新一根的時間');
    await flat('解鎖後');
    if (shots) { fs.mkdirSync(shots, { recursive: true }); await pg.waitForTimeout(400); await pg.screenshot({ path: path.join(shots, `${w}-${scheme}.png`), fullPage: true }); }
    const leg60 = await text('#idLeg');
    await pg.click('#idPer [data-k="D"]');
    ok(/^\d{4}\/\d{2}\/\d{2}/.test(await text('#idLeg')), '日 K 圖例要顯示日期');
    await pg.click('#idPer [data-k="30"]');
    ok(await text('#idLeg') !== leg60, '切 30 分 K 圖例要變');
    await pg.click('#idMa [data-k="100"]'); ok((await text('#idLeg')).includes('MA100'), '開 MA100');
    await pg.click('#idGrp [data-k="gate"]'); ok((await text('#idLv')).includes('上關'), '開上下關');
    await pg.click('#idGrp [data-k="prev"]'); ok(!(await text('#idLv')).includes('昨高\n'), '關昨日高低');
    await pg.click('#idSym [data-k="mnq"]');
    await pg.waitForFunction(() => /\.\d\d/.test(document.querySelector('#idLeg').textContent));
    await pg.reload(); await pg.waitForSelector('#idChart canvas');
    ok(await pg.getAttribute('#idSym [data-k="mnq"]', 'aria-pressed') === 'true' && await pg.getAttribute('#idPer [data-k="30"]', 'aria-pressed') === 'true', '重新整理後要記得商品與週期');
    const n0 = hits; await pg.evaluate(() => document.dispatchEvent(new Event('visibilitychange'))); await pg.waitForTimeout(400);
    ok(hits > n0 && await pg.locator('#idGrid').isVisible(), '回到分頁要重新讀，畫面不能消失');
    mode = '404'; await pg.reload();
    await pg.waitForFunction(() => document.querySelector('#idState').textContent.includes('還沒有資料'));
    await flat('沒有資料');
    ok(!errs.length, 'JavaScript 錯誤：' + errs.slice(0, 3).join(' | '));
    await cx.close();
  }
  await br.close(); server.close(); fs.rmSync(tmp, { recursive: true, force: true });
  console.log(bad ? `失敗 ${bad} 項` : '全部通過'); process.exit(bad ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
