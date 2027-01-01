import { expect, test, type Page } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'

const runId = 'a'.repeat(32)
const scoreId = 'b'.repeat(32)
const recordId = 'c'.repeat(32)
const report = {
  state: 'ok', message: '평균 99.8 BPM. 빠르기를 잘 지켰어요.', target: 100, reference: 100, reference_kind: 'target',
  bpm_average: 99.8, keep: { ratio: 0.94, percent: 94, label: '잘 지켰어요' }, even: { ms: 9, label: '고르게' },
  trend: { first_bpm: 99, last_bpm: 100, label: '그대로' },
  curve: [{ time: 0, bpm: 99, segment: 0 }, { time: 10, bpm: 100, segment: 0 }],
  spots: [{ start: 7, end: 8, direction: 'fast', label: '0:07~0:08 빨라졌어요' }],
}

function wav() {
  const rate = 8000
  const data = Buffer.alloc(44 + rate * 2)
  data.write('RIFF', 0)
  data.writeUInt32LE(data.length - 8, 4)
  data.write('WAVEfmt ', 8)
  data.writeUInt32LE(16, 16)
  data.writeUInt16LE(1, 20)
  data.writeUInt16LE(1, 22)
  data.writeUInt32LE(rate, 24)
  data.writeUInt32LE(rate * 2, 28)
  data.writeUInt16LE(2, 32)
  data.writeUInt16LE(16, 34)
  data.write('data', 36)
  data.writeUInt32LE(data.length - 44, 40)
  return data
}

async function backend(page: Page, failFirst = false) {
  const submitted: string[] = []
  const saved: unknown[] = []
  await page.route('**/api/**', async route => {
    const request = route.request()
    const { pathname } = new URL(request.url())
    if (pathname === '/api/practice-scores') return route.fulfill({ json: [{ id: scoreId, title: '연습 악보' }] })
    if (pathname === '/api/practice-log' && request.method() === 'POST') {
      saved.push(request.postDataJSON())
      return route.fulfill({ status: 201, json: { id: recordId } })
    }
    if (pathname === '/api/practice-log') return route.fulfill({
      json: [{ id: recordId, title: '지난 녹음', kind: 'analysis', report }],
    })
    if (pathname === '/api/practice-recordings/' + recordId) return route.fulfill({
      json: { name: '지난 녹음.wav', settings: { title: '지난 녹음', target: 100, beats_per_bar: 4 } },
    })
    if (pathname === '/api/practice-recordings/' + recordId + '/audio') return route.fulfill({ contentType: 'audio/wav', body: wav() })
    if (pathname === '/api/beat-check') {
      const body = request.postDataBuffer()!.toString('latin1')
      submitted.push(body)
      if (failFirst && submitted.length === 1) return route.fulfill({ status: 429 })
      const recording = /name="recording_id"\r\n\r\n([a-f0-9]{32})/.exec(body)?.[1]
      return route.fulfill({ status: 202, json: { status_url: '/api/beat-check/' + runId, recording_id: recording } })
    }
    if (pathname === '/api/beat-check/' + runId) return route.fulfill({ json: { status: 'done', result: report } })
    return route.fulfill({ status: 404 })
  })
  return { submitted, saved }
}

async function requireAudio(page: Page) {
  test.skip(await page.evaluate(() => typeof AudioContext === 'undefined' || typeof AudioWorkletNode === 'undefined'), '이 엔진에 웹 오디오 입력 기능이 없음')
}

test('320px에서 점검 파일을 다시 보내고 결과를 기록한다', async ({ page }) => {
  const { submitted, saved } = await backend(page, true)
  await page.setViewportSize({ width: 320, height: 740 })
  await page.goto('#/tempo?source=file')
  await expect(page.getByRole('button', { name: '녹음 파일로 점검' })).toBeFocused()
  await page.getByLabel('분석에 맞춰 볼 악보').selectOption(scoreId)
  await page.locator('input[type="file"]').setInputFiles({ name: '연습.wav', mimeType: 'audio/wav', buffer: wav() })
  await expect(page.getByRole('alert')).toContainText('잠시 뒤 다시 분석')
  await expect(page.getByRole('link', { name: '녹음 내려받기' })).toHaveAttribute('href', /^blob:/)
  const discard = page.waitForEvent('dialog').then(async dialog => {
    expect(dialog.message()).toContain('녹음이 사라져요')
    await dialog.dismiss()
  })
  await page.getByRole('button', { name: '새 점검 시작' }).click()
  await discard
  await expect(page.getByRole('link', { name: '녹음 내려받기' })).toHaveAttribute('href', /^blob:/)
  await page.getByRole('button', { name: '같은 녹음 다시 분석' }).click()
  await expect(page.getByRole('heading', { name: '박자 점검 결과' })).toBeVisible()
  await expect(page.getByRole('link', { name: '기록 보기' })).toBeVisible()
  expect(submitted).toHaveLength(2)
  expect(submitted[1]).toContain(`name="score_id"\r\n\r\n${scoreId}`)
  expect(saved).toMatchObject([{ kind: 'analysis', bpm_average: 99.8, title: '연습 악보' }])
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320)
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([])
})

