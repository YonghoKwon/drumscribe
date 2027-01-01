import { stat } from 'node:fs/promises'
import { test, expect, type Page } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'

const job = '1'.repeat(32)
const previous = '2'.repeat(32)
const second = '3'.repeat(32)
async function server(page: Page) {
  const uploads: string[] = []
  await page.route('**/api/**', async route => {
    const url = new URL(route.request().url())
    if (url.pathname === '/api/practice-scores') return route.fulfill({ json: [{ id: second, title: '다른 악보' }, { id: job, title: '연습 악보' }] })
    if (url.pathname === '/api/practice-log') return route.fulfill({ json: [{ kind: 'practice', job_id: job, practice_id: previous, last_bpm: 90 }] })
    if (url.pathname.endsWith('/' + previous)) return route.fulfill({ json: { result: { score_revision: 2, report: {
      cards: [{ practice_range: { start_bar: 2, end_bar: 3 }, reason: '2마디에서 빨랐어요.' }],
    } } } })
    if (url.pathname.endsWith('/events.json')) return route.fulfill({ json: {
      notation: { bpm: 120, measure_count: 4 }, events: Array.from({ length: 16 }, (_, i) => ({ instrument: 'kick', grid_tick: 4 * i })),
    } })
    if (url.pathname.endsWith('/practice')) {
      const data = route.request().postDataBuffer()!.toString('latin1')
      uploads.push(data)
      return route.fulfill({ status: 202, json: { id: /name="request_id"\r\n\r\n(\w+)/.exec(data)?.[1] } })
    }
    return route.fulfill({ json: { revision: 2 } })
  })
  await page.goto('#/practice')
  await expect(page.getByText('2마디에서 빨랐어요.')).toBeVisible()
  return uploads
}

async function requireAudioInput(page: Page) {
  test.skip(await page.evaluate(() => typeof AudioContext === 'undefined' || typeof MediaRecorder === 'undefined' || typeof AudioWorkletNode === 'undefined'), '이 엔진에 웹 오디오 입력 기능이 없음')
}

async function microphone(page: Page) {
  await page.addInitScript(() => {
    if (!navigator.mediaDevices) return
    Object.defineProperty(navigator.mediaDevices, 'getUserMedia', { value: async () => {
      const audio = new AudioContext({ sampleRate: 44100 })
      const output = audio.createMediaStreamDestination()
      const signal = audio.createOscillator()
      signal.connect(output)
      signal.start()
      await audio.resume()
      Object.assign(window, { testStream: output.stream })
      return output.stream
    } })
  })
}

test('지난 구간을 불러오고 다른 악보도 선택해 재생한다', async ({ page }) => {
  const uploads = await server(page)
  await expect(page.locator('.part-line')).toContainText('2–3마디 · 90 BPM')
  await page.locator('#score-choice').selectOption(second)
  await expect(page.locator('.part-line')).toContainText('1–4마디 · 120 BPM')
  await page.getByRole('button', { name: '악보 듣기' }).click()
  if (await page.evaluate(() => typeof AudioContext === 'undefined')) {
    await expect(page.getByRole('status')).toContainText('웹 오디오')
    return
  }
  await expect(page.locator('[data-cue="listen"]')).toBeVisible()
  await expect(page.locator('.sheet')).toBeInViewport({ ratio: 1 })
  await expect(page.locator('.kit')).toBeInViewport({ ratio: 1 })
  await expect(page.locator('.stage-end button')).toBeInViewport({ ratio: 1 })
  expect(await page.locator('.stage-status h1').evaluate(e => parseFloat(getComputedStyle(e).fontSize))).toBeGreaterThanOrEqual(30)
  expect(await page.locator('.readout strong').evaluate(e => parseFloat(getComputedStyle(e).fontSize))).toBeGreaterThanOrEqual(64)
  await page.getByRole('button', { name: '끝내기' }).click()
  expect(uploads).toHaveLength(0)
})

