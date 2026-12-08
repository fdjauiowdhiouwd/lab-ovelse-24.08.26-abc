const { chromium } = require('playwright'); const fs = require('fs');
(async () => { const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.goto('http://127.0.0.1:8769/endcard.html'); await p.waitForFunction(() => window.ready === true, null, { timeout: 60000 });
  fs.mkdirSync(__dirname + '/endf', { recursive: true });
  for (let f = 0; f < 147; f++) { const t = 13.62 + f / 30; await p.evaluate(t => window.frame(t), t); await p.screenshot({ path: `${__dirname}/endf/e_${String(f).padStart(3, '0')}.jpg`, type: 'jpeg', quality: 95 }); }
  await b.close(); console.log('end frames ok'); })();
