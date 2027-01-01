import { expect, test, vi } from 'vitest'
import {
  family, LIVE_PARAMETERS, LiveFollower, LocalFollower, OnsetDetector, SingleFluxDetector, toleranceMs,
  type DrumFamily, type Onset,
} from '../../src/domain/live-engine'

import type { LiveWorkletCommand, LiveWorkletMessage } from '../../src/audio/live-worklet'

const old = await import('../../frontend/live-engine.mjs' as string) as typeof import('../../src/domain/live-engine')

test('타격 종류와 허용 오차가 기존 엔진과 같다', () => {
  expect(LIVE_PARAMETERS).toEqual(old.LIVE_PARAMETERS)
  for (const tickSeconds of [15 / 260, 15 / 120, 15 / 80, 15 / 20]) {
    expect(toleranceMs(tickSeconds)).toBe(old.toleranceMs(tickSeconds))
  }
  for (const instrument of ['pedal_hat', 'open_hat', 'crash', 'ride_bell', 'china', 'splash', 'floor_tom', 'stick', 'kick']) {
    expect(family(instrument)).toBe(old.family(instrument))
  }
})

function strike(pcm: Float32Array, sampleRate: number, time: number, frequency: number, amplitude: number, decay: number) {
  const start = Math.round(time * sampleRate)
  for (let i = 0; i < decay * 5; i++) {
    pcm[start + i]! += amplitude * Math.sin(2 * Math.PI * frequency * i / sampleRate) * Math.exp(-i / decay)
  }
}

test.each([44100, 48000])('%i Hz 입력의 검출 시간과 대역이 기존 엔진과 같다', (sampleRate) => {
  const pcm = new Float32Array(sampleRate * 2)
  strike(pcm, sampleRate, 0.2, 2400, 0.035, 125)
  strike(pcm, sampleRate, 0.6, 70, 0.8, 700)
  strike(pcm, sampleRate, 0.6, 2400, 0.035, 125)
  strike(pcm, sampleRate, 1.0, 760, 0.6, 520)
  strike(pcm, sampleRate, 1.4, 6200, 0.55, 460)
  pcm[10] = NaN
  pcm[20] = Infinity

  for (const [Current, Legacy] of [[OnsetDetector, old.OnsetDetector], [SingleFluxDetector, old.SingleFluxDetector]] as const) {
    const parameters = { minimumFluxByBand: [0.025, 0.03, 0.02] }
    const current = new Current(sampleRate, parameters)
    const legacy = new Legacy(sampleRate, parameters)
    for (const click of [0.2, 0.6]) {
      current.excludeClick(click)
      legacy.excludeClick(click)
    }
    const events: Onset[] = []
    for (let i = 0; i < pcm.length; i += 128) {
      const chunk = pcm.subarray(i, i + 128)
      const actual = current.process(chunk)
      expect(actual).toEqual(legacy.process(chunk))
      events.push(...actual)
    }
    expect(events.length).toBeGreaterThan(0)
    expect(events.some((event) => event.time > 0.55 && event.time < 0.65 && event.family === 'kick')).toBe(true)
    expect(events.some((event) => event.time > 0.15 && event.time < 0.25)).toBe(false)
  }
})

const score = Array.from({ length: 56 }, (_, index) => ({
  grid_tick: index * 2,
  instrument: ['kick', 'snare', 'closed_hat', 'floor_tom'][index % 4]!,
  subtick: index % 7 === 0 ? 1 : 0,
})).flatMap((hit, index) => index % 7 === 0 ? [hit, { ...hit, instrument: 'crash' }] : [hit])

