export type TempoSettings = {
  target: number | null
  meter: number
  click: boolean
  scoreId?: string
  title: string
  factor?: number
  countIn?: 'auto' | 'played' | 'count'
  nearTarget?: boolean
  band?: boolean
  startBar?: number
}

export type TempoTake = { id: string; file?: File; settings: TempoSettings }
export type TempoPoint = { time: number; bpm: number }

export type TempoReading = {
  bpm: number | null
  reference: number | null
  referenceKind: 'target' | 'own' | 'pending'
  label: string
  state: string
  resting: boolean
  steadyLabel: string
  clickOffsetMs: number | null
}

export type TempoFrame = TempoReading & { elapsed: number; trace: readonly TempoPoint[] }

export type TempoReport = {
  state: 'ok'
  message: string
  target: number | null
  reference: number
  reference_kind: 'target' | 'own' | 'score'
  bpm_average: number
  keep: { ratio: number; percent: number; label: string }
  even: { ms: number; label: string }
  trend: { first_bpm: number; last_bpm: number; label: string }
  curve: (TempoPoint & { segment: number; ref?: number })[]
  spots: { start: number; end: number; direction: string; label: string }[]
  score?: { state: string; title: string; message: string } | null
}

export type TempoAnalysis = {
  report: TempoReport
  file?: File
  recordingId?: string
  title: string
}

export const TEMPO_AUDIO_ACCEPT = 'audio/*,.wav,.flac,.mp3,.m4a,.mp4,.webm,.ogg,.aac'
export const TEMPO_WINDOW = 30

export function tempoTone(frame: TempoReading) {
  if (frame.resting) return 'wait'
  if (frame.state === 'good') return 'good'
  if (frame.state.endsWith('_fast')) return 'early'
  if (frame.state.endsWith('_slow')) return 'late'
  return 'wait'
}
