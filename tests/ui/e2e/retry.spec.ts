import { test, expect, type Page } from '@playwright/test'

const job = 'a'.repeat(32)
const take = 'b'.repeat(32)

async function prepare(page: Page) {
  await page.addInitScript(() => {
    if (!navigator.mediaDevices) return
    Object.defineProperty(navigator.mediaDevices, 'getUserMedia', { value: async () => {
      document.body.dataset.microphone = 'opened'
      const ctx = new AudioContext({ sampleRate: 44100 })
      const output = ctx.createMediaStreamDestination()
      const node = ctx.createOscillator()
      node.connect(output)
      node.start()
      await ctx.resume()
      return output.stream
    } })
  })
  await page.route('**/api/**', route => {
    const path = new URL(route.request().url()).pathname
    if (path.endsWith('/practice-log')) return route.fulfill({ json: [] })
    if (path.endsWith('/practice-scores')) return route.fulfill({ json: [{ id: job, title: '반복 확인' }] })
    if (path.endsWith('/events.json')) return route.fulfill({ json: {
      notation: { bpm: 300, measure_count: 3 }, events: [{ instrument: 'kick', grid_tick: 16 }],
    } })
    if (path.endsWith(take)) return route.fulfill({ json: {
      status: 'done', result: { score_revision: 1, report: {
        headline: '다시 연습해요', start_bar: 1, end_bar: 3, target_bpm: 300, played_bpm: 300,
        ok_ratio: 0.8, counts: { early: 1, missed: 0, late: 0 }, excluded_measures: 0,
        cards: [{ start_bar: 2, end_bar: 2, reason: '빠름', practice_range: { start_bar: 2, end_bar: 2 } }],
      } },
    } })
    return route.fulfill({ json: { title: '반복 확인', revision: 1 } })
  })
  await page.goto(`#/records/${job}/${take}`)
  return page.getByRole('link', { name: '2마디 210 BPM으로 반복' })
}

test('추천 구간으로 이동하다가 되돌리면 앞으로 가도 마이크를 켜지 않는다', async ({ page }) => {
  const repeat = await prepare(page)
  let release!: () => void
  const wait = new Promise<void>(resolve => { release = resolve })
  await page.route('**/api/practice-scores', async r => { await wait; await r.fallback() })
  await repeat.click()
  await expect(page.locator('#score-choice')).toBeDisabled()
  await page.goBack()
  await expect(repeat).toBeVisible()
  release()
  await page.goForward()
  await expect(page.locator('.part-line')).toContainText('2마디 · 210 BPM')
  await expect(page.getByRole('button', { name: '마이크로 시작' })).toBeEnabled()
  await expect(page.locator('body')).not.toHaveAttribute('data-microphone', 'opened')
})

test('추천 한 번으로 준비 마디 뒤 같은 구간을 반복 녹음한다', async ({ page }) => {
  const repeat = await prepare(page)
  test.skip(await page.evaluate(() => typeof AudioContext === 'undefined' || typeof MediaRecorder === 'undefined' || typeof AudioWorkletNode === 'undefined'), '웹 오디오 입력 불가')
  await repeat.click()
  await expect(page.getByText(/2회차 · 목표 210 BPM/)).toBeVisible({ timeout: 12000 })
  await page.getByRole('button', { name: '끝내기' }).click()
  await expect(page.getByRole('link', { name: '녹음 저장' })).toHaveAttribute('href', /^blob:/)
})
