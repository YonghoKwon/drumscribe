import { OnsetDetector, type DetectedOnset } from '../domain/live-engine'

type WorkletOnset = DetectedOnset & { lowShare: number; rawTime: number }
export type LiveWorkletMessage = { type: 'epoch'; time: number } | { type: 'onsets'; events: WorkletOnset[] }
export type LiveWorkletCommand =
  | { type: 'configure'; latencySeconds?: number; parameters?: { minimumFluxByBand?: readonly number[] } }
  | { type: 'click'; time: number }
  | { type: 'stop' }

declare const sampleRate: number
declare const currentTime: number
declare class AudioWorkletProcessor { readonly port: MessagePort }
declare function registerProcessor(name: string, processor: typeof AudioWorkletProcessor): void

class DrumOnsets extends AudioWorkletProcessor {
  private readonly detector = new OnsetDetector(sampleRate)
  private epoch = currentTime
  private active = true
  private latencySeconds = 0

  constructor() {
    super()
    this.port.onmessage = ({ data }: MessageEvent<LiveWorkletCommand>) => {
      if (data.type === 'configure') {
        const { latencySeconds } = data
        this.latencySeconds = latencySeconds !== undefined && Number.isFinite(latencySeconds) ? Math.max(0, Math.min(0.5, latencySeconds)) : 0
        const levels = data.parameters?.minimumFluxByBand
        if (Array.isArray(levels) && levels.length === 3 && levels.every((v: number) => Number.isFinite(v) && v > 0)) {
          this.detector.p.minimumFluxByBand = levels
        }
      }
      if (data.type === 'click') this.detector.excludeClick(data.time - this.epoch + this.latencySeconds)
      if (data.type === 'stop') this.active = false
    }
    this.port.postMessage({ type: 'epoch', time: this.epoch } satisfies LiveWorkletMessage)
  }

  process(inputs: Float32Array[][]) {
    if (!this.active) return false
    const channels = inputs[0] ?? []
    /** Anchor samples to the render clock, including gaps before the source connects. */
    const epoch = currentTime - this.detector.samples / sampleRate
    const shift = epoch - this.epoch
    if (Math.abs(shift) > 1e-9) {
      this.detector.clicks = this.detector.clicks.map((time) => time - shift)
      this.epoch = epoch
    }
    const mono = new Float32Array(channels[0]?.length || 128)
    for (const channel of channels) {
      for (let i = 0; i < mono.length; i++) mono[i]! += channel[i]! / channels.length
    }
    const events = this.detector.process(mono)
    if (events.length) {
      this.port.postMessage({
        type: 'onsets',
        events: events.map((event) => ({
          ...event,
          rawTime: event.time + this.epoch,
          time: event.time + this.epoch - this.latencySeconds,
          detectedAt: event.detectedAt + this.epoch,
        })),
      } satisfies LiveWorkletMessage)
    }
    return true
  }
}
registerProcessor('drum-onsets', DrumOnsets)
