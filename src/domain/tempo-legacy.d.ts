declare module '*tempo-follow.mjs' {
  export class TempoFollower {
    constructor(options: { target: number | null; clickStart: number | null })
    hit(onset: { time: number; strength: number; family: string; lowShare: number }): void
    snapshot(now: number): import('./tempo').TempoReading
  }
}

declare module '*timing-engine.mjs' {
  export class BeatPlan {
    constructor(options: { bpm: number; startTime: number; leadBars: number; barBeats: number })
    readonly first: number
  }
  export class ClickScheduler {
    constructor(context: AudioContext, plan: BeatPlan, exclude: (time: number) => void)
    pump(): void
    stop(): void
  }
}

declare module '*beat-report.mjs' {
  type TempoReport = import('./tempo').TempoReport
  export const MAX_SECONDS: number
  export function clockText(seconds: number): string
  export function joinBlocks(blocks: { time: number; samples: Float32Array }[], rate: number): Float32Array
  export function encodeWav(samples: Float32Array, rate: number): ArrayBuffer
  export function logEntry(report: TempoReport, title: string, recordingId: string | null): object
  export function chart(report: TempoReport, width: number, height: number): {
    lines: string[]
    bands: string[]
    spots: { x: number; width: number; direction: string }[]
    ticks: { bpm: number; y: number }[]
    begin: number
    end: number
    top: number
    bottom: number
  }
}