test('마이크 거절 후 파일로 점검하고 명시적으로 보낼 때만 업로드한다', async ({ page }) => {
  await page.addInitScript(() => {
    if (!navigator.mediaDevices) return
    Object.defineProperty(navigator.mediaDevices, 'getUserMedia', { value: () => Promise.reject(new DOMException('blocked', 'NotAllowedError')) })
  })
  const uploads = await server(page)
  await requireAudioInput(page)
  await page.getByRole('button', { name: '마이크로 시작' }).click()
  await expect(page.getByRole('status')).toContainText('권한')
  const wav = Buffer.alloc(44 + 3 * 44100 * 2)
  wav.write('RIFF')
  wav.writeUInt32LE(wav.length - 8, 4)
  wav.write('WAVEfmt ', 8)
  wav.writeUInt32LE(16, 16)
  wav.writeUInt16LE(1, 20)
  wav.writeUInt16LE(1, 22)
  wav.writeUInt32LE(44100, 24)
  wav.writeUInt32LE(88200, 28)
  wav.writeUInt16LE(2, 32)
  wav.writeUInt16LE(16, 34)
  wav.write('data', 36)
  wav.writeUInt32LE(wav.length - 44, 40)
  await page.locator('input[type=file]').setInputFiles({ name: 'quiet.wav', mimeType: 'audio/wav', buffer: wav })
  await expect(page.getByText('소리를 기다려요')).toBeVisible()
  await page.getByRole('button', { name: '끝내기' }).click()
  expect(uploads).toHaveLength(0)
  await page.getByRole('button', { name: 'PC로 보내 정밀 점검' }).click()
  await expect(page.getByRole('link', { name: '점검 결과 열기' })).toHaveAttribute('href', new RegExp('^#/records/' + job + '/[0-9a-f]{32}$'))
  expect(uploads).toHaveLength(1)
  expect(uploads[0]).toContain('name="start_bar"\r\n\r\n2')
  expect(uploads[0]).toContain('name="revision"\r\n\r\n2')
  await page.getByRole('link', { name: '기록', exact: true }).click()
  await page.getByRole('link', { name: '연습', exact: true }).click()
  await expect(page.getByRole('link', { name: '점검 결과 열기' })).toBeVisible()
  expect(uploads).toHaveLength(1)
})

test('가상 마이크가 끊겨도 녹음을 저장할 수 있고 트랙이 닫힌다', async ({ page }) => {
  await microphone(page)
  const uploads = await server(page)
  await requireAudioInput(page)
  await page.getByRole('button', { name: '마이크로 시작' }).click()
  await expect(page.getByText('준비', { exact: true })).toBeVisible()
  await expect(page.locator('.stage-status')).not.toHaveAttribute('data-cue', 'ready')
  await page.evaluate(() => {
    const track = (window as unknown as { testStream: MediaStream }).testStream.getAudioTracks()[0]!
    track.dispatchEvent(new Event('ended'))
  })
  await expect(page.getByRole('status')).toContainText('끊겼어요')
  const link = page.getByRole('link', { name: '녹음 저장' })
  await expect(link).toHaveAttribute('href', /^blob:/)
  expect(await page.evaluate(() => (window as unknown as { testStream: MediaStream }).testStream.active)).toBe(false)
  const download = page.waitForEvent('download')
  await link.click()
  expect((await stat(await (await download).path())).size).toBeGreaterThan(0)
  expect(uploads).toHaveLength(0)
  await page.getByRole('link', { name: '기록', exact: true }).click()
  await page.getByRole('link', { name: '연습', exact: true }).click()
  await expect(link).toHaveAttribute('href', /^blob:/)
})

