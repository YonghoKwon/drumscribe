// Run against scripts/isolated_server.py with a synthetic job and WAV in this checkout.
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require('playwright');

async function main() {
  const [port, job, wav] = process.argv.slice(2);
  assert.ok(/^88(?:[5-9]\d)$/.test(port) && /^[0-9a-f]{32}$/.test(job),
    'Supply an isolated port (8850–8899), synthetic job ID and WAV path');
  const relative = path.relative(path.resolve('var/qa'), path.resolve(wav));
  assert.ok(relative && !relative.startsWith('..') && !path.isAbsolute(relative));
  const browser = await chromium.launch({
    executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    headless: true,
    args: ['--disable-gpu', '--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream',
      '--use-file-for-fake-audio-capture=' + path.resolve(wav)],
  });
  try {
    for (const mode of ['liveListen', 'livePlay', 'liveMic']) {
      const context = await browser.newContext({viewport: {width: 393, height: 852}, permissions: ['microphone']});
      const page = await context.newPage();
      const exceptions = [];
      page.on('pageerror', error => exceptions.push(error.message));
      await page.goto(`http://127.0.0.1:${port}/live.html?job=${job}`);
      await page.waitForSelector('.bar-targets button');
      const picker = page.locator('#liveReference');
      const name = await picker.locator('option:checked').textContent();
      if (mode === 'livePlay') await page.setInputFiles('#liveFile', wav);
      await page.click('#' + mode);
      await page.waitForFunction(() => liveTest.running);

      async function checkLocked() {
        assert.ok(await picker.isVisible());
        const caption = page.locator('.reference-name');
        assert.ok(await caption.isVisible());
        assert.ok(name.endsWith(await caption.innerText()));
        assert.ok(await picker.isDisabled());
        assert.equal(await picker.inputValue(), job);
        assert.equal(await picker.locator('option:checked').textContent(), name);
        assert.ok(await picker.evaluate(el => {
          const r = el.getBoundingClientRect();
          return r.left >= 0 && r.right <= innerWidth && r.top >= 0 && r.bottom <= innerHeight
            && document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2) === el;
        }));
      }
      await checkLocked();
      if (mode !== 'liveMic') {
        await page.click('#livePause');
        await page.waitForFunction(() => liveTest.context.state === 'suspended');
        await checkLocked();
      }
      await page.evaluate(() => {
        document.querySelector('#liveStop').addEventListener('click', () => {
          window.stoppedAt = performance.now();
        }, {once: true, capture: true});
      });
      await page.click('#liveStop');
      const elapsed = await page.waitForFunction(() => {
        if (!document.querySelector('#liveReference').disabled) return performance.now() - window.stoppedAt;
      }, undefined, {timeout: 1000});
      const milliseconds = await elapsed.jsonValue();
      assert.ok(milliseconds <= 1000);
      // Background detailed analysis must not reclaim the picker.
      await page.waitForTimeout(1100);
      assert.ok(await picker.isEnabled());
      assert.deepEqual(exceptions, []);
      console.log(JSON.stringify({mode, name, releasedMs: milliseconds}));
      await context.close();
    }
  } finally {
    await browser.close();
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
