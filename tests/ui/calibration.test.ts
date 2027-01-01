import { afterEach, expect, test, vi } from 'vitest'
import { resumeAudio } from '../../src/audio/audio-session'
import { calibrate, configure, getSelectedMicrophone, resetCalibration, setSelectedMicrophone } from '../../src/audio/calibration'
import { loadProfile, profileKey, removeProfile, saveProfile } from '../../src/data/calibration'
import { levelProfile, loopbackLatency, manualLatency } from '../../src/domain/calibration'

test('오디오 출력 장치가 응답하지 않으면 시작 대기를 끝낸다', async () => {
  vi.useFakeTimers()
  try {
    const context = { resume: () => new Promise<void>(() => undefined) } as AudioContext
    const result = expect(resumeAudio(context)).rejects.toThrow('출력 장치')
    await vi.advanceTimersByTimeAsync(8000)
    await result
  } finally {
    vi.useRealTimers()
  }
})

const old = (await import('../../frontend/calibration.mjs' as string)) as {
  levelProfile: typeof levelProfile
  loopbackLatency: typeof loopbackLatency
  manualLatency: typeof manualLatency
  profileKey: typeof profileKey
  loadProfile: (storage: Storage, key: string) => ReturnType<typeof loadProfile>
  saveProfile: (storage: Storage, key: string, profile: Parameters<typeof saveProfile>[1]) => void
}

afterEach(() => vi.unstubAllGlobals())

const times = Array.from({ length: 8 }, (_, index) => .5 + index * .75)

test.each([[44100, 25], [44100, 60], [48000, 25], [48000, 60]] as const)('%iHz / %ims 자동·수동 지연은 기존 보정과 같다', (sampleRate, delayMs) => {
  const pcm = new Float32Array(sampleRate * 7)
  let state = 817
  for (let i = 0; i < pcm.length; i++) {
    state = (1664525 * state + 1013904223) >>> 0
    pcm[i] = (state / 4294967296 - .5) * .006
  }
  for (const time of times) {
    const at = Math.round((time + delayMs / 1000) * sampleRate)
    for (let i = 0; i < .012 * sampleRate; i++) {
      const carrier = Math.sin(2 * Math.PI * 2400 * i / sampleRate)
      pcm[at + i] = pcm[at + i]! + .035 * carrier * Math.exp(Math.log(.0001 / .035) * i / (.012 * sampleRate))
      const reflection = at + Math.round(.045 * sampleRate) + i
      pcm[reflection] = pcm[reflection]! + .008 * carrier * Math.exp(-500 * i / sampleRate)
    }
  }
  const taps = times.map((time, index) => time + delayMs / 1000 + [-.004, .002, -.001, .003, -.003, .001, .004, -.002][index]!)
  const loopback = loopbackLatency(pcm, sampleRate, times)
  const manual = manualLatency(times, taps)
  expect(loopback).toEqual(old.loopbackLatency(pcm, sampleRate, times))
  expect(manual).toEqual(old.manualLatency(times, taps))
  expect(Math.abs(loopback.latencyMs - delayMs)).toBeLessThanOrEqual(3)
  expect(Math.abs(manual.latencyMs - delayMs)).toBeLessThanOrEqual(3)
})

test('킥·스네어·하이햇의 소리 크기와 잡음 측정값은 기존 보정과 같다', () => {
  const sampleRate = 44100
  const pcm = new Float32Array(sampleRate * 11)
  const sections = [2, 5, 8].map(start => ({ start, end: start + 3 }))
  for (const [band, frequency] of [80, 900, 6500].entries()) {
    for (let hit = 0; hit < 3; hit++) {
      const at = Math.round((sections[band]!.start + .5 + hit * .65) * sampleRate)
      for (let i = 0; i < .12 * sampleRate; i++) {
        pcm[at + i] = Math.sin(2 * Math.PI * frequency * i / sampleRate) * .4 * Math.exp(-i / sampleRate * 40)
      }
    }
  }
  const levels = levelProfile(pcm, sampleRate, sections)
  expect(levels).toEqual(old.levelProfile(pcm, sampleRate, sections))
  expect(levels.counts).toEqual([3, 3, 3])
})

