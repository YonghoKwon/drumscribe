import { random, renderBank } from '../domain/drum-voices'
import { hitLayer, INSTRUMENTS, type Hit, type Instrument } from '../domain/kit'

export type KitPlayer = {
  (hit: Hit, time: number, bus?: AudioNode): void
  connectBus?: (bus: AudioNode) => void
}

type SimpleVoice = readonly [number, number, 'sine' | 'triangle', number]
  | readonly [number, number, 'highpass' | 'bandpass', number?]
const simple: Record<Instrument, SimpleVoice> = {
  kick: [145, 0.22, 'sine', 43],
  snare: [1800, 0.14, 'bandpass', 180],
  side_stick: [850, 0.037, 'triangle', 520],
  high_tom: [260, 0.19, 'sine', 155],
  mid_tom: [205, 0.24, 'sine', 116],
  floor_tom: [155, 0.30, 'sine', 78],
  closed_hat: [8500, 0.055, 'highpass'],
  open_hat: [6900, 0.36, 'highpass'],
  pedal_hat: [7000, 0.075, 'highpass'],
  crash: [3800, 0.75, 'highpass'],
  ride: [4800, 0.41, 'bandpass', 830],
  ride_bell: [1250, 0.31, 'triangle', 940],
  china: [2700, 0.53, 'highpass'],
  splash: [5900, 0.25, 'highpass'],
}
const balance: Record<Instrument, number> = {
  kick: 1, snare: 1, side_stick: 1.05, high_tom: 0.78, mid_tom: 0.76, floor_tom: 0.74,
  closed_hat: 0.44, pedal_hat: 0.38, open_hat: 0.40, ride: 0.62, ride_bell: 0.56, crash: 0.86, china: 0.76, splash: 0.74,
}
const instrumentSet: ReadonlySet<string> = new Set(INSTRUMENTS)
const isInstrument = (name: string): name is Instrument => instrumentSet.has(name)

function prepareSimple(ctx: AudioContext, output: AudioNode): KitPlayer {
  const noise = ctx.createBuffer(1, ctx.sampleRate, ctx.sampleRate)
  const samples = noise.getChannelData(0)
  for (let index = 0; index < samples.length; index++) samples[index] = Math.random() * 2 - 1

  return (hit, time, bus = output) => {
    if (!isInstrument(hit.instrument)) return
    const [frequency, duration, type, end] = simple[hit.instrument]
    const accented = hit.accent || hit.articulations?.some((mark) => ['accent', 'strong-accent', '^'].includes(mark))
    let level = Math.max(0.04, Math.min(0.85, (hit.velocity ?? 80) / 127))
    if (hit.ghost) level *= 0.35
    else if (accented) level = 1

    function voice(source: AudioScheduledSourceNode, destination: AudioNode, volume: number) {
      const gain = ctx.createGain()
      gain.gain.setValueAtTime(Math.max(0.0002, volume * level), time)
      gain.gain.exponentialRampToValueAtTime(0.0001, time + duration)
      destination.connect(gain).connect(bus)
      source.start(time)
      source.stop(time + duration)
    }

    const filtered = type === 'highpass' || type === 'bandpass'
    if (filtered) {
      const source = ctx.createBufferSource()
      const filter = ctx.createBiquadFilter()
      source.buffer = noise
      filter.type = type
      filter.frequency.value = frequency
      source.connect(filter)
      voice(source, filter, 0.5)
    }
    if (!end) return
    const osc = ctx.createOscillator()
    osc.type = filtered ? 'sine' : type
    osc.frequency.setValueAtTime(filtered ? end : frequency, time)
    osc.frequency.exponentialRampToValueAtTime(end, time + duration * 0.7)
    voice(osc, osc, 0.4)
  }
}

type SampleBank = AudioBuffer[][]
const banks = new Map<string, SampleBank>()

async function load(ctx: AudioContext, instruments: readonly string[]) {
  const bank = new Map<Instrument, SampleBank>()
  for (const name of new Set(instruments)) {
    if (!isInstrument(name)) continue
    const key = ctx.sampleRate + '/' + name
    if (!banks.has(key)) {
      /** Yield between instruments so rendering a full kit leaves the page responsive. */
      await new Promise<void>((resolve) => setTimeout(resolve, 0))
      if (!banks.has(key)) {
        const layers = renderBank(name, ctx.sampleRate)
        banks.set(key, layers.map((takes) => takes.map((samples) => {
          const buffer = ctx.createBuffer(1, samples.length, ctx.sampleRate)
          buffer.getChannelData(0).set(samples)
          return buffer
        })))
      }
    }
    bank.set(name, banks.get(key)!)
  }
  return bank
}

export async function prepareKit(
  ctx: AudioContext,
  output: AudioNode,
  kind: 'simple' | 'acoustic',
  instruments: readonly string[],
): Promise<KitPlayer> {
  if (kind === 'simple') return prepareSimple(ctx, output)
  const bank = await load(ctx, instruments)
  const rate = ctx.sampleRate
  const master = ctx.createDynamicsCompressor()
  master.threshold.value = -26
  master.knee.value = 6
  master.ratio.value = 6
  master.attack.value = 0.003
  master.release.value = 0.12
  const makeup = ctx.createGain()
  makeup.gain.value = 2.55
  const limiter = ctx.createWaveShaper()
  limiter.curve = Float32Array.from({ length: 2049 }, (_, index) => 0.97 * Math.tanh((index / 1024 - 1) * 1.25))
  master.connect(makeup).connect(limiter).connect(output)

  const room = ctx.createConvolver()
  const wet = ctx.createGain()
  const impulse = ctx.createBuffer(2, Math.ceil(rate * 0.12), rate)
  for (let channel = 0; channel < 2; channel++) {
    const data = impulse.getChannelData(channel)
    const rng = random(101 + channel)
    for (let index = Math.ceil(rate * 0.009); index < data.length; index++) {
      data[index] = (rng() * 2 - 1) * Math.exp(-8 * index / data.length)
    }
  }
  room.buffer = impulse
  wet.gain.value = 0.13
  room.connect(wet).connect(master)

  const turn = new Map<string, number>()
  const jitter = random(7)
  const levels = [0.42, 0.66, 0.86] as const
  let openHat: GainNode | undefined
  const play: KitPlayer = (hit, time, bus) => {
    if (!isInstrument(hit.instrument)) return
    const layer = hitLayer(hit)
    const takes = bank.get(hit.instrument)?.[layer]
    if (!takes) return
    const slot = hit.instrument + layer
    const count = turn.get(slot) ?? 0
    turn.set(slot, count + 1)
    const source = ctx.createBufferSource()
    const gain = ctx.createGain()
    source.buffer = takes[count % takes.length]!
    source.playbackRate.value = 0.994 + jitter() * 0.012
    gain.gain.value = levels[layer] * balance[hit.instrument] * Math.max(0.45, Math.min(1.05, (hit.velocity ?? 80) / 88))
    source.connect(gain)
    if (bus) gain.connect(bus)
    else {
      gain.connect(master)
      gain.connect(room)
    }
    if (openHat && ['closed_hat', 'pedal_hat', 'open_hat'].includes(hit.instrument)) {
      openHat.gain.setTargetAtTime(0, time, 0.006)
      openHat = undefined
    }
    if (hit.instrument === 'open_hat') openHat = gain
    source.onended = () => {
      source.disconnect()
      gain.disconnect()
    }
    source.start(time)
  }
  play.connectBus = (bus) => {
    bus.connect(master)
    bus.connect(room)
  }
  return play
}
