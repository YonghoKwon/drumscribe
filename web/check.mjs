import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { createInterface } from 'node:readline'
import { chromium } from 'playwright'
import { encodeWav } from '../frontend/beat-report.mjs'

const server = spawn('python', ['web/serve.py', '0'], { windowsHide: true, stdio: ['ignore', 'pipe', 'inherit'] })
let browser
try {
  const lines = createInterface({ input: server.stdout })
  const { value: base } = await lines[Symbol.asyncIterator]().next()
  assert.match(base, /^http:\/\/127\.0\.0\.1:\d+\/drumscribe\/$/)
  browser = await chromium.launch()
  const page = await browser.newPage({ viewport: { width: 375, height: 667 } })
  const violations = []
  page.on('pageerror', error => violations.push(error.message))
  page.on('console', message => { if (message.type() === 'error') violations.push(message.text()) })
  page.context().on('request', request => {
    const url = request.url()
    if (url.startsWith('blob:') || url.startsWith('data:')) return
    if (request.method() !== 'GET' || !url.startsWith(base) || url.includes('/api/')) violations.push(url)
  })
  await page.goto(base)
  await page.getByRole('heading', { name: '박자 점검', exact: true }).waitFor()
  const rate = 44100
  const samples = new Float32Array(rate * 24)
  for (let beat = 0; beat < 40; beat++) {
    const start = Math.round((0.15 + beat * 0.6) * rate)
    for (let i = 0; i < 3000; i++) samples[start + i] = 0.8 * Math.exp(-i / 600) * Math.sin(2 * Math.PI * 103 * i / rate)
  }
  await page.locator('input[type=file]').last().setInputFiles({
    name: 'pulses.wav', mimeType: 'audio/wav', buffer: Buffer.from(encodeWav(samples, rate)),
  })
  await page.getByRole('heading', { name: '박자 점검 결과' }).waitFor({ timeout: 90000 })
  const bpm = Number(await page.locator('.tempo-result-number strong').innerText())
  assert.ok(Math.abs(bpm - 100) <= 0.5, '100 BPM pulse train: ' + bpm)
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false)
  assert.deepEqual(violations, [])
  console.log('Standalone browser: %d BPM, no uploads or requests outside the site', bpm)
} finally {
  await browser?.close()
  server.kill()
}
