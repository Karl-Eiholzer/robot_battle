// Holds 4 isolated browser pages (one per player) and takes commands over HTTP.
//   POST /  {"p":0, "op":"...", ...}   (p = player page 0-3)
// Ops: goto{url} shot{name} click{x,y,button?} drag{x,y,path:[[x,y],...]}
//      wheel{x,y,dy} type{text} press{key} wait{ms} eval{js} console
// Env: SHOTS_DIR (default ./shots), PORT (default 9333), PAGES (default 4)
const { chromium } = require('playwright');
const http = require('http');
const path = require('path');

const OUT = path.resolve(process.env.SHOTS_DIR || 'shots');
const PORT = Number(process.env.PORT || 9333);
const N = Number(process.env.PAGES || 4);
require('fs').mkdirSync(OUT, { recursive: true });
const pages = [];
const logs = Array.from({ length: N }, () => []);

(async () => {
  const browser = await chromium.launch({
    headless: true,
    // Godot's web export needs WebGL; headless Chromium only has it through SwiftShader
    args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'],
    // Playwright's own SIGTERM/SIGINT handlers only close the browser, which leaves
    // this process (and its HTTP server) running with dead pages. Exit here instead.
    handleSIGTERM: false,
    handleSIGINT: false,
    handleSIGHUP: false,
  });
  for (const sig of ['SIGTERM', 'SIGINT', 'SIGHUP']) {
    process.on(sig, () => browser.close().catch(() => {}).finally(() => process.exit(0)));
  }
  for (let i = 0; i < N; i++) {
    // Separate contexts, so each player has its own storage and API key
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    const page = await ctx.newPage();
    page.on('console', m => logs[i].push(`[${m.type()}] ${m.text()}`));
    page.on('pageerror', e => logs[i].push(`[pageerror] ${e.message}`));
    pages.push(page);
  }

  http.createServer((req, res) => {
    let body = '';
    req.on('data', c => (body += c));
    req.on('end', async () => {
      try {
        const c = JSON.parse(body || '{}');
        const p = c.p ?? 0;
        const page = pages[p];
        let out = 'ok';
        switch (c.op) {
          case 'goto': await page.goto(c.url, { waitUntil: 'load' }); break;
          case 'shot': {
            const f = path.join(OUT, `p${p}_${c.name || 'shot'}.png`);
            await page.screenshot({ path: f });
            out = f; break;
          }
          case 'click': await page.mouse.click(c.x, c.y, { button: c.button || 'left' }); break;
          case 'drag':
            await page.mouse.move(c.x, c.y); await page.mouse.down();
            for (const [x, y] of c.path) await page.mouse.move(x, y, { steps: 4 });
            await page.mouse.up(); break;
          case 'wheel': await page.mouse.move(c.x, c.y); await page.mouse.wheel(0, c.dy); break;
          case 'type': await page.keyboard.type(c.text, { delay: 30 }); break;
          case 'press': await page.keyboard.press(c.key); break;
          case 'wait': await page.waitForTimeout(c.ms); break;
          case 'eval': out = JSON.stringify(await page.evaluate(c.js)); break;
          case 'console': out = logs[p].splice(0).join('\n'); break;
          default: out = 'unknown op';
        }
        res.end(String(out));
      } catch (e) {
        res.statusCode = 500; res.end(String(e));
      }
    });
  }).listen(PORT, '127.0.0.1', () => console.log(`driver ready on ${PORT}`));
})();
