import { LIVE_PARAMETERS, OnsetDetector } from './live-engine'

const mean = (values: readonly number[]) => values.reduce((sum, value) => sum + value, 0) / values.length

function median(values: readonly number[]): number {
  if (!values.length) return 0
  const sorted = [...values].sort((a, b) => a - b)
  const middle = sorted.length >> 1
  return sorted.length % 2 ? sorted[middle]! : (sorted[middle - 1]! + sorted[middle]!) / 2
}

type LatencyMeasurement = {
  latencyMs: number
  spreadMs: number
  offsets: number[]
  method: 'manual-eight' | 'speaker-loopback-eight'
}

export type CalibrationSection = { start: number; end: number }
export type LevelProfile = { minimumFluxByBand: number[]; noiseRms: number; groupRms: number[]; counts: number[] }

export function manualLatency(expected: readonly number[], observed: readonly number[]): LatencyMeasurement {
  const used = new Set<number>()
  const offsets: number[] = []
  for (const time of expected) {
    let best = -1
    for (const [index, observedTime] of observed.entries()) {
      const delta = Math.abs(observedTime - time)
      if (!used.has(index) && delta <= .25 && (best < 0 || delta < Math.abs(observed[best]! - time))) best = index
    }
    if (best >= 0) {
      used.add(best)
      offsets.push((observed[best]! - time) * 1000)
    }
  }
  if (offsets.length !== 8) throw new Error(`8번 중 ${offsets.length}번을 찾았어요. 헤드폰을 쓰고 8번 모두 친 뒤 다시 해 주세요.`)
  const latencyMs = mean(offsets)
  const spreadMs = Math.sqrt(mean(offsets.map(offset => (offset - latencyMs) ** 2)))
  if (spreadMs > 35 || latencyMs < 0 || latencyMs > 250) throw new Error('타격이 고르지 않거나 클릭이 섞였어요. 헤드폰을 쓰고 다시 해 주세요.')
  return { latencyMs, spreadMs, offsets, method: 'manual-eight' }
}

export function loopbackLatency(pcm: Float32Array, sampleRate: number, expected: readonly number[]): LatencyMeasurement {
  const length = Math.round(.012 * sampleRate)
  const decay = Math.log(.0001 / .035) / .012
  const cosine = Float64Array.from({ length }, (_, i) => Math.cos(2 * Math.PI * 2400 * i / sampleRate) * Math.exp(decay * i / sampleRate))
  const sine = Float64Array.from({ length }, (_, i) => Math.sin(2 * Math.PI * 2400 * i / sampleRate) * Math.exp(decay * i / sampleRate))
  const amplitude = (sample: number) => {
    let real = 0
    let imaginary = 0
    for (let i = 0; i < length; i++) {
      const value = pcm[sample + i] || 0
      real += value * cosine[i]!
      imaginary += value * sine[i]!
    }
    return Math.hypot(real, imaginary)
  }

  const offsets: number[] = []
  for (const time of expected) {
    const first = Math.max(0, Math.round(time * sampleRate))
    const last = Math.min(pcm.length - length, Math.round((time + .5) * sampleRate))
    const step = Math.max(1, Math.round(sampleRate * .001))
    let at = first
    let best = -1
    for (let i = first; i <= last; i += step) {
      const value = amplitude(i)
      if (value > best) {
        best = value
        at = i
      }
    }
    const coarse = at
    for (let i = Math.max(first, coarse - step); i <= Math.min(last, coarse + step); i++) {
      const value = amplitude(i)
      if (value > best) {
        best = value
        at = i
      }
    }
    const background: number[] = []
    for (let i = Math.max(0, first - Math.round(.25 * sampleRate)); i < first - length; i += step * 5) background.push(amplitude(i))
    if (best <= Math.max(1e-5, median(background) * 6)) throw new Error('스피커 클릭을 찾지 못했어요. 스피커와 마이크를 확인하고 다시 해 주세요.')
    offsets.push((at / sampleRate - time) * 1000)
  }
  const latencyMs = median(offsets)
  const spreadMs = Math.sqrt(mean(offsets.map(offset => (offset - latencyMs) ** 2)))
  if (offsets.length !== 8 || spreadMs > 8) throw new Error('왕복 지연이 일정하지 않아요. 조용한 곳에서 스피커 볼륨을 맞춰 다시 해 주세요.')
  return { latencyMs, spreadMs, offsets, method: 'speaker-loopback-eight' }
}

export function levelProfile(pcm: Float32Array, sampleRate: number, sections: readonly CalibrationSection[]): LevelProfile {
  const detector = new OnsetDetector(sampleRate)
  const quiet = [[], [], []] as number[][]
  const hits = [[], [], []] as number[][]
  const names = ['kick', 'snare', 'cymbal']
  for (let i = 0; i < pcm.length; i += 128) {
    const time = i / sampleRate
    for (const event of detector.process(pcm.subarray(i, i + 128))) {
      const band = names.indexOf(event.family)
      const section = sections[band]
      if (section && time >= section.start && time < section.end) hits[band]!.push(event.strength)
    }
    if (time < 2) detector.bands.forEach((band, index) => quiet[index]!.push(band.previous))
  }
  const rms = [{ start: 0, end: 2 }, ...sections].map(section => {
    const samples = pcm.subarray(Math.round(section.start * sampleRate), Math.round(section.end * sampleRate))
    return Math.sqrt(samples.reduce((sum, value) => sum + value * value, 0) / Math.max(1, samples.length))
  })
  if (hits.some(band => band.length < 2)) throw new Error('각 묶음을 두 번 이상 찾아야 해요. 킥·스네어·하이햇 순서로 다시 쳐 주세요.')
  const minimumFluxByBand = quiet.map((band, index) => {
    band.sort((a, b) => a - b)
    return Math.max(LIVE_PARAMETERS.minimumFlux, (band[Math.floor(band.length * .95)] || 0) * 3, median(hits[index]!) * .08)
  })
  return { minimumFluxByBand, noiseRms: rms[0]!, groupRms: rms.slice(1), counts: hits.map(band => band.length) }
}

export function observedTaps(pcm: Float32Array, sampleRate: number, clicks: readonly number[], latencyMs: number): number[] {
  const detector = new OnsetDetector(sampleRate)
  for (const time of clicks) detector.excludeClick(time + (latencyMs || 0) / 1000)
  const observed: number[] = []
  for (let i = 0; i < pcm.length; i += 128) {
    for (const event of detector.process(pcm.subarray(i, i + 128))) {
      if (!observed.length || event.time - observed.at(-1)! > .030) observed.push(event.time)
    }
  }
  return observed
}
