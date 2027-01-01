import type { Hit } from './kit'

export type DrumFamily = 'kick' | 'snare' | 'cymbal'
export type Onset = {
  time: number
  family: DrumFamily
  bands?: readonly DrumFamily[]
  strength?: number
  detectedAt?: number
  lowShare?: number
}
type PendingOnset = Onset & {
  bands: DrumFamily[]
  strength: number
}
export type DetectedOnset = PendingOnset & {
  detectedAt: number
}
export type FollowerOptions = {
  startMeasure?: number
  startTick?: number | null
  startTime?: number | null
  barTicks?: number
  method?: string
}
export type LiveNote = {
  index: number
  grid_tick: number
  instrument: string
  family: DrumFamily
  status: 'ok' | 'early' | 'late' | 'missed'
  offset_ms: number | null
  played_time: number | null
  expected_time: number
  decision_time: number
}
type ScoreHit = Pick<Hit, 'grid_tick' | 'instrument' | 'subtick'>
type Target = {
  tick: number
  notes: (ScoreHit & {
    index: number
  })[]
  families: Set<DrumFamily>
}
type Anchor = {
  tick: number
  time: number
}
type Resync = {
  time: number
  tick: number
  method?: string
}
type BeamState = {
  index: number
  seconds: number
  offset: number | null
  cost: number
  anchors: Anchor[]
}
type BeamCandidate = BeamState & ({ matched?: false } | { matched: true; error: number; jump: boolean })

export const LIVE_PARAMETERS = Object.freeze({
  version: 2,
  fftSize: 2048,
  hop: 256,
  refractorySeconds: 0.045,
  historyFrames: 96,
  thresholdRatio: 2.8,
  peakDecay: 0.97,
  peakFraction: 0.5,
  minimumFlux: 0.012,
  clickExclusionSeconds: 0.035,
  clickFrequency: 2400,
  localWindowTicks: 32,
  tracker: 'hmm',
  beamWidth: 24,
  energyRatio: 1.5,
})
export type LiveParameters = {
  -readonly [Key in keyof typeof LIVE_PARAMETERS]: (typeof LIVE_PARAMETERS)[Key] extends number ? number : string
} & {
  minimumFluxByBand?: readonly number[]
}
export const toleranceMs = (sixteenthSeconds: number) => Math.min(40, 0.18 * sixteenthSeconds * 1000)
export const family = (name: string): DrumFamily => name === 'kick' || name === 'pedal_hat' ? 'kick' : (/hat|crash|ride|china|splash/.test(name) ? 'cymbal' : 'snare')
function median(values: readonly number[]): number {
  if (!values.length) return 0
  const sorted = [...values].sort((a, b) => a - b)
  const middle = sorted.length >> 1
  return sorted.length % 2 ? sorted[middle]! : (sorted[middle - 1]! + sorted[middle]!) / 2
}

class Spectrum {
  n: number
  real: Float64Array
  imag: Float64Array
  reverse: Uint16Array
  cos: Float64Array
  sin: Float64Array
  window: Float64Array

  constructor(size: number) {
    this.n = size
    this.real = new Float64Array(size)
    this.imag = new Float64Array(size)
    this.reverse = new Uint16Array(size)
    this.cos = new Float64Array(size / 2)
    this.sin = new Float64Array(size / 2)
    this.window = new Float64Array(size)
    const bits = Math.log2(size)
    for (let i = 0; i < size; i++) {
      let x = i, r = 0
      for (let j = 0; j < bits; j++) {
        r = (r << 1) | (x & 1)
        x >>= 1
      }
      this.reverse[i] = r
      this.window[i] = 0.5 - 0.5 * Math.cos(2 * Math.PI * i / (size - 1))
    }
    for (let i = 0; i < size / 2; i++) {
      this.cos[i] = Math.cos(2 * Math.PI * i / size)
      this.sin[i] = -Math.sin(2 * Math.PI * i / size)
    }
  }
  transform(ring: Float32Array, offset: number) {
    const n = this.n, r = this.real, im = this.imag
    for (let i = 0; i < n; i++) {
      const j = this.reverse[i]!
      r[j] = ring[(offset + i) % n]! * this.window[i]!
      im[j] = 0
    }
    for (let length = 2; length <= n; length *= 2) {
      const half = length / 2, step = n / length
      for (let start = 0; start < n; start += length)
        for (let j = 0; j < half; j++) {
          const a = start + j
          const b = a + half
          const cosine = this.cos[j * step]!
          const sine = this.sin[j * step]!
          const transformedReal = r[b]! * cosine - im[b]! * sine
          const transformedImaginary = r[b]! * sine + im[b]! * cosine
          r[b] = r[a]! - transformedReal
          im[b] = im[a]! - transformedImaginary
          r[a]! += transformedReal
          im[a]! += transformedImaginary
        }
    }
    return r
  }
}

