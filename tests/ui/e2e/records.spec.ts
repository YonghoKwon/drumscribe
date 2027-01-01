import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'

const job = 'a'.repeat(32)
const practice = 'b'.repeat(32)
const beat = 'c'.repeat(32)
const old = 'd'.repeat(32)
const sound = 'e'.repeat(32)
const date = '2027-01-01T13:00:00Z'

test('녹음 목록이 일시적으로 없어도 삭제 전에 연결된 소리를 안내한다', async ({ page }) => {
  await page.route('**/api/practice-recordings', r => r.fulfill({ status: 503 }))
  await page.route('**/api/practice-log', r => r.fulfill({ json: [{
    id: beat, kind: 'analysis', recording_id: sound, date, title: '보관 연습',
    bpm_average: 100, keep_ratio: 1, even_label: '고르게', trend_label: '그대로', spots: [], report: {},
  }] }))
  await page.goto('#/records')
  page.once('dialog', async dialog => {
    expect(dialog.message()).toContain('보관한 소리도 지워져요.')
    await dialog.dismiss()
  })
  await page.getByRole('button', { name: '보관 연습 기록 삭제' }).click()
  await expect(page.getByRole('button', { name: '보관 연습 기록 삭제' })).toBeVisible()
})

test('연주 점검 진행 상태를 갱신하고 추천 마디의 반복 링크를 보여 준다', async ({ page }) => {
  let polls = 0
  await page.route(`**/api/jobs/${job}`, route => route.fulfill({ json: { revision: 2, title: '연습 악보' } }))
  await page.route(`**/api/jobs/${job}/events.json`, route => route.fulfill({ json: { notation: { bpm: 100, measure_count: 8 } } }))
  await page.route(`**/api/jobs/${job}/practice/${practice}`, route => route.fulfill({
    json: ++polls === 1 ? { status: 'queued', progress: 5 } : {
      status: 'done',
      result: { score_revision: 2, report: {
        headline: '대체로 잘 맞았어요', focus: '5마디에서 빨라졌어요', start_bar: 3, end_bar: 6,
        target_bpm: 100, played_bpm: 101.5, ok_ratio: .949, counts: { early: 2, late: 1, missed: 0, ok: 56 },
        excluded_measures: 1, ended_early: false, last_played_bar: 6,
        measures: [{ bar: 3, state: 'ok' }, { bar: 4, state: 'unclear' }, { bar: 5, state: 'early' }, { bar: 6, state: 'ok' }],
        cards: [{ status: 'early', reason: '스네어 2개가 빨랐어요', start_bar: 5, end_bar: 5, practice_range: { start_bar: 4, end_bar: 5 } }],
      } },
    },
  }))
  await page.setViewportSize({ width: 320, height: 568 })
  await page.goto(`#/records/${job}/${practice}`)
  await expect(page.getByRole('status')).toHaveText('다른 점검이 끝나기를 기다려요.')
  await expect(page.getByRole('heading', { name: '대체로 잘 맞았어요' })).toBeVisible()
  await expect(page.getByText('94%', { exact: true })).toBeVisible()
  await expect(page.getByText(/빗금으로 표시한 1마디/)).toBeVisible()
  const repeat = page.getByRole('link', { name: '4–5마디 70 BPM으로 반복' })
  await expect(repeat).toHaveAttribute('href', `#/practice/${job}/4/5/70/mic`)
  await expect(repeat).toHaveAttribute('data-repeat', 'true')
  await expect(page.getByRole('link', { name: '처음부터 다시' })).toHaveAttribute('href', `#/practice/${job}/3/6/100/mic`)
  await expect(page.getByRole('link', { name: '악보에서 보기' })).toHaveAttribute('href', `#/scores/${job}`)
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320)
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([])
})

test('기존 기록의 값과 박자 결과를 열고 녹음을 포함한 기록을 삭제한다', async ({ page }) => {
  let deleted = false
  const older = { id: old, title: '이전 연습', screen: 'live', date, start_bar: 1, end_bar: 2, target_bpm: 90,
    ok_ratio: .842, mean_ms: -2, tempo_start: 94, tempo_end: 90 }
  const newer = { id: beat, title: '박자 연습', kind: 'analysis', screen: 'beat', date, target_bpm: 100,
    bpm_average: 102, keep_ratio: .8, even_ms: 10, even_label: '고르게 쳤어요', trend_label: '빨라졌어요',
    spots: ['5–8초'], recording_id: sound, report: { reference: 100, curve: [{ time: 1, bpm: 100, segment: 0 }, { time: 2, bpm: 102, segment: 0 }] } }
  await page.route('**/api/practice-log', route => route.fulfill({ json: deleted ? [older] : [older, newer] }))
  await page.route('**/api/practice-recordings', route => route.fulfill({ json: deleted ? [] : [{ id: sound, date, name: '연습.wav', settings: {} }] }))
  await page.route(`**/api/practice-log/${beat}`, async route => {
    expect(route.request().method()).toBe('DELETE')
    deleted = true
    await route.fulfill({ status: 204 })
  })
  await page.goto('#/records')
  await expect(page.getByText(/맞음 84\.2%/)).toBeVisible()
  await expect(page.getByText('보관한 소리 있음')).toBeVisible()
  await page.getByRole('link', { name: '박자 연습 결과 보기' }).click()
  await expect(page.getByRole('heading', { name: '박자 연습' })).toBeVisible()
  await expect(page.getByRole('img', { name: '시간에 따라 기준보다 빠르거나 늦은 정도' })).toBeVisible()
  await expect(page.getByRole('link', { name: '녹음 다시 점검' })).toHaveAttribute('href', `#/tempo?record=${sound}`)
  await page.getByRole('main').getByRole('link', { name: '기록', exact: true }).click()
  page.once('dialog', async dialog => {
    expect(dialog.message()).toContain('보관한 소리도 지워져요.')
    await dialog.accept()
  })
  await page.getByRole('button', { name: '박자 연습 기록 삭제' }).click()
  await expect(page.getByRole('heading', { name: '박자 연습' })).toHaveCount(0)
  await expect(page.getByRole('status')).toHaveText('기록을 삭제했어요.')
  expect(deleted).toBe(true)
})
