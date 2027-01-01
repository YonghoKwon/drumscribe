import { timeout } from './timeout'
import { logEntry } from '../../frontend/beat-report.mjs'
import type { TempoAnalysis, TempoReport, TempoTake } from '../domain/tempo'

export type TempoRequest = (url: string, options?: RequestInit) => Promise<Response>
export const tempoRequest: TempoRequest = (url, options) => fetch(url, options)

type Receipt = { status_url: string; recording_id?: string | null }
type Run = {
  status: 'queued' | 'running' | 'failed' | 'done'
  stage?: string
  message?: string
  error?: string
  result?: TempoReport | { state: 'too_short'; message: string }
}
type LogRow = { id: string; title: string; kind?: string; recording_id?: string; report?: TempoReport }
type ScoreChoice = { id: string; title: string }
type StoredRecording = { name: string; settings: {
  title?: string; target?: number; beats_per_bar?: number; score_id?: string; beat_factor?: number
  count_in?: 'auto' | 'played' | 'count'; near_target?: boolean; with_band?: boolean; start_bar?: number
} }

const PC_ID = /^[0-9a-f]{32}$/

export const tempoAudioUrl = (id: string) => `/api/practice-recordings/${id}/audio`

export async function tempoScores(request: TempoRequest, signal: AbortSignal): Promise<ScoreChoice[]> {
  const response = await request('/api/practice-scores', { signal: timeout(signal, 12000), cache: 'no-store' })
  if (!response.ok) throw new Error('악보 목록을 불러오지 못했어요.')
  const rows = await response.json() as ScoreChoice[]
  return rows.filter(row => PC_ID.test(row.id) && typeof row.title === 'string')
}

export async function openTempoRecord(request: TempoRequest, id: string, signal: AbortSignal): Promise<TempoAnalysis> {
  if (!PC_ID.test(id)) throw new Error('박자 기록을 찾을 수 없어요.')
  const response = await request('/api/practice-log', { signal: timeout(signal, 12000), cache: 'no-store' })
  if (!response.ok) throw new Error('박자 기록을 읽지 못했어요.')
  const rows = await response.json() as LogRow[]
  const row = rows.find(item => item.id === id && item.kind === 'analysis')
  if (!row?.report || row.report.state !== 'ok') throw new Error('박자 기록을 찾을 수 없어요.')
  return { title: row.title, report: row.report, recordingId: row.recording_id && PC_ID.test(row.recording_id) ? row.recording_id : undefined }
}

export async function openTempoRecording(request: TempoRequest, id: string, signal: AbortSignal): Promise<TempoTake> {
  if (!PC_ID.test(id)) throw new Error('녹음을 찾을 수 없어요.')
  const response = await request('/api/practice-recordings/' + id, { signal: timeout(signal, 12000), cache: 'no-store' })
  if (!response.ok) throw new Error('보관한 녹음을 읽지 못했어요.')
  const { settings, name } = await response.json() as StoredRecording
  return { id, settings: {
    title: settings.title || name, target: settings.target ?? null, meter: settings.beats_per_bar ?? 4,
    scoreId: settings.score_id || undefined, click: false, factor: settings.beat_factor, countIn: settings.count_in,
    nearTarget: settings.near_target, band: settings.with_band, startBar: settings.start_bar || undefined,
  } }
}

export class TempoRequestError extends Error {
  constructor(public status: number, message: string) { super(message) }
}

function uploadError(status: number): string {
  switch (status) {
    case 404: return '선택한 악보를 찾지 못했어요. 다시 분석하면 악보 없이 점검해요.'
    case 410: return '보관한 녹음이 남아 있지 않아요. PC에는 최근 녹음 5개가 보관돼요.'
    case 413: return '파일이 너무 커요. 128MB까지 분석할 수 있어요.'
    case 415: return '이 파일 형식은 분석할 수 없어요. WAV, MP3, M4A로 다시 해 보세요.'
    case 422: return '녹음이나 목표 BPM을 확인해 주세요.'
    case 429: return '다른 분석이 밀려 있어요. 잠시 뒤 다시 분석해 주세요.'
    default: return '녹음을 보내지 못했어요.'
  }
}

export async function sendTempoTake(request: TempoRequest, take: TempoTake, keeps: boolean, signal: AbortSignal): Promise<Receipt> {
  const { title, target, meter, scoreId, factor, countIn, nearTarget, band, startBar } = take.settings
  const body = new FormData()
  if (take.file) body.set('file', take.file)
  body.set('keep_recording', String(keeps))
  if (keeps) body.set('recording_id', take.id)
  body.set('title', title.slice(0, 240))
  if (target !== null) body.set('target', String(target))
  if (scoreId) body.set('score_id', scoreId)
  body.set('beats_per_bar', String(meter))
  body.set('beat_factor', String(factor ?? 1))
  body.set('count_in', countIn ?? 'auto')
  if (nearTarget) body.set('near_target', 'true')
  if (band) body.set('with_band', 'true')
  if (startBar) body.set('start_bar', String(startBar))
  const response = await request('/api/beat-check', { method: 'POST', body, signal: timeout(signal, 120000) })
  if (!response.ok) throw new TempoRequestError(response.status, uploadError(response.status))
  const receipt = await response.json() as Receipt
  if (!/^\/api\/beat-check\/[a-f0-9-]{32,36}$/.test(receipt.status_url)) throw new Error('분석 접수를 확인하지 못했어요.')
  return receipt
}

export async function readTempoRun(request: TempoRequest, receipt: Receipt, signal: AbortSignal): Promise<Run> {
  const response = await request(receipt.status_url, { signal: timeout(signal, 12000), cache: 'no-store' })
  if (!response.ok) throw new Error('분석이 중간에 끊겼어요. 다시 분석해 주세요.')
  return await response.json() as Run
}

export async function saveTempoRecord(request: TempoRequest, analysis: TempoAnalysis, signal: AbortSignal) {
  const body = JSON.stringify(logEntry(analysis.report, analysis.title.slice(0, 240), analysis.recordingId ?? null))
  const response = await request('/api/practice-log', {
    method: 'POST', signal: timeout(signal, 12000), headers: { 'Content-Type': 'application/json' }, body,
  })
  if (!response.ok) throw new Error('박자 기록을 저장하지 못했어요.')
}