export class SingleFluxDetector {
  sampleRate: number
  p: LiveParameters
  fft: Spectrum
  ring: Float32Array
  previous: Float64Array
  samples: number
  offset: number
  clicks: number[]
  history: number[]
  previousFlux: number
  pending: (Omit<PendingOnset, 'strength'> & {
    flux: number
  }) | null
  lastTime: number
  peak: number

  constructor(sampleRate: number, parameters: Partial<LiveParameters> = {}) {
    this.sampleRate = sampleRate
    this.p = { ...LIVE_PARAMETERS, ...parameters }
    this.fft = new Spectrum(this.p.fftSize)
    this.ring = new Float32Array(this.p.fftSize)
    this.previous = new Float64Array(this.p.fftSize / 2)
    this.samples = 0
    this.offset = 0
    this.history = []
    this.previousFlux = 0
    this.pending = null
    this.lastTime = -Infinity
    this.peak = 0
    this.clicks = []
  }
  excludeClick(time: number) { this.clicks.push(time) }
  process(samples: Iterable<number>) {
    const events: DetectedOnset[] = []
    for (const value of samples) {
      this.ring[this.offset] = Number.isFinite(value) ? value : 0
      this.offset = (this.offset + 1) % this.ring.length
      this.samples++
      if (this.samples < this.ring.length || this.samples % this.p.hop)
        continue
      this.fft.transform(this.ring, this.offset)
      const energies = [0, 0, 0]
      let flux = 0, clickFlux = 0, totalFlux = 0, clickPower = 0, totalPower = 0
      const time = (this.samples - this.ring.length / 2) / this.sampleRate
      const clicking = this.clicks.some(t => Math.abs(t - time) <= this.p.clickExclusionSeconds)
      for (let k = 1; k < this.previous.length; k++) {
        const frequency = k * this.sampleRate / this.ring.length
        if (frequency < 30 || frequency > Math.min(14000, this.sampleRate * 0.48))
          continue
        const magnitude = Math.sqrt(Math.hypot(this.fft.real[k]!, this.fft.imag[k]!) / this.ring.length)
        const power = magnitude ** 4
        totalPower += power
        if (Math.abs(frequency - this.p.clickFrequency) < 300)
          clickPower += power
        const change = Math.max(0, magnitude - this.previous[k]!)
        this.previous[k] = magnitude
        totalFlux += change
        /** Remove only the known app click's narrow spectral band. Never mute the whole time window: a real drum can coincide with a click. */
        if (clicking && Math.abs(frequency - this.p.clickFrequency) < 300) {
          clickFlux += change
          continue
        }
        const band = frequency < 180 ? 0 : frequency < 2500 ? 1 : 2
        energies[band]! += change
        flux += change
      }
      if (clicking && (clickFlux > totalFlux * 0.6 || clickPower > totalPower * 0.60)) {
        flux = 0
        this.pending = null
      }
      const threshold = Math.max(this.p.minimumFlux, median(this.history) * this.p.thresholdRatio, this.peak * this.p.peakFraction)
      this.peak = Math.max(flux, this.peak * this.p.peakDecay)
      if (this.pending && this.pending.flux >= flux && this.pending.flux >= this.previousFlux) {
        const event = this.pending
        if (event.time - this.lastTime >= this.p.refractorySeconds) {
          this.lastTime = event.time
          events.push({ time: event.time, family: event.family, bands: event.bands, strength: event.flux, detectedAt: this.samples / this.sampleRate })
        }
        this.pending = null
      }
      if (flux > threshold && flux > this.previousFlux) {
        /** Band mass is normalized for bandwidth before coarse classification. */
        const normalized = [energies[0]! * 12, energies[1]! * 2, energies[2]!], maximum = Math.max(...normalized)
        const names: DrumFamily[] = ['kick', 'snare', 'cymbal']
        const bands = names.filter((_, i) => normalized[i]! >= maximum * 0.30)
        this.pending = { time, flux, bands, family: names[normalized.indexOf(maximum)]! }
      }
      this.previousFlux = flux
      this.history.push(flux)
      if (this.history.length > this.p.historyFrames)
        this.history.shift()
      this.clicks = this.clicks.filter(t => t > time - 1)
    }
    return events
  }
}

