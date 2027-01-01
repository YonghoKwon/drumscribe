import type { Instrument } from './kit'

const LAYERS = [0, 1, 2] as const
type Layer = (typeof LAYERS)[number]
type Triple = readonly [number, number, number]

function hasVoice<T extends object>(voices: T, name: Instrument): name is Instrument & keyof T {
  return Object.hasOwn(voices, name)
}

/** Produce the same noise sequence for the same seed. */
export function random(seed: number): () => number {
  let a = seed >>> 0
  return () => {
    a = (a + 0x6d2b79f5) >>> 0
    let t = Math.imul(a ^ (a >>> 15), 1 | a)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}
const seedOf = (name: string, variant: number) =>
  [...name].reduce((h, c) => Math.imul(h ^ c.charCodeAt(0), 16777619), 2166136261) + variant * 7919

/** Ideal circular membrane overtones. */
const MEMBRANE = [1, 1.59, 2.14, 2.3, 2.65, 2.92, 3.16, 3.5, 3.6, 4.06]
const drums = {
  /** f0, ring time, pitch drop, drop time, overtone level, noise band, noise level, noise time, length */
  kick: {
    f: 48,
    tau: 0.052,
    bend: 1.1,
    drop: 0.016,
    over: 0.34,
    band: [1800, 5200],
    noise: 2.2,
    ntau: 0.0045,
    length: 0.4,
  },
  high_tom: {
    f: 172,
    tau: 0.11,
    bend: 0.22,
    drop: 0.03,
    over: 0.62,
    band: [900, 6000],
    noise: 0.85,
    ntau: 0.011,
    length: 0.55,
  },
  mid_tom: {
    f: 128,
    tau: 0.14,
    bend: 0.22,
    drop: 0.034,
    over: 0.62,
    band: [800, 5200],
    noise: 0.85,
    ntau: 0.012,
    length: 0.7,
  },
  floor_tom: {
    f: 88,
    tau: 0.19,
    bend: 0.2,
    drop: 0.04,
    over: 0.6,
    band: [650, 4500],
    noise: 0.85,
    ntau: 0.013,
    length: 0.9,
  },
} as const

function filter(data: Float32Array, rate: number, type: 'high' | 'low' | 'peak', freq: number, q = 0.707, boost = 0) {
  const w = (2 * Math.PI * Math.min(freq, rate * 0.45)) / rate,
    c = Math.cos(w),
    alpha = Math.sin(w) / (2 * q),
    gain = Math.pow(10, boost / 40)
  const a1 = -2 * c
  let b0,
    b1,
    b2,
    a0 = 1 + alpha,
    a2 = 1 - alpha
  if (type === 'high') {
    b0 = (1 + c) / 2
    b1 = -(1 + c)
    b2 = b0
  } else if (type === 'low') {
    b0 = (1 - c) / 2
    b1 = 1 - c
    b2 = b0
  } else {
    b0 = 1 + alpha * gain
    b1 = -2 * c
    b2 = 1 - alpha * gain
    a0 = 1 + alpha / gain
    a2 = 1 - alpha / gain
  }
  let x1 = 0,
    x2 = 0,
    y1 = 0,
    y2 = 0
  for (let i = 0; i < data.length; i++) {
    const x = data[i]!,
      y = (b0 * x + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2) / a0
    x2 = x1
    x1 = x
    y2 = y1
    y1 = y
    data[i] = y
  }
  return data
}

function noiseInto(
  out: Float32Array,
  rate: number,
  rng: () => number,
  [low, high]: readonly [number, number],
  amp: number,
  tau: number,
  delay = 0,
  attack = 0.0004,
) {
  const hp = Math.exp((-2 * Math.PI * low) / rate),
    lp = Math.exp((-2 * Math.PI * Math.min(high, rate * 0.45)) / rate)
  let x1 = 0,
    h1 = 0,
    h2 = 0,
    g1 = 0,
    l1 = 0,
    l2 = 0
  const start = Math.round(delay * rate),
    end = Math.min(out.length, start + Math.ceil(tau * 9 * rate))
  const fall = Math.exp(-1 / (tau * rate))
  let env = amp
  for (let i = start; i < end; i++) {
    const x = rng() * 2 - 1
    h1 = hp * (h1 + x - x1)
    x1 = x
    h2 = hp * (h2 + h1 - g1)
    g1 = h1
    l1 = h2 + lp * (l1 - h2)
    l2 = l1 + lp * (l2 - l1)
    out[i]! += l2 * env * Math.min(1, (i - start + 1) / (attack * rate))
    env *= fall
  }
}

/** One decaying partial, run as a two-pole resonator and dropped once inaudible. */
function partial(out: Float32Array, rate: number, freq: number, amp: number, tau: number, phase: number) {
  if (freq >= rate * 0.46) return
  const w = (2 * Math.PI * freq) / rate,
    r = Math.exp(-1 / (tau * rate))
  const a = 2 * r * Math.cos(w),
    b = r * r
  const end = Math.min(out.length, Math.ceil(tau * rate * Math.log(Math.max(2, amp / 2e-5))))
  let y2 = amp * Math.sin(phase),
    y1 = amp * r * Math.sin(w + phase)
  if (end > 0) out[0]! += y2
  if (end > 1) out[1]! += y1
  for (let i = 2; i < end; i++) {
    const y = a * y1 - b * y2
    out[i]! += y
    y2 = y1
    y1 = y
  }
}

function drum(name: keyof typeof drums, layer: Layer, variant: number, rate: number) {
  const d = drums[name],
    rng = random(seedOf(name, variant))
  const out = new Float32Array(Math.ceil(d.length * rate))
  const tune = 1 + (variant ? 0.017 : -0.008) + (rng() - 0.5) * 0.006
  const hard = [0.35, 1, 1.7][layer]!
  MEMBRANE.forEach((ratio, k) => {
    const amp = k ? d.over * hard * Math.pow(ratio, -1.3) * (0.7 + 0.6 * rng()) : 1
    const tau = (d.tau * [0.72, 1, 1.12][layer]!) / (1 + 1.3 * (ratio - 1))
    const freq = d.f * tune * ratio * (k ? 1 + (rng() - 0.5) * 0.02 : 1)
    let phase = k ? rng() * 0.8 : 0
    const fall = Math.exp(-1 / (tau * rate)),
      settle = Math.exp(-1 / (d.drop * rate))
    let env = amp,
      bend = d.bend * [0.45, 1, 1.35][layer]!
    const step = (2 * Math.PI * freq) / rate
    const end = Math.min(out.length, Math.ceil(tau * rate * 9))
    for (let i = 0; i < end; i++) {
      out[i]! += env * Math.sin(phase)
      phase += step * (1 + bend)
      env *= fall
      bend *= settle
    }
  })
  noiseInto(out, rate, rng, [d.band[0], d.band[1] * [0.65, 1, 1.45][layer]!], d.noise * [0.35, 1, 1.8][layer]!, d.ntau)
  if (name === 'kick') partial(out, rate, 108 * tune, 0.24 * hard, 0.045, 0)
  /** The tick of stick or beater on the head. */
  noiseInto(
    out,
    rate,
    rng,
    [2200, 7000],
    (name === 'kick' ? 0.9 : 0.6) * [0.3, 1, 1.5][layer]!,
    name === 'kick' ? 0.0025 : 0.004,
  )
  return out
}

/** Snare: stick crack, a modest shell, and the wires rattling against the lower head. */
function snare(layer: Layer, variant: number, rate: number) {
  const rng = random(seedOf('snare', variant)),
    out = new Float32Array(Math.ceil(0.34 * rate))
  const tune = [1, 1.014, 0.988][variant]! + (rng() - 0.5) * 0.004,
    pick = (list: readonly [number, number, number]) => list[layer]
  ;(
    [
      [200, 1.9, 0.04],
      [334, 0.62, 0.028],
      [478, 0.3, 0.02],
      [622, 0.16, 0.016],
    ] as const
  ).forEach(([f, amp, tau], k) =>
    partial(out, rate, f * tune, amp * pick([0.45, 1, 1.15]), tau * pick([0.75, 1, 1.08]), k ? rng() * 6 : 0.3),
  )
  noiseInto(out, rate, rng, [2600, 11000], pick([0.1, 1.9, 3.0]), 0.0028, 0, 0.0001)
  /** A slight rim ring belongs to the accent. */
  ;(
    [
      [408, 0.34, 0.07],
      [1160, 0.3, 0.06],
      [2490, 0.22, 0.04],
      [3720, 0.12, 0.028],
    ] as const
  ).forEach(([f, amp, tau]) =>
    partial(out, rate, f * tune * (1 + (rng() - 0.5) * 0.01), amp * pick([0, 0.12, 1]), tau, rng() * 6),
  )
  const wires = new Float32Array(out.length)
  for (let i = 0; i < wires.length; i++) wires[i] = rng() * 2 - 1
  filter(wires, rate, 'high', pick([1900, 2000, 2200]))
  filter(wires, rate, 'low', pick([5000, 6800, 7600]))
  filter(wires, rate, 'peak', pick([2300, 2800, 3200]), 0.8, 4)
  const tau = pick([0.032, 0.042, 0.047]),
    attack = pick([0.005, 0.0009, 0.0007]),
    amp = pick([0.9, 1.75, 2.0])
  for (let i = 0; i < wires.length; i++) {
    const t = i / rate,
      buzz = 0.72 + 0.28 * Math.abs(Math.sin(Math.PI * 190 * tune * t + 0.4))
    out[i]! +=
      wires[i]! *
      amp *
      buzz *
      Math.min(1, (t + 1 / rate) / attack) *
      (0.72 * Math.exp(-t / tau) + 0.28 * Math.exp(-t / (tau * 1.45)))
  }
  return out
}

/** Hi-hats are two thin plates: nearly all dense hiss, with no pitch to hear. */
const hats = {
  closed_hat: { length: 0.24, low: 5400, high: 12500, tau: 0.031, stick: 1 },
  pedal_hat: { length: 0.2, low: 3200, high: 9500, tau: 0.024, stick: 0 },
  open_hat: { length: 1.25, low: 4300, high: 11800, tau: 0.27, stick: 0.7 },
} as const
function hat(name: keyof typeof hats, layer: Layer, variant: number, rate: number) {
  const h = hats[name],
    rng = random(seedOf(name, variant)),
    out = new Float32Array(Math.ceil(h.length * rate))
  const shade = [0.82, 1, 1.12][layer]!
  const hiss = (low: number, high: number, peaks: readonly Triple[]) => {
    const data = new Float32Array(out.length)
    for (let i = 0; i < data.length; i++) data[i] = rng() * 2 - 1
    filter(data, rate, 'high', low, 0.8)
    filter(data, rate, 'high', low * 0.85, 0.6)
    filter(data, rate, 'low', high)
    for (const [f, q, db] of peaks) filter(data, rate, 'peak', f * (1 + (rng() - 0.5) * 0.08), q, db)
    return data
  }
  const top = hiss(h.low * shade, h.high * Math.min(1, shade), [
    [7600, 2, 5],
    [10200, 2.5, 3],
  ])
  const body = hiss(h.low * 0.5, h.low * 1.3, [[4300, 1.5, 3]])
  /** The open plates chatter against each other: an irregular flutter on the wash. */
  const rattle =
    name === 'open_hat'
      ? filter(
          Float32Array.from({ length: out.length }, () => rng() * 2 - 1),
          rate,
          'low',
          70,
        )
      : null
  for (let i = 0; i < out.length; i++) {
    const t = i / rate
    let env, low
    if (name === 'open_hat') {
      const flutter = 1 + Math.max(-0.6, Math.min(0.9, rattle![i]! * 9))
      env = (0.55 * Math.exp(-t / 0.045) + 0.45 * Math.exp(-t / h.tau)) * flutter
      low = 1.7 * (0.6 * Math.exp(-t / 0.03) + 0.4 * Math.exp(-t / (h.tau * 0.8)))
    } else {
      const close = name === 'pedal_hat' && t > 0.007 ? Math.exp(-(t - 0.007) / h.tau) : 0
      env = Math.exp(-t / h.tau) * (name === 'pedal_hat' ? 0.7 : 1) + 0.8 * close
      low = (name === 'pedal_hat' ? 0.9 : 0.55) * env
    }
    const rise = Math.min(1, (t + 1 / rate) / (name === 'pedal_hat' ? 0.0025 : 0.0003))
    out[i] = (top[i]! * env + body[i]! * low) * rise
  }
  if (h.stick) noiseInto(out, rate, rng, [3500, 9000], h.stick * [0.5, 1.4, 2.2][layer]!, 0.0016, 0, 0.0001)
  return out
}

function sideStick(layer: Layer, variant: number, rate: number) {
  const rng = random(seedOf('side_stick', variant)),
    out = new Float32Array(Math.ceil(0.16 * rate))
  const tune = variant ? 1.035 : 0.985,
    hard = [0.5, 1, 1.5][layer]!
  /** Low shell knock under the dry click of wood on rim. */
  ;(
    [
      [236, 0.75, 0.03],
      [417, 0.8, 0.026],
      [655, 0.6, 0.022],
      [910, 0.9, 0.018],
      [1790, 0.65 * hard, 0.012],
      [2720, 0.45 * hard, 0.009],
      [4350, 0.3 * hard, 0.006],
    ] as const
  ).forEach(([f, amp, tau]) => partial(out, rate, f * tune * (1 + (rng() - 0.5) * 0.02), amp, tau, rng() * 0.6 + 0.6))
  noiseInto(out, rate, rng, [1500, 8000 + 2500 * layer], 3.4 * hard, 0.0045)
  noiseInto(out, rate, rng, [350, 1400], 0.8, 0.016)
  return out
}

/** Cymbals: a crowd of inharmonic plate modes (higher ones die sooner) plus stick noise and wash. */
const cymbals = {
  crash: {
    n: 320,
    low: 700,
    high: 16000,
    peak: 8500,
    width: 1.4,
    tau: 0.48,
    length: 2.8,
    wash: 1.5,
    band: [4500, 15000],
    wtau: 0.22,
    stick: 0.7,
    body: 0.5,
    air: 0.55,
  },
  china: {
    n: 260,
    low: 700,
    high: 14000,
    peak: 7000,
    width: 1.4,
    tau: 0.34,
    length: 1.6,
    wash: 1.7,
    band: [3500, 13000],
    wtau: 0.15,
    stick: 0.8,
    body: 0.55,
    air: 0.55,
  },
  splash: {
    n: 210,
    low: 1100,
    high: 16000,
    peak: 9000,
    width: 1.2,
    tau: 0.22,
    length: 1.0,
    wash: 1.2,
    band: [5000, 15000],
    wtau: 0.09,
    stick: 0.6,
    body: 0.55,
    air: 0.5,
  },
  ride: {
    n: 240,
    low: 900,
    high: 15000,
    peak: 7500,
    width: 1.4,
    tau: 0.55,
    length: 2.0,
    wash: 0.3,
    band: [5000, 14000],
    wtau: 0.25,
    stick: 1.8,
    body: 0.24,
    air: 0.12,
  },
  ride_bell: {
    n: 90,
    low: 1400,
    high: 13000,
    peak: 5500,
    width: 1.4,
    tau: 0.3,
    length: 1.15,
    wash: 0.2,
    band: [5000, 13000],
    wtau: 0.12,
    stick: 2.4,
    body: 0.2,
    air: 0.06,
  },
} as const
const EDGES = [2500, 6000, 10000]

/** Partials and wash of one variant, split into four bands so each strength is just a new mix. */
function plate(name: keyof typeof cymbals, variant: number, rate: number) {
  const c = cymbals[name],
    shape = random(seedOf(name, 0)),
    rng = random(seedOf(name, variant + 1))
  const length = Math.ceil(c.length * rate),
    bands = [0, 1, 2, 3].map(() => new Float32Array(length))
  const span = Math.log(c.high / c.low)
  for (let i = 0; i < c.n; i++) {
    const base = c.low * Math.exp(span * Math.pow((i + shape()) / c.n, 0.9))
    const freq = base * (1 + (rng() - 0.5) * 0.012)
    const octaves = Math.log2(freq / c.peak)
    const amp = (0.25 + 0.75 * shape()) * Math.exp(-0.5 * (octaves / c.width) ** 2) * (0.75 + 0.5 * rng())
    const tau = Math.min(c.tau * 1.5, c.tau * Math.pow(freq / 6000, -1)) * (0.7 + 0.6 * shape())
    let band = 0
    while (freq > (EDGES[band] ?? Infinity)) band++
    partial(bands[band]!, rate, freq, amp, tau, rng() * 2 * Math.PI)
  }
  const rms = bands.reduce((sum, b) => {
    let e = 0
    const n = Math.min(length, Math.ceil(0.03 * rate))
    for (let i = 0; i < n; i++) e += b[i]! * b[i]!
    return sum + e / n
  }, 0)
  const scale = (0.3 * c.body) / Math.sqrt(rms)
  for (const b of bands) for (let i = 0; i < length; i++) b[i]! *= scale
  const wash = new Float32Array(length),
    stick = new Float32Array(length),
    ring = new Float32Array(length)
  noiseInto(wash, rate, rng, c.band, c.wash * 0.9, c.wtau, 0, name === 'crash' || name === 'china' ? 0.0025 : 0.0004)
  noiseInto(wash, rate, rng, c.band, c.wash * c.air, c.tau * 0.55)
  if (c.stick) noiseInto(stick, rate, rng, [3500, 12000], c.stick, 0.0032)
  /** The bloom at the front of a cymbal stands well above its long tail. */
  const burst = new Float32Array(length)
  if (name === 'crash' || name === 'china' || name === 'splash' || name === 'ride_bell')
    noiseInto(
      burst,
      rate,
      rng,
      [3500, 15000],
      name === 'ride_bell' ? 0.9 : name === 'crash' ? 3.2 : 2.6,
      name === 'crash' ? 0.07 : name === 'ride_bell' ? 0.025 : 0.045,
      0,
      0.002,
    )
  if (name === 'ride') {
    /** The stick "ping": a small cluster of clear partials over the wash. */
    for (const [f, a, t] of [
      [2630, 0.14, 0.16],
      [3170, 0.14, 0.15],
      [4020, 0.17, 0.13],
      [5230, 0.18, 0.12],
      [6610, 0.18, 0.11],
      [8170, 0.16, 0.09],
      [640, 0.05, 0.25],
    ] as const)
      partial(stick, rate, f * (1 + (rng() - 0.5) * 0.012), a, t, rng() * 2 * Math.PI)
  }
  if (name === 'ride_bell') {
    /** A bell is not a harmonic stack: uneven ratios, each split into a slowly beating pair. */
    for (const [f, a, t] of [
      [905, 0.42, 0.32],
      [1367, 0.36, 0.28],
      [1938, 0.46, 0.25],
      [2618, 0.36, 0.2],
      [3414, 0.34, 0.16],
      [4627, 0.3, 0.12],
      [6190, 0.22, 0.09],
    ] as const)
      for (const split of [1, 1.0071])
        partial(
          f > 2000 ? ring : stick,
          rate,
          f * split * (1 + (rng() - 0.5) * 0.008),
          a * (split > 1 ? 0.6 : 1),
          t,
          rng() * 2 * Math.PI,
        )
  }
  return { bands, wash, stick, burst, ring }
}
function mixPlate({ bands, wash, stick, burst, ring }: ReturnType<typeof plate>, layer: Layer) {
  const gains = [
    [1.2, 0.75, 0.42, 0.25],
    [1, 1, 1, 1],
    [0.9, 1.1, 1.45, 1.7],
  ][layer]!
  const hiss = [0.45, 1, 1.45][layer]!,
    click = [0.4, 1, 1.6][layer]!,
    bloom = [0.35, 1, 1.5][layer]!,
    shine = [0.2, 1, 2.1][layer]!
  const out = new Float32Array(wash.length)
  for (let i = 0; i < out.length; i++)
    out[i] =
      bands[0]![i]! * gains[0]! +
      bands[1]![i]! * gains[1]! +
      bands[2]![i]! * gains[2]! +
      bands[3]![i]! * gains[3]! +
      wash[i]! * hiss +
      stick[i]! * click +
      burst[i]! * bloom +
      ring[i]! * shine
  return out
}

/** Loudness of ghost, normal and accent relative to each other. */
const STEP = [0.42, 0.66, 1]
function finish(out: Float32Array) {
  /** Remove the last few ms of residue so a buffer never ends on a step. */
  const fade = Math.min(out.length, Math.round(out.length * 0.12))
  for (let i = 0; i < fade; i++) out[out.length - 1 - i]! *= i / fade
  return out
}
const energy = (out: Float32Array) => {
  let e = 0
  for (let i = 0; i < out.length; i++) e += out[i]! * out[i]!
  return e
}
const peak = (out: Float32Array) => {
  let p = 0
  for (let i = 0; i < out.length; i++) p = Math.max(p, Math.abs(out[i]!))
  return p
}
const scale = (out: Float32Array, k: number) => {
  for (let i = 0; i < out.length; i++) out[i]! *= k
}
/** Level by energy, not by peak (a brighter hit is spikier), then keep the tallest peak just below full scale. */
function level(layers: Float32Array[][]) {
  for (const takes of layers) for (const out of takes) scale(out, 1 / Math.sqrt(energy(out)))
  const room = 0.97 / Math.max(...layers.flatMap((takes, layer) => takes.map((out) => peak(out) * STEP[layer]!)))
  layers.forEach((takes, layer) => takes.forEach((out) => scale(out, STEP[layer]! * room)))
  return layers
}

/** Every strength and alternate take of one instrument: bank[layer][variant]. */
export function renderBank(name: Instrument, rate: number): Float32Array[][] {
  const count = name === 'snare' || name.endsWith('_hat') ? 3 : 2
  const takes = Array.from({ length: count }, (_, variant) => variant)
  const each = (voice: (layer: Layer, variant: number) => Float32Array) =>
    LAYERS.map((layer) => takes.map((v) => voice(layer, v)))
  let raw: Float32Array[][]
  if (hasVoice(cymbals, name)) {
    const plates = takes.map((v) => plate(name, v, rate))
    raw = each((layer, v) => mixPlate(plates[v]!, layer))
  } else if (name === 'snare') raw = each((layer, v) => snare(layer, v, rate))
  else if (hasVoice(hats, name)) raw = each((layer, v) => hat(name, layer, v, rate))
  else if (name === 'side_stick') raw = each((layer, v) => sideStick(layer, v, rate))
  else if (hasVoice(drums, name)) raw = each((layer, v) => drum(name, layer, v, rate))
  else throw new Error('unknown instrument ' + name)
  return level(raw.map((set) => set.map(finish)))
}