test('PC 기록 주소에서 이전 박자 분석을 다시 연다', async ({ page }) => {
  await backend(page)
  await page.goto(`#/tempo?log=${recordId}`)
  await expect(page.getByRole('heading', { name: '박자 점검 결과' })).toBeVisible()
  await expect(page.getByRole('img', { name: '분석한 전체 BPM 흐름과 기준 2% 범위' })).toBeVisible()
  await expect(page.getByText('94%', { exact: false })).toBeVisible()
  await expect(page.getByRole('link', { name: '녹음 내려받기' })).toHaveCount(0)
})

test('PC에 보관한 녹음은 다시 올리지 않고 점검한다', async ({ page }) => {
  const { submitted } = await backend(page)
  await page.goto(`#/tempo?record=${recordId}`)
  await page.getByRole('button', { name: '보관한 녹음 분석' }).click()
  await expect(page.getByRole('heading', { name: '박자 점검 결과' })).toBeVisible()
  expect(submitted[0]).toContain(`name="recording_id"\r\n\r\n${recordId}`)
  expect(submitted[0]).not.toContain('name="file"')
})

test('가상 마이크로 실시간 BPM을 표시하고 마이크를 종료한다', async ({ page }) => {
  const { submitted } = await backend(page)
  await page.goto('#/tempo?source=file')
  await page.evaluate(() => { location.hash = '#/tempo' })
  await expect(page).toHaveURL(/#\/tempo$/)
  await requireAudio(page)
  const begin = page.getByRole('button', { name: '마이크로 시작' })
  await begin.evaluate(button => {
    let ready: Promise<AudioContext>
    button.addEventListener('click', () => {
      const input = new AudioContext({ sampleRate: 44100 })
      ready = input.resume().then(() => input)
    }, { capture: true, once: true })
    const getUserMedia = async () => {
      const audio = await ready
      const output = audio.createMediaStreamDestination()
      const buffer = audio.createBuffer(1, audio.sampleRate * 12, audio.sampleRate)
      const data = buffer.getChannelData(0)
      for (let beat = 0.35; beat < 11.4; beat += 0.6) {
        const start = Math.round(beat * audio.sampleRate)
        for (let i = 0; i < audio.sampleRate * 0.07; i++) {
          data[start + i] = Math.sin(2 * Math.PI * 103 * i / audio.sampleRate) * Math.exp(-i / 600) * 0.75
        }
      }
      const source = audio.createBufferSource()
      source.buffer = buffer
      source.connect(output)
      source.start()
      Object.assign(window, { tempoTestTrack: output.stream.getAudioTracks()[0] })
      return output.stream
    }
    Object.defineProperty(navigator, 'mediaDevices', { value: { getUserMedia, enumerateDevices: async () => [] } })
  })
  await begin.click()
  await expect(page.getByRole('navigation', { name: '주 메뉴' })).toBeHidden()
  await expect(page.getByRole('img', { name: '최근 30초 BPM 흐름' })).toBeVisible()
  await expect(page.locator('.tempo-live-number strong')).toHaveText(/^(9[7-9]|10[0-3])$/, { timeout: 12000 })
  const discard = page.waitForEvent('dialog', { timeout: 5000 }).then(async dialog => {
    expect(dialog.message()).toContain('녹음이 사라져요')
    await dialog.dismiss()
  })
  await page.evaluate(() => history.back())
  await discard
  await expect(page).toHaveURL(/#\/tempo$/)
  await expect(page.getByRole('button', { name: '끝내고 결과 보기' })).toBeInViewport()
  await page.getByRole('button', { name: '끝내고 결과 보기' }).click()
  await expect(page.getByRole('heading', { name: '박자 점검 결과' })).toBeVisible()
  expect(submitted).toHaveLength(1)
  expect(await page.evaluate(() => (window as Window & { tempoTestTrack?: MediaStreamTrack }).tempoTestTrack?.readyState)).toBe('ended')
})

test('마이크 권한 거절 뒤 파일 분석으로 이어간다', async ({ page }) => {
  await backend(page)
  await page.addInitScript(() => {
    if (!navigator.mediaDevices) return
    Object.defineProperty(navigator.mediaDevices, 'getUserMedia', { value: () => Promise.reject(new DOMException('Denied', 'NotAllowedError')) })
  })
  await page.goto('#/tempo')
  await requireAudio(page)
  await page.getByRole('button', { name: '마이크로 시작' }).click()
  await expect(page.getByRole('alert')).toContainText('마이크 권한')
  await page.locator('input[type="file"]').setInputFiles({ name: '연습.wav', mimeType: 'audio/wav', buffer: wav() })
  await expect(page.getByRole('heading', { name: '박자 점검 결과' })).toBeVisible()
})