export class LocalFollower {
  scoreBpm: number
  tickSeconds: number
  baseTick: number
  barTicks: number
  targets: Target[]
  cursor: number
  offset: number | null
  anchors: Anchor[]
  notes: LiveNote[]
  observations: Onset[]
  lost: boolean
  lastMatchedTime: number | null
  unmatched: number
  resyncs: Resync[]
  revision: number

  constructor(events: readonly ScoreHit[], bpm: number, { startMeasure = 1, startTick = null, startTime = null, barTicks = 16 }: FollowerOptions = {}) {
    this.scoreBpm = bpm
    this.tickSeconds = 15 / bpm
    this.baseTick = startTick ?? (startMeasure - 1) * barTicks
    this.barTicks = barTicks
    const grouped = new Map<number, Target>()
    events.forEach((event, index) => {
      const tick = event.grid_tick + (event.subtick || 0) / 2
      if (tick < this.baseTick)
        return
      if (!grouped.has(tick))
        grouped.set(tick, { tick, notes: [], families: new Set() })
      const target = grouped.get(tick)!
      target.notes.push({ ...event, index })
      target.families.add(family(event.instrument))
    })
    this.targets = [...grouped.values()].sort((a, b) => a.tick - b.tick)
    this.cursor = 0
    this.offset = startTime === null ? null : startTime - this.baseTick * this.tickSeconds
    this.anchors = []
    this.notes = []
    this.observations = []
    this.lost = false
    this.lastMatchedTime = null
    this.unmatched = 0
    this.resyncs = []
    this.revision = 0
  }
  expected(tick: number) { return (this.offset ?? 0) + tick * this.tickSeconds }
  get bpm() { return 15 / this.tickSeconds }
  emit(target: Target, status: LiveNote['status'], time: number | null, offsetMs: number | null, decisionTime: number) {
    const emitted: LiveNote[] = target.notes.map(n => ({ index: n.index, grid_tick: target.tick, instrument: n.instrument, family: family(n.instrument), status,
      offset_ms: offsetMs, played_time: time, expected_time: this.expected(target.tick), decision_time: decisionTime }))
    this.notes.push(...emitted)
    this.revision++
    return emitted
  }
  fit(tick: number, time: number, error: number) {
    if (Math.abs(error) > Math.max(0.055, this.tickSeconds * 0.45))
      return
    this.anchors.push({ tick, time })
    this.anchors = this.anchors.filter(a => a.tick >= tick - LIVE_PARAMETERS.localWindowTicks)
    if (this.anchors.length < 4)
      return
    const slopes = []
    for (let i = 0; i < this.anchors.length; i++)
      for (let j = i + 1; j < this.anchors.length; j++) {
        const dt = this.anchors[j]!.tick - this.anchors[i]!.tick
        if (dt >= 8)
          slopes.push((this.anchors[j]!.time - this.anchors[i]!.time) / dt)
      }
    if (slopes.length) {
      const measured = median(slopes), nominal = 15 / this.scoreBpm
      this.tickSeconds = Math.max(nominal / 1.5, Math.min(nominal / 0.6, measured))
      this.offset = median(this.anchors.map(a => a.time - a.tick * this.tickSeconds))
    }
  }
  advance(now: number) {
    const emitted: LiveNote[] = []
    if (this.offset === null)
      return emitted
    const deadline = Math.max(0.18, this.tickSeconds * 1.1)
    while (this.cursor < this.targets.length && this.expected(this.targets[this.cursor]!.tick) + deadline < now) {
      emitted.push(...this.emit(this.targets[this.cursor++]!, 'missed', null, null, now))
    }
    if (this.lastMatchedTime !== null && now - this.lastMatchedTime > this.tickSeconds * 32 && this.cursor < this.targets.length)
      this.lost = true
    return emitted
  }
  resynchronize(onset: Onset) {
    if (this.observations.length < 4)
      return false
    const observations = this.observations.slice(-4), last = observations.at(-1)!
    let best = null
    const lower = Math.max(0, this.cursor - 16), upper = Math.min(this.targets.length, this.cursor + 64)
    for (let end = lower + 3; end < upper; end++) {
      const start = end - 3
      let error = 0, compatible = 0
      for (let j = 0; j < 4; j++) {
        const target = this.targets[start + j]!, want = (target.tick - this.targets[end]!.tick) * this.tickSeconds
        error += Math.abs((observations[j]!.time - last.time) - want)
        if (target.families.has(observations[j]!.family))
          compatible++
      }
      const cost = error + Math.abs(end - this.cursor) * 0.0005
      if (compatible >= 3 && error < 0.10 && (!best || cost < best.cost))
        best = { end, cost }
    }
    if (!best)
      return false
    this.offset = onset.time - this.targets[best.end]!.tick * this.tickSeconds
    this.cursor = best.end
    this.anchors = []
    this.lost = false
    this.unmatched = 0
    this.resyncs.push({ time: onset.time, tick: this.targets[best.end]!.tick })
    return true
  }
  hit(onset: Onset, decisionTime = onset.detectedAt ?? onset.time) {
    if (!this.targets.length)
      return []
    if (this.offset === null)
      this.offset = onset.time - this.baseTick * this.tickSeconds
    this.observations.push(onset)
    if (this.observations.length > 8)
      this.observations.shift()
    if (this.lost)
      this.resynchronize(onset)
    const emitted = this.advance(onset.time)
    let best = null
    for (let j = this.cursor; j < Math.min(this.targets.length, this.cursor + 8); j++) {
      const target = this.targets[j]!, error = onset.time - this.expected(target.tick)
      if (Math.abs(error) > Math.max(0.18, this.tickSeconds * 1.3))
        continue
      const compatible = target.families.has(onset.family) || (onset.bands || []).some(f => target.families.has(f))
      const cost = Math.abs(error) / this.tickSeconds + (j - this.cursor) * 0.12 + (compatible ? 0 : 0.35)
      if (!best || cost < best.cost)
        best = { j, error, cost }
    }
    if (!best) {
      if (++this.unmatched >= 4)
        this.lost = true
      return emitted
    }
    while (this.cursor < best.j)
      emitted.push(...this.emit(this.targets[this.cursor++]!, 'missed', null, null, decisionTime))
    const target = this.targets[this.cursor++]!, ms = best.error * 1000
    const status = Math.abs(ms) <= toleranceMs(this.tickSeconds) ? 'ok' : ms < 0 ? 'early' : 'late'
    emitted.push(...this.emit(target, status, onset.time, ms, decisionTime))
    this.fit(target.tick, onset.time, best.error)
    this.lastMatchedTime = onset.time
    this.unmatched = 0
    this.lost = false
    return emitted
  }
  snapshot(now: number) {
    return { bpm: this.bpm, scoreBpm: this.scoreBpm, lost: this.lost, started: this.offset !== null,
      tick: this.offset === null ? this.baseTick : Math.max(this.baseTick, (now - this.offset) / this.tickSeconds),
      matched: this.notes.filter(n => n.status !== 'missed').length, revision: this.revision }
  }
}

