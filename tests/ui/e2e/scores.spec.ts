import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'

const pdf = '1'.repeat(32)
const job = '2'.repeat(32)
const audio = '3'.repeat(32)
const original = '4'.repeat(32)
const musicXml = `<?xml version="1.0" encoding="UTF-8"?>
<score-partwise version="4.0"><part-list><score-part id="P1"><part-name>Drums</part-name></score-part></part-list>
<part id="P1"><measure number="1"><attributes><divisions>4</divisions><time><beats>4</beats><beat-type>4</beat-type></time>
<clef><sign>percussion</sign></clef></attributes><direction placement="above"><direction-type><words font-size="8" xml:space="preserve">Score legend</words></direction-type></direction>
<note><rest measure="yes"/><duration>16</duration><type>whole</type></note></measure>
<measure number="2"><note><rest measure="yes"/><duration>16</duration><type>whole</type></note></measure></part></score-partwise>`

async function scoreAssets(page: Page) {
  await page.route('**/vendor/opensheetmusicdisplay.min.js', route => route.fulfill({ path: 'frontend/vendor/opensheetmusicdisplay.min.js', contentType: 'text/javascript' }))
  await page.route('**/ghost-notes.js?*', route => route.fulfill({ path: 'frontend/ghost-notes.js', contentType: 'text/javascript' }))
  await page.route('**/score.musicxml?*', route => route.fulfill({ body: musicXml, contentType: 'application/xml' }))
}

test('PDF를 올리고 원본과 대조해 저장한 뒤 확정본을 연습한다', async ({ page }) => {
  await scoreAssets(page)
  let uploaded = false
  let polls = 0
  let ready = false
  let revision = 1
  let confirmed = false
  let edits = 0
  await page.route('**/api/library', route => {
    if (uploaded) polls++
    return route.fulfill({ json: uploaded ? [{
      id: pdf, kind: 'pdf', title: '두 마디 연습.pdf', status: !ready ? 'reading' : confirmed ? 'ready' : 'review',
      progress: ready ? 100 : 10, review_count: revision === 1 ? 1 : 0, question_count: 0, measure_count: 2, bpm: 100,
      job_id: confirmed ? job : null, retry: false,
    }] : [] })
  })
  await page.route('**/api/scores', async route => {
    expect(route.request().method()).toBe('POST')
    expect(route.request().postData()).toContain('filename="warmup.pdf"')
    uploaded = true
    await route.fulfill({ status: 202, json: { id: pdf } })
  })
  await page.route(`**/api/scores/${pdf}/score`, route => route.fulfill({ json: {
    state: { title: '두 마디 연습.pdf', revision, confirmed, practice_job_id: confirmed ? job : null },
    score: { bpm: 100, pages: [{ page: 1, width: 600, height: 800 }], bars: [
      { number: 1, time_signature: '4/4', page: 1, source_rect: [12, 25, 488, 95], hits: [], review: revision === 1 ? [{ reason: '타격 위치를 확인해 주세요' }] : [] },
      { number: 2, time_signature: '4/4', hits: [], review: [] },
    ] },
  } }))
  await page.route(`**/api/scores/${pdf}/assets/page-1.png`, route => route.fulfill({
    body: '<svg xmlns="http://www.w3.org/2000/svg" width="600" height="800"><path d="M12 50H488" stroke="black"/></svg>', contentType: 'image/svg+xml',
  }))
  await page.route(`**/api/scores/${pdf}/edit`, async route => {
    edits++
    expect(route.request().postDataJSON()).toMatchObject({ revision: 1, measure: 1, reviewed: true, drop_overflow: false, hits: [{ instrument: 'snare', tick: 4 }] })
    revision++
    await route.fulfill({ json: { revision } })
  })
  await page.route(`**/api/scores/${pdf}/confirm`, async route => {
    expect(route.request().postDataJSON()).toEqual({ revision: 2 })
    confirmed = true
    await route.fulfill({ json: { revision, confirmed, practice_job_id: job } })
  })
  await page.route('**/api/practice-scores', route => route.fulfill({ json: [{ id: job, score_id: pdf, title: '두 마디 연습.pdf', kind: 'PDF 악보' }] }))
  await page.route('**/api/practice-log', route => route.fulfill({ json: [] }))
  await page.route(`**/api/jobs/${job}`, route => route.fulfill({ json: { id: job, title: '두 마디 연습.pdf', status: 'done', revision: 2 } }))
  await page.route(`**/api/jobs/${job}/events.json`, route => route.fulfill({ json: { notation: { bpm: 100, measure_count: 2 }, events: [] } }))

  await page.setViewportSize({ width: 320, height: 640 })
  await page.goto('#/scores')
  await expect(page.getByText('PDF 악보나 음원 파일을 더해 보세요.')).toBeVisible()
  await page.getByRole('link', { name: '악보 더하기' }).click()
  await page.getByLabel('PDF 파일').setInputFiles({ name: 'warmup.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-1.7') })
  await page.getByRole('button', { name: 'PDF 올리기' }).click()
  await expect(page.getByRole('progressbar', { name: '두 마디 연습.pdf 작업 진행률' })).toBeVisible()
  const pendingPolls = polls
  ready = true
  await expect(page.locator('.score-paper > div svg').first()).toBeVisible()
  expect(polls).toBeGreaterThan(pendingPolls)
  await page.getByRole('button', { name: 'PDF 확인하고 수정하기' }).click()
  await expect(page.getByRole('img', { name: '1마디 PDF 원본, 1쪽' })).toBeVisible()
  await page.getByLabel('악기', { exact: true }).selectOption('snare')
  await page.getByLabel('위치 (16분음표 단위)', { exact: true }).fill('4')
  await page.getByRole('button', { name: '음표 넣기', exact: true }).click()
  page.once('dialog', async dialog => { expect(dialog.message()).toContain('저장하지 않은 수정'); await dialog.dismiss() })
  await page.getByRole('navigation').getByRole('link', { name: '연습' }).click()
  await expect(page.getByText('저장하지 않은 수정이 있어요.', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: '저장하고 확인 표시 지우기' }).click()
  await expect(page.getByText('수정한 악보를 저장했어요.', { exact: true })).toBeVisible()
  expect(edits).toBe(1)
  await page.getByRole('button', { name: '악보 전체로' }).click()
  await page.getByRole('button', { name: '악보 확정하기' }).click()
  const practice = page.getByRole('link', { name: '연습하기', exact: true })
  await expect(practice).toHaveAttribute('href', `#/practice/${job}`)
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320)
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([])
  await practice.click()
  await expect(page).toHaveURL(new RegExp(`#/practice/${job}$`))
})