test.each(['local', 'hmm', 'dtw'])('%s 추적의 판정과 상태가 기존 엔진과 같다', (method) => {
  const options = { method, startMeasure: 2, barTicks: 12, startTime: 1.5 }
  const current = method === 'local' ? new LocalFollower(score, 120, options) : new LiveFollower(score, 120, options)
  const legacy = method === 'local' ? new old.LocalFollower(score, 120, options) : new old.LiveFollower(score, 120, options)

  const compareHit = (onset: Onset) => {
    expect(current.hit(onset)).toEqual(legacy.hit(onset))
    expect(current.snapshot(onset.time)).toEqual(legacy.snapshot(onset.time))
  }
  const compareAdvance = (now: number) => {
    expect(current.advance(now)).toEqual(legacy.advance(now))
    expect(current.snapshot(now)).toEqual(legacy.snapshot(now))
  }

  for (const [index, hit] of score.entries()) {
    if (hit.grid_tick < 12 || index === 12 || index === 20 || (index > 28 && index < 50)) continue
    const nominal = hit.grid_tick + (hit.subtick || 0) / 2
    const time = 1.5 + (nominal - 12) * (index > 50 ? 0.126 : 0.125) + (index % 3 - 1) * 0.034
    const band: DrumFamily = family(hit.instrument)
    if (index === 50) compareAdvance(time - 0.1)
    compareHit({ time, family: band, bands: [band], detectedAt: time + 0.03 })
    if (index % 4 === 0) compareHit({ time: time + 0.009, family: 'cymbal' })
  }
  compareAdvance(20)
  expect(current.notes).toEqual(legacy.notes)
  expect(current.notes.some((note) => note.status === 'missed')).toBe(true)
  expect(current.notes.some((note) => note.status !== 'missed')).toBe(true)
  expect(current.resyncs).toEqual(legacy.resyncs)
})


test('???? ?? ??, ?? ???? ?? ???? ??? ??', async () => {
  const sampleRate = 48000

  class WorkletProcessor {
    readonly received: LiveWorkletMessage[] = []
    readonly port: { onmessage: (message: { data: LiveWorkletCommand }) => void; postMessage: (message: LiveWorkletMessage) => void } = {
      onmessage: () => undefined,
      postMessage: (message: LiveWorkletMessage) => this.received.push(message),
    }
  }
  type Worklet = WorkletProcessor & { process(inputs: Float32Array[][]): boolean }
  const processors: (new () => Worklet)[] = []
  vi.stubGlobal('AudioWorkletProcessor', WorkletProcessor)
  vi.stubGlobal('registerProcessor', (name: string, processor: new () => Worklet) => {
    expect(name).toBe('drum-onsets')
    processors.push(processor)
  })
  vi.stubGlobal('sampleRate', sampleRate)
  vi.stubGlobal('currentTime', 4)

  try {
    await import('../../src/audio/live-worklet')
    await import('../../frontend/live-worklet.mjs' as string)
    expect(processors).toHaveLength(2)
    const worklets = processors.map((Processor) => new Processor())

    const left = new Float32Array(sampleRate * 0.8)
    const right = new Float32Array(left.length)
    strike(left, sampleRate, 0.2, 70, 0.8, 700)
    strike(right, sampleRate, 0.4, 6100, 0.6, 300)
    for (const worklet of worklets) {
      worklet.port.onmessage({ data: { type: 'configure', latencySeconds: 0.06, parameters: { minimumFluxByBand: [0.02, 0.03, 0.02] } } })
      worklet.port.onmessage({ data: { type: 'click', time: 4.65 } })
      expect(worklet.process([])).toBe(true)
    }
    for (let i = 0; i < left.length; i += 128) {
      vi.stubGlobal('currentTime', 4.1 + i / sampleRate)
      const input = [[left.subarray(i, i + 128), right.subarray(i, i + 128)]]
      for (const worklet of worklets) expect(worklet.process(input)).toBe(true)
    }
    const [current, legacy] = worklets
    expect(current!.received).toEqual(legacy!.received)
    expect(current!.received[0]).toEqual({ type: 'epoch', time: 4 })
    const event = current!.received.find((message) => message.type === 'onsets')?.events[0]
    expect(event?.rawTime).toBeGreaterThan(4.25)
    expect(event?.time).toBeCloseTo(event!.rawTime - 0.06, 12)
    for (const worklet of worklets) {
      worklet.port.onmessage({ data: { type: 'stop' } })
      expect(worklet.process([])).toBe(false)
    }
  } finally {
    vi.unstubAllGlobals()
  }
})