/** Independent adaptive novelty streams. Simultaneous kick and cymbal attacks remain two observations; the follower coalesces their rhythmic timestamp. */
export class OnsetDetector {
  sampleRate: number
  p: LiveParameters
  fft: Spectrum
  ring: Float32Array
  previous: Float64Array
  samples: number
  offset: number
  clicks: number[]
  pendingEvents: (PendingOnset & {
    band: number
  })[]
  tones: {
    time: number
    low: number
    all: number
  }[]
  bands: {
    history: number[]
    powerHistory: number[]
    previous: number
    previousPower: number
    peak: number
    pending: PendingOnset | null
    last: number
  }[]

  constructor(sampleRate: number, parameters: Partial<LiveParameters> = {}) {
    this.sampleRate = sampleRate
    this.p = { ...LIVE_PARAMETERS, ...parameters }
    this.fft = new Spectrum(this.p.fftSize)
    this.ring = new Float32Array(this.p.fftSize)
    this.previous = new Float64Array(this.p.fftSize / 2)
    this.samples = 0
    this.offset = 0
    this.clicks = []
    this.pendingEvents = []
    this.tones = []
    this.bands = Array.from({ length: 3 }, () => ({ history: [], powerHistory: [], previous: 0, previousPower: 0, peak: 0, pending: null, last: -Infinity }))
  }
  excludeClick(time: number) { this.clicks.push(time) }
  attackTime(estimate: number) {
    /** Causal waveform leading edge inside the already available FFT ring. This refines coordinates only; detection thresholds are unchanged. */
    const sr = this.sampleRate, lo = Math.max(this.samples - this.ring.length, Math.floor((estimate - 0.008) * sr))
    const hi = Math.min(this.samples - 1, Math.ceil((estimate + 0.008) * sr))
    let power = 0, count = 0, peak = 0
    for (let i = Math.max(this.samples - this.ring.length, Math.floor((estimate - 0.016) * sr)); i < lo; i++) {
      power += this.ring[i % this.ring.length]! ** 2
      count++
    }
    for (let i = lo; i <= hi; i++)
      peak = Math.max(peak, Math.abs(this.ring[i % this.ring.length]!))
    const threshold = Math.max(Math.sqrt(power / Math.max(1, count)) * 4, peak * 0.06, 1e-6)
    if (threshold >= peak)
      return estimate
    for (let i = lo + 1; i <= hi; i++)
      if (Math.abs(this.ring[i % this.ring.length]!) >= threshold && Math.abs(this.ring[(i - 1) % this.ring.length]!) < threshold)
        return i / sr
    return estimate
  }
  process(samples: Iterable<number>) {
    const events: (DetectedOnset & {
      lowShare: number
    })[] = []
    const names: DrumFamily[] = ['kick', 'snare', 'cymbal']
    for (const value of samples) {
      this.ring[this.offset] = Number.isFinite(value) ? value : 0
      this.offset = (this.offset + 1) % this.ring.length
      this.samples++
      if (this.samples < this.ring.length || this.samples % this.p.hop)
        continue
      this.fft.transform(this.ring, this.offset)
      const novelty = [0, 0, 0], powerByBand = [0, 0, 0], time = (this.samples - this.ring.length / 2) / this.sampleRate
      const clicking = this.clicks.some(t => Math.abs(t - time) <= this.p.clickExclusionSeconds)
      let clickPower = 0, totalPower = 0
      for (let k = 1; k < this.previous.length; k++) {
        const frequency = k * this.sampleRate / this.ring.length
        if (frequency < 30 || frequency > Math.min(14000, this.sampleRate * 0.48))
          continue
        const magnitude = Math.sqrt(Math.hypot(this.fft.real[k]!, this.fft.imag[k]!) / this.ring.length)
        const delta = Math.max(0, magnitude - this.previous[k]!)
        this.previous[k] = magnitude
        const power = magnitude ** 4
        totalPower += power
        if (Math.abs(frequency - this.p.clickFrequency) < 300) {
          clickPower += power
          if (clicking)
            continue
        }
        const band = frequency < 180 ? 0 : frequency < 2500 ? 1 : 2
        novelty[band]! += delta
        powerByBand[band]! += power
      }
      const clickOnly = clicking && clickPower > totalPower * 0.60
      /** Power below 1kHz and overall, so a later reader can tell hat or stick from drums. Kept back far enough to see the frame before an attack. */
      let low = 0, all = 0
      for (let k = 1; k < this.previous.length; k++) {
        const power = this.previous[k]! ** 4
        all += power
        if (k * this.sampleRate / this.ring.length < 1000)
          low += power
      }
      this.tones.push({ time, low, all })
      if (this.tones.length > 40)
        this.tones.shift()
      for (let b = 0; b < 3; b++) {
        const state = this.bands[b]!
        const audible = powerByBand[b]! >= Math.max(...powerByBand) * [0.02, 0.02, 0.005][b]!
        const flux = clickOnly || !audible ? 0 : novelty[b]! * [12, 2, 1][b]!
        const threshold = Math.max(this.p.minimumFluxByBand?.[b] ?? this.p.minimumFlux, median(state.history) * this.p.thresholdRatio, state.peak * this.p.peakFraction)
        state.peak = Math.max(flux, state.peak * this.p.peakDecay)
        if (state.pending && state.pending.strength >= flux) {
          const event = state.pending
          if (event.time - state.last >= this.p.refractorySeconds) {
            state.last = event.time
            this.pendingEvents.push({ ...event, band: b })
          }
          state.pending = null
        }
        const sortedPower = [...state.powerHistory].sort((a, b) => a - b)
        const noiseFloor = sortedPower[Math.floor(sortedPower.length * 0.2)] || 0
        const risingEnergy = powerByBand[b]! > noiseFloor * this.p.energyRatio
        if (flux > threshold && flux > state.previous && risingEnergy)
          state.pending = { time, family: names[b]!, bands: [names[b]!], strength: flux }
        state.previous = flux
        state.history.push(flux)
        if (state.history.length > this.p.historyFrames)
          state.history.shift()
        state.powerHistory.push(powerByBand[b]!)
        if (state.powerHistory.length > this.p.historyFrames)
          state.powerHistory.shift()
      }
      /** A partial FFT window at a low drum's leading edge is broadband. Wait 20ms for stable band energy before publishing its independent events. */
      this.pendingEvents = this.pendingEvents.filter(event => {
        if (time - event.time < 0.020)
          return true
        if (!clickOnly && powerByBand[event.band]! >= Math.max(...powerByBand) * 0.02) {
          /** The first rising Hann-window flux peak precedes the physical attack by roughly a quarter analysis window. Report its attack coordinate, not that early window-centre coordinate. This is a sample-rate-derived timestamp correction, not a judge tolerance. */
          const { family, bands, strength } = event
          const before = this.tones.findLast(f => f.time <= event.time - this.p.fftSize / (2 * this.sampleRate)) ?? { low: 0, all: 0 }
          const lowShare = Math.max(0, low - before.low) / Math.max(1e-12, all - before.all)
          events.push({
            time: this.attackTime(event.time + this.p.fftSize / (4 * this.sampleRate)),
            family,
            bands,
            strength,
            lowShare: Math.min(1, lowShare),
            detectedAt: this.samples / this.sampleRate,
          })
        }
        return false
      })
      this.clicks = this.clicks.filter(t => t > time - 1)
    }
    return events.sort((a, b) => a.time - b.time)
  }
}