test('음원 채보가 끝나면 악보를 열고 첫 박과 빠르기를 보정한다', async ({ page }) => {
  await scoreAssets(page)
  let uploaded = false
  let ready = false
  let state = { id: audio, title: '드럼 연습.wav', status: 'done', revision: 1, bpm: 100, first_beat: 0, duration: 5, measure_count: 2 }
  await page.route('**/api/library', route => route.fulfill({ json: uploaded ? [{
    ...state, kind: 'audio', status: ready ? 'ready' : 'reading', progress: ready ? 100 : 40,
    retry: false, review_count: 0, question_count: 0, job_id: audio,
  }] : [] }))
  await page.route('**/api/jobs', async route => {
    expect(route.request().method()).toBe('POST')
    expect(route.request().postData()).toContain('name="mode"')
    expect(route.request().postData()).toContain('drums')
    uploaded = true
    await route.fulfill({ status: 202, json: { id: audio } })
  })
  await page.route(`**/api/jobs/${audio}`, route => route.fulfill({ json: state }))
  await page.route(`**/api/jobs/${audio}/notation`, async route => {
    expect(route.request().postDataJSON()).toEqual({ bpm: 95, first_beat: 0.25 })
    state = { ...state, revision: 2, bpm: 95, first_beat: 0.25 }
    await route.fulfill({ json: state })
  })

  await page.goto('#/scores/add')
  await page.getByRole('button', { name: '녹음·음원' }).click()
  await page.getByLabel('음원에 들어 있는 소리').selectOption('drums')
  await page.getByLabel('음원 파일', { exact: true }).setInputFiles({ name: 'warmup.wav', mimeType: 'audio/wav', buffer: Buffer.from('RIFF') })
  await page.getByRole('button', { name: '음원으로 악보 만들기' }).click()
  await expect(page.getByRole('progressbar', { name: '드럼 연습.wav 작업 진행률' })).toBeVisible()
  ready = true
  const notation = page.locator('.score-paper > div svg').first()
  await expect(notation).toBeVisible()
  await expect(notation).not.toContainText('Score legend')
  await page.getByText('채보 박자와 시작 위치 수정', { exact: true }).click()
  await page.getByLabel('BPM', { exact: true }).fill('95')
  await page.getByLabel('첫 박 위치 (초)', { exact: true }).fill('0.25')
  await page.getByRole('button', { name: '저장하고 다시 그리기' }).click()
  await expect(page.getByText('바꾼 박자로 악보를 저장했어요.')).toBeVisible()
  await expect(page.getByRole('link', { name: '연습하기' })).toHaveAttribute('href', `#/practice/${audio}`)
})

test('기록의 PDF 작업 ID는 해당 확정본을 연다', async ({ page }) => {
  await scoreAssets(page)
  await page.route('**/api/library', route => route.fulfill({ json: [] }))
  await page.route(`**/api/jobs/${job}`, route => route.fulfill({ json: { id: job, title: '지난 PDF', status: 'done', score_id: original, score_revision: 2, source_type: 'pdf', measure_count: 2 } }))
  await page.goto(`#/scores/${job}`)
  await expect(page.getByRole('heading', { name: '지난 PDF' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'PDF 원본과 편집 열기' })).toHaveAttribute('href', `#/scores/${original}`)
  await expect(page.getByText('PDF 확정본 · 버전 2')).toBeVisible()
  const notation = page.locator('.score-paper > div svg').first()
  await expect(notation).toBeVisible()
  await expect(notation).toContainText('Score legend')
})
