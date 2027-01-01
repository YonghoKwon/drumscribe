import { timeout } from './timeout'
import { barsOf, type Notation } from '../domain/practice'

type RecordBase = { id: string; date: string; title: string }
type Range = { start_bar: number; end_bar: number }
type MeasureState = 'ok' | 'early' | 'late' | 'missed' | 'rest' | 'unclear' | 'not_played'
type Issue = 'early' | 'late' | 'missed'
export type Recommendation = Range & { status: Issue; reason: string; practice_range: Range }

export type PracticeReport = Range & {
  headline: string
  focus: string
  played_bpm: number
  target_bpm: number
  ok_ratio: number | null
  counts: Record<Issue | 'ok', number>
  excluded_measures: number
  ended_early: boolean
  last_played_bar: number | null
  measures?: { bar: number; state: MeasureState }[]
  cards?: Recommendation[]
}

export type PracticeStatus = {
  title?: string
  status: 'uploading' | 'queued' | 'running' | 'done' | 'failed'
  stage: string
  progress: number
  start_bar?: number
  end_bar?: number
  start_bpm?: number
  result?: { score_revision?: number; report: PracticeReport }
}

type PracticeRecord = RecordBase & Range & {
  kind: 'practice'
  job_id: string
  practice_id: string
  ok_ratio: number | null
  laps: number
  first_bpm: number
  last_bpm: number
}

export type BeatRecord = RecordBase & {
  kind: 'analysis'
  recording_id?: string | null
  target_bpm?: number | null
  bpm_average: number
  keep_ratio: number
  even_label: string
  even_ms: number
  trend_label: string
  spots: string[]
  report: {
    reference?: number
    curve?: { time: number; bpm: number; segment: number; ref?: number }[]
    trend?: { first_bpm: number; last_bpm: number }
  }
}

type LegacyRecord = RecordBase & Range & {
  kind?: undefined
  screen: 'beat' | 'live'
  target_bpm: number
  ok_ratio: number
  mean_ms: number
  tempo_start: number
  tempo_end: number
  silent_ratio?: number | null
}

type Recording = {
  id: string
  date: string
  name: string
  settings: { title?: string }
}

type RecordingRecord = RecordBase & { kind: 'recording'; name: string }
export type PracticeLog = PracticeRecord | BeatRecord | LegacyRecord | RecordingRecord
export type History = { rows: PracticeLog[]; sounds: Set<string>; soundsUnavailable: boolean }
export const isRecordId = (id: string) => /^[a-f0-9]{32}$/.test(id)
const logPath = '/api/practice-log'
const recordingPath = '/api/practice-recordings'

async function get<T>(path: string, signal: AbortSignal): Promise<T> {
  const response = await fetch(path, { cache: 'no-store', signal: timeout(signal, 12000) })
  if (!response.ok) {
    throw new Error(response.status === 404 ? '저장된 결과를 찾을 수 없어요.' : 'PC 서버에서 자료를 불러오지 못했어요.')
  }
  return await response.json() as T
}

export async function getHistory(signal: AbortSignal): Promise<History> {
  const [rows, recordings] = await Promise.all([
    get<Exclude<PracticeLog, RecordingRecord>[]>(logPath, signal),
    get<Recording[]>(recordingPath, signal).catch(() => null),
  ])
  const named = new Set(rows.flatMap(row => row.kind === 'analysis' && row.recording_id ? [row.recording_id] : []))
  const alone = (recordings ?? []).filter(row => !named.has(row.id)).map(({ id, date, name, settings }): RecordingRecord =>
    ({ id, date, name, kind: 'recording', title: settings.title || '악보 없이' }))
  return {
    rows: [...rows, ...alone].sort((a, b) => Date.parse(b.date) - Date.parse(a.date)),
    sounds: new Set((recordings ?? []).map(row => row.id)),
    soundsUnavailable: recordings === null,
  }
}

export function deleteEntry(row: PracticeLog) {
  const base = row.kind === 'recording' ? recordingPath : logPath
  const query = row.kind === 'practice' ? '?job_id=' + encodeURIComponent(row.job_id) : ''
  return fetch(base + '/' + encodeURIComponent(row.id) + query, {
    method: 'DELETE', signal: AbortSignal.timeout(12000),
  }).then(response => {
    if (!response.ok && response.status !== 404) throw new Error('기록을 삭제하지 못했어요. 다시 시도해 주세요.')
  })
}

export function getPracticeResult(job: string, practice: string, signal: AbortSignal) {
  return get<PracticeStatus>(`/api/jobs/${job}/practice/${practice}`, signal)
}

export async function getReplayScore(job: string, signal: AbortSignal) {
  const path = '/api/jobs/' + job
  const [state, score] = await Promise.all([
    get<{ title?: string; revision?: number }>(path, signal),
    get<{ notation: Notation }>(path + '/events.json', signal),
  ])
  return { ...state, bars: barsOf(score.notation) }
}

export const recordedSound = (id: string) => `${recordingPath}/${id}/audio`