test('보정 도중 취소하고 다시 시작할 수 있다', async ({ page }) => {
  await microphone(page)
  await server(page)
  await requireAudioInput(page)
  await page.getByText('소리와 마이크 설정').click()
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([])
  await page.getByRole('button', { name: '자동 지연 보정' }).click()
  await expect(page.getByRole('status')).toContainText('스피커 클릭')
  await page.getByRole('button', { name: '보정 취소' }).click()
  await expect(page.getByRole('status')).toContainText('취소')
  await expect(page.getByRole('button', { name: '마이크로 시작' })).toBeEnabled()
  expect(await page.evaluate(() => (window as unknown as { testStream: MediaStream }).testStream.active)).toBe(false)
})

test('들은 소리가 없으면 구간이 끝나도 직접 끝낼 때까지 녹음하고 보내지 않는다', async ({ page }) => {
  await microphone(page)
  const uploads = await server(page)
  await requireAudioInput(page)
  await page.getByText('마디와 빠르기 바꾸기').click()
  await page.getByLabel('끝 마디').fill('2')
  await page.getByLabel('목표 BPM').fill('240')
  await page.getByRole('button', { name: '구간 적용' }).click()
  await page.getByRole('button', { name: '마이크로 시작' }).click()
  await expect(page.getByText('악보 끝')).toBeVisible({ timeout: 12000 })
  await expect(page.getByText(/녹음 중 · 끝내기/)).toBeVisible()
  expect(await page.evaluate(() => (window as unknown as { testStream: MediaStream }).testStream.active)).toBe(true)
  await page.getByRole('button', { name: '끝내기' }).click()
  await expect(page.getByRole('link', { name: '녹음 저장' })).toHaveAttribute('href', /^blob:/)
  expect(uploads).toHaveLength(0)
})

test('연습하는 동안만 화면 꺼짐을 막는다', async ({ page }) => {
  await page.addInitScript(() => {
    const locks = { held: 0, asked: 0 }
    Object.assign(window, { locks })
    Object.defineProperty(navigator, 'wakeLock', { configurable: true, value: { request: async () => {
      locks.held++
      locks.asked++
      return { release: async () => { locks.held-- } }
    } } })
  })
  await microphone(page)
  await server(page)
  await requireAudioInput(page)
  const locks = () => page.evaluate(() => (window as unknown as { locks: { held: number; asked: number } }).locks)
  expect(await locks()).toEqual({ held: 0, asked: 0 })
  await page.getByRole('button', { name: '마이크로 시작' }).click()
  await expect(page.locator('.stage-status')).toHaveAttribute('data-cue', 'ready')
  expect(await locks()).toEqual({ held: 1, asked: 1 })
  await page.getByRole('button', { name: '끝내기' }).click()
  await expect(page.getByRole('link', { name: '녹음 저장' })).toBeVisible()
  expect(await locks()).toEqual({ held: 0, asked: 1 })
})

test('치는 마디와 다음 마디가 함께 보이고 작은 화면에서도 끝내기가 가려지지 않는다', async ({ page }, info) => {
  if (info.project.name.startsWith('iphone')) await page.setViewportSize({ width: 375, height: 553 })
  await server(page)
  await page.locator('#score-choice').selectOption(second)
  test.skip(await page.evaluate(() => typeof AudioContext === 'undefined'), '이 엔진에 웹 오디오 기능이 없음')
  await page.getByRole('button', { name: '악보 듣기' }).click()
  const numbers = page.locator('.sheet .bar-number')
  const current = page.locator('.sheet g:has(> .now-bar) .bar-number')
  for (const bar of [1, 2, 3]) {
    await expect(current).toHaveText(String(bar))
    await expect(numbers.filter({ hasText: String(bar + 1) })).toBeInViewport({ ratio: 1 })
  }
  await expect(page.locator('.sheet')).toBeInViewport({ ratio: 1 })
  await expect(page.locator('.kit')).toBeInViewport({ ratio: 1 })
  await expect(page.locator('.stage-end button')).toBeInViewport({ ratio: 1 })
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([])
})