test('타격, 스피커 클릭, 소리가 누락되면 각 보정을 실패 처리한다', () => {
  const silence = new Float32Array(44100 * 7)
  expect(() => manualLatency(times, times.slice(0, 2))).toThrow(/8번 중 2번/)
  expect(() => loopbackLatency(silence, 44100, times)).toThrow(/스피커 클릭을 찾지 못했어요/)
  expect(() => levelProfile(silence, 44100, [2, 5, 8].map(start => ({ start, end: start + 3 })))).toThrow(/두 번 이상/)
})

function memoryStorage(): Storage {
  const data = new Map<string, string>()
  return {
    get length() { return data.size },
    getItem: key => data.get(key) ?? null,
    setItem: (key, value) => { data.set(key, value) },
    clear: () => data.clear(),
    removeItem: key => { data.delete(key) },
    key: index => [...data.keys()][index] ?? null,
  }
}

test('기존 키와 JSON 형식으로 마이크별 보정을 읽고 저장하고 지운다', async () => {
  const storage = memoryStorage()
  vi.stubGlobal('localStorage', storage)
  const input = { deviceId: 'mic-a', groupId: 'a' }
  const output = { kind: 'audiooutput', deviceId: 'default', groupId: 'out', label: '스피커' }
  const key = profileKey(input, output, 44100)
  const other = profileKey(input, output, 48000)
  expect(key).toBe(old.profileKey(input, output, 44100))
  old.saveProfile(storage, key, { latencyMs: 25 })
  expect(loadProfile(key).latencyMs).toBe(25)
  expect(loadProfile(other)).toEqual({ latencyMs: 0 })

  const levels = { minimumFluxByBand: [.1, .2, .3], noiseRms: .003, groupRms: [.02, .03, .04], counts: [3, 3, 3] }
  const saved = saveProfile(key, { ...loadProfile(key), levels })
  expect(old.loadProfile(storage, key)).toEqual(saved)
  saveProfile(other, { latencyMs: 60 })

  storage.setItem('drumscribe.microphone-choice.v1', 'old-mic')
  expect(getSelectedMicrophone()).toBe('old-mic')
  setSelectedMicrophone('mic-a')
  expect(storage.getItem('drumscribe.microphone-choice.v1')).toBe('mic-a')

  vi.stubGlobal('navigator', { mediaDevices: { enumerateDevices: async () => [output] } })
  const postMessage = vi.fn()
  const node = { port: { postMessage } } as unknown as AudioWorkletNode
  const stream = { getAudioTracks: () => [{ getSettings: () => input }] } as unknown as MediaStream
  const context = { sampleRate: 44100 } as AudioContext
  await expect(configure(node, stream, context)).resolves.toEqual(saved)
  expect(postMessage).toHaveBeenCalledWith({ type: 'configure', latencySeconds: .025, parameters: { minimumFluxByBand: [.1, .2, .3] } })
  removeProfile(key)
  expect(old.loadProfile(storage, key)).toEqual({ latencyMs: 0 })
  expect(loadProfile(other).latencyMs).toBe(60)
})

test.each(['보정', '초기화'] as const)('권한 요청 중 %s 취소 시 세션을 복구하고 늦게 도착한 트랙을 정지한다', async action => {
  let allow!: (stream: MediaStream) => void
  const permission = new Promise<MediaStream>(resolve => { allow = resolve })
  let requestStarted!: () => void
  const requested = new Promise<void>(resolve => { requestStarted = resolve })
  const audioSession = { type: 'playback' }
  vi.stubGlobal('localStorage', memoryStorage())
  vi.stubGlobal('navigator', {
    audioSession,
    mediaDevices: { getUserMedia: () => { requestStarted(); return permission } },
  })
  const close = vi.fn(async () => undefined)
  vi.stubGlobal('AudioContext', class {
    resume = async () => undefined
    close = close
  })
  const controller = new AbortController()
  const status = vi.fn()
  const result = action === '보정' ? calibrate('auto', controller.signal, status) : resetCalibration(controller.signal)
  await requested
  expect(audioSession.type).toBe('play-and-record')
  controller.abort()
  await expect(result).rejects.toThrow('보정을 취소했어요.')
  expect(close).toHaveBeenCalledTimes(action === '보정' ? 1 : 0)
  expect(audioSession.type).toBe('playback')
  const stop = vi.fn()
  allow({ getTracks: () => [{ stop }] } as unknown as MediaStream)
  await permission
  expect(stop).toHaveBeenCalledOnce()
  expect(status).toHaveBeenCalledTimes(action === '보정' ? 1 : 0)
})