/** A bounded Viterbi beam over score positions and player-tempo hypotheses. Every score position is eligible during global recovery. DTW is an explicit alternative with a fixed tempo and no tempo transition lattice. */
export class LiveFollower extends LocalFollower {
  method: string
  beam: BeamCandidate[]
  lastObservation: number
  lastTarget: number
  stateChanges: {
    time: number
    lost: boolean
  }[]
  confidence: number

  constructor(events: readonly ScoreHit[], bpm: number, options: FollowerOptions = {}) {
    super(events, bpm, options)
    this.method = options.method || LIVE_PARAMETERS.tracker
    this.beam = []
    this.lastObservation = -Infinity
    this.lastTarget = -1
    this.stateChanges = []
    this.confidence = 1
  }
  setLost(value: boolean, time: number) {
    if (value !== this.lost) {
      this.stateChanges.push({ time, lost: value })
      this.lost = value
    }
  }
  initialize() {
    if (this.beam.length)
      return
    const ratios = this.method === 'dtw' ? [1] : [0.92, 0.96, 1, 1.04, 1.08]
    this.beam = ratios.map(r => ({ index: this.cursor - 1, seconds: this.tickSeconds / r, offset: this.offset, cost: Math.abs(1 - r) * 20, anchors: [] }))
  }
  advance(now: number) {
    const emitted = super.advance(now)
    if (this.lastMatchedTime !== null && now - this.lastMatchedTime > this.tickSeconds * this.barTicks * 2 && this.cursor < this.targets.length)
      this.setLost(true, now)
    return emitted
  }
  hit(onset: Onset, decisionTime = onset.detectedAt ?? onset.time) {
    if (!this.targets.length)
      return []
    /** Distinct band events within 30ms of one rhythmic target do not advance the score twice. They still remain separate in detector telemetry. */
    if (onset.time - this.lastObservation <= 0.030 && this.lastTarget >= 0)
      return []
    this.lastObservation = onset.time
    if (this.offset === null)
      this.offset = onset.time - this.baseTick * this.tickSeconds
    this.initialize()
    const candidates: BeamCandidate[] = []
    const nominal = 15 / this.scoreBpm
    for (const state of this.beam) {
      candidates.push({ ...state, cost: state.cost + 2.4, matched: false })
      const indices: number[] = []
      for (let j = Math.max(0, state.index + 1); j < Math.min(this.targets.length, state.index + 17); j++)
        indices.push(j)
      /** Global states are scored on every observation after loss; a sparse restart lattice is also retained while tracking to detect bar skips. */
      if (this.lost || this.unmatched >= 2) {
        for (let j = 0; j < this.targets.length; j++)
          if (!indices.includes(j))
            indices.push(j)
      }
      else if (state === this.beam[0]) {
        for (let j = 0; j < this.targets.length; j++)
          if (j % 4 === 0 && !indices.includes(j))
            indices.push(j)
      }
      for (const j of indices) {
        const target = this.targets[j]!, jump = this.lost || j <= state.index || j - state.index > 16
        const predicted = (state.offset ?? 0) + target.tick * state.seconds, error = onset.time - predicted
        if (!jump && Math.abs(error) > Math.max(0.24, state.seconds * 1.9))
          continue
        if (jump && !this.lost && Math.abs(error) < state.seconds * this.barTicks * 0.8)
          continue
        const compatible = target.families.has(onset.family) || (onset.bands || []).some(f => target.families.has(f))
        const residual = jump ? 0 : Math.abs(error) / state.seconds
        const cost = state.cost + Math.min(residual * residual, 3) + (!compatible ? 0.85 : 0)
          + (jump ? Math.max(0.4, 5 - this.unmatched * 1.2) + Math.abs(j - state.index) * 0.003 : Math.max(0, j - state.index - 1) * 0.32)
        const anchors = jump ? [] : state.anchors.filter(a => a.tick >= target.tick - 32)
        let seconds = state.seconds, offset = state.offset
        if (jump) {
          offset = onset.time - target.tick * seconds
        }
        else if (Math.abs(error) < Math.max(0.055, seconds * 0.45)) {
          anchors.push({ tick: target.tick, time: onset.time })
          const slopes = []
          if (this.method !== 'dtw' && anchors.length >= 8)
            for (let a = 0; a < anchors.length; a++)
              for (let b = a + 1; b < anchors.length; b++) {
                const dt = anchors[b]!.tick - anchors[a]!.tick
                if (dt >= 16)
                  slopes.push((anchors[b]!.time - anchors[a]!.time) / dt)
              }
          if (slopes.length)
            seconds = Math.max(nominal / 1.5, Math.min(nominal / 0.6, median(slopes)))
          if (anchors.length >= 4)
            offset = median(anchors.map(a => a.time - a.tick * seconds))
        }
        candidates.push({ index: j, seconds, offset, cost, anchors, matched: true, error, jump })
      }
    }
    candidates.sort((a, b) => a.cost - b.cost)
    const seen = new Set<string>()
    this.beam = []
    for (const c of candidates) {
      const key = `${c.index}:${Math.round(c.seconds / nominal * 80)}`
      if (seen.has(key))
        continue
      seen.add(key)
      this.beam.push(c)
      if (this.beam.length >= LIVE_PARAMETERS.beamWidth)
        break
    }
    const best = this.beam[0]
    if (!best)
      return []
    const floor = best.cost
    for (const s of this.beam)
      s.cost -= floor
    this.confidence = this.beam.length < 2 ? 1 : Math.min(1, Math.max(0, (this.beam[1]!.cost - best.cost) / 2))
    if (!best.matched) {
      if (++this.unmatched >= 4)
        this.setLost(true, onset.time)
      return this.advance(onset.time)
    }
    const emitted: LiveNote[] = []
    if (best.jump) {
      this.resyncs.push({ time: onset.time, tick: this.targets[best.index]!.tick, method: this.method })
      this.cursor = best.index
    }
    while (this.cursor < best.index)
      emitted.push(...this.emit(this.targets[this.cursor++]!, 'missed', null, null, decisionTime))
    const target = this.targets[best.index]!
    const error = best.jump ? 0 : best.error, ms = error * 1000
    const status = Math.abs(ms) <= toleranceMs(this.tickSeconds) ? 'ok' : ms < 0 ? 'early' : 'late'
    emitted.push(...this.emit(target, status, onset.time, ms, decisionTime))
    this.cursor = Math.max(this.cursor, best.index + 1)
    this.lastTarget = best.index
    this.tickSeconds = best.seconds
    this.offset = best.offset
    this.lastMatchedTime = onset.time
    this.unmatched = 0
    this.setLost(false, onset.time)
    return emitted
  }
  snapshot(now: number) { return { ...super.snapshot(now), confidence: this.confidence, resyncCount: this.resyncs.length, lastResync: this.resyncs.at(-1) || null, method: this.method } }
}