/** 준비 마디 뒤부터 정한 시간 동안 0.25초마다 드럼처럼 짧은 소리를 낸다. */
async function drummer(page: Page, seconds: number) {
  await page.addInitScript((length) => {
    if (!navigator.mediaDevices) return
    Object.defineProperty(navigator.mediaDevices, 'getUserMedia', { value: async () => {
      const audio = new AudioContext({ sampleRate: 44100 })
      const output = audio.createMediaStreamDestination()
      const noise = audio.createBuffer(1, 4410, 44100)
      noise.getChannelData(0).forEach((_, i, data) => { data[i] = Math.sin(i * i) * Math.exp(-i / 600) * 0.8 })
      await audio.resume()
      for (let at = 0.2; at < length; at += 0.25) {
        const hit = audio.createBufferSource()
        hit.buffer = noise
        hit.connect(output)
        hit.start(audio.currentTime + at)
      }
      return output.stream
    } })
  }, seconds)
}

async function playShortPart(page: Page) {
  await page.getByText('마디와 빠르기 바꾸기').click()
  await page.getByLabel('끝 마디').fill('2')
  await page.getByLabel('목표 BPM').fill('240')
  await page.getByRole('button', { name: '구간 적용' }).click()
  await page.getByRole('button', { name: '마이크로 시작' }).click()
}

test('다 치고 멈추면 저절로 끝나고 점검 결과가 열린다', async ({ page }) => {
  await drummer(page, 5)
  const uploads = await server(page)
  await requireAudioInput(page)
  await playShortPart(page)
  await expect(page.getByText('연주를 멈추면 저절로 끝나요')).toBeVisible({ timeout: 12000 })
  expect(uploads).toHaveLength(0)
  await expect(page).toHaveURL(new RegExp('#/records/' + job + '/[0-9a-f]{32}$'), { timeout: 15000 })
  expect(uploads).toHaveLength(1)
  await page.getByRole('link', { name: '연습', exact: true }).click()
  await expect(page.getByRole('link', { name: '녹음 저장' })).toHaveAttribute('href', /^blob:/)
  await expect(page.getByRole('link', { name: '점검 결과 열기' })).toBeVisible()
})

test('자동 점검을 끄면 녹음만 남긴다', async ({ page }) => {
  await drummer(page, 4)
  const uploads = await server(page)
  await requireAudioInput(page)
  await page.getByText('소리와 마이크 설정').click()
  await page.getByLabel('끝나면 바로 정밀 점검').uncheck()
  await playShortPart(page)
  await expect(page.getByRole('button', { name: 'PC로 보내 정밀 점검' })).toBeVisible({ timeout: 20000 })
  expect(uploads).toHaveLength(0)
})

test('보내지 못하면 녹음을 남기고 다시 보낼 수 있다', async ({ page }) => {
  await drummer(page, 4)
  await server(page)
  await requireAudioInput(page)
  await page.route('**/api/jobs/*/practice', route => route.abort())
  await playShortPart(page)
  await expect(page.getByRole('alert')).toContainText('다시 보내 주세요', { timeout: 20000 })
  await expect(page.getByRole('link', { name: '녹음 저장' })).toHaveAttribute('href', /^blob:/)
  await expect(page.getByRole('button', { name: 'PC로 보내 정밀 점검' })).toBeEnabled()
})

test('보내는 동안 다른 연습을 시작했으면 결과 화면으로 끌고 가지 않는다', async ({ page }) => {
  await drummer(page, 4)
  await server(page)
  await requireAudioInput(page)
  let release = () => {}
  const held = new Promise<void>(resolve => { release = resolve })
  await page.route('**/api/jobs/*/practice', async route => { await held; await route.fallback() })
  await playShortPart(page)
  await expect(page.getByRole('button', { name: '접수 중' })).toBeVisible({ timeout: 20000 })
  await page.getByRole('button', { name: '악보 듣기' }).click()
  await page.getByRole('button', { name: '끝내기' }).click()
  release()
  await expect(page.getByRole('link', { name: '점검 결과 열기' })).toBeVisible()
  await expect(page).toHaveURL(/#\/practice$/)
})
