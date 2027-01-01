import { readPref, writePref } from './prefs'
import type { Instrument } from '../domain/kit'

export type ScoreKind = 'pdf' | 'audio'
export type ScoreRow = {
  id: string; kind: ScoreKind; title: string; status: 'reading' | 'review' | 'changed' | 'failed' | 'ready'
  measure_count?: number | null; bpm?: number | null; progress?: number | null; error?: string | null
  review_count: number; question_count: number; job_id?: string | null; retry: boolean
  last_practice?: { date: string; ok_ratio: number | null } | null
}
export type PdfHit = {
  instrument: Instrument; tick: number; ghost?: boolean; accent?: boolean; flam?: boolean
  duration_quarters?: string; tremolo_slashes?: number
}
export type PdfBar = {
  number: number; time_signature: string; pickup_quarters?: string; page?: number | null
  source_rect?: [number, number, number, number] | null; hits: PdfHit[]; review: { reason: string }[]
}
export type PdfState = { title: string; revision: number; confirmed: boolean; practice_job_id?: string | null }
export type PdfScore = {
  state: PdfState
  score: { bpm: number; bars: PdfBar[]; pages: { page: number; width: number; height: number }[]; questions?: { answer?: string }[] }
}
export type AudioScore = {
  id: string; status: string; stage: string; progress?: number; title?: string; score_id?: string; source_type?: 'pdf'
  revision?: number; score_revision?: number; bpm: number; first_beat: number; duration: number; measure_count?: number
  notation_start?: number; notation_window?: { start: number; end: number }
}
type Grid = Pick<AudioScore, 'bpm' | 'first_beat' | 'notation_start'>
type PdfPatch = { measure: number; hits?: PdfHit[]; bpm?: number; time_signature?: string; reviewed: boolean }

export const scoreId = (value: unknown): value is string => typeof value === 'string' && /^[0-9a-f]{32}$/.test(value)
export const scoreUrl = (id: string) => `#/scores/${id}`
export const practiceUrl = (id: string) => `#/practice/${id}`
export const pdfAsset = (id: string, name: string) => `/api/scores/${id}/assets/${name}`
export const hasScore = (row: ScoreRow) => row.status !== 'reading' && row.status !== 'failed'
const itemPath = (kind: ScoreKind, id?: string) => `/api/${kind === 'pdf' ? 'scores' : 'jobs'}${id ? `/${id}` : ''}`

async function response(path: string, signal = AbortSignal.timeout(15000), body?: FormData | object) {
  const form = body instanceof FormData
  const result = await fetch(path, {
    signal, cache: 'no-store', method: body ? 'POST' : 'GET',
    headers: body && !form ? { 'Content-Type': 'application/json' } : undefined,
    body: form ? body : JSON.stringify(body),
  }).catch(() => { throw new Error('PC 연결을 확인해 주세요.') })
  if (result.ok) return result
  const data = await result.json().catch(() => null) as { detail?: string | { message?: string } } | null
  const detail = typeof data?.detail === 'string' ? data.detail : data?.detail?.message
  const fallback = result.status === 404 ? '악보를 찾을 수 없어요.'
    : result.status === 422 ? '파일이나 입력값을 확인해 주세요.' : 'PC에서 요청을 처리하지 못했어요.'
  throw new Error(detail && /[가-힣]/.test(detail) ? detail : fallback)
}

async function json<T>(path: string, signal?: AbortSignal, body?: FormData | object): Promise<T> {
  return await (await response(path, signal, body)).json() as T
}

export async function scoreLibrary(signal: AbortSignal) {
  const rows = await json<ScoreRow[]>('/api/library', signal)
  if (!Array.isArray(rows)) throw new Error('악보 목록을 읽지 못했어요.')
  return rows.filter(row => scoreId(row.id) && (row.kind === 'pdf' || row.kind === 'audio'))
}

export const pdfScore = (id: string, signal: AbortSignal) => json<PdfScore>(`${itemPath('pdf', id)}/score`, signal)
export const audioScore = (id: string, signal: AbortSignal) => json<AudioScore>(itemPath('audio', id), signal)
export const notationXml = async (path: string, signal: AbortSignal) => await (await response(path, signal)).text()
export const renameScore = (row: ScoreRow, title: string) => json<{ title: string }>(`${itemPath(row.kind, row.id)}/rename`, undefined, { title })
export const retryScore = (row: ScoreRow) => json(`${itemPath(row.kind, row.id)}/retry`, undefined, {})
export const confirmPdf = (id: string, revision: number) => json<PdfState>(`${itemPath('pdf', id)}/confirm`, undefined, { revision })
export const editPdf = (id: string, revision: number, patch: PdfPatch) => json<PdfState>(`${itemPath('pdf', id)}/edit`, undefined, { ...patch, revision, signature_scope: 'bar', drop_overflow: false })

export async function editAudio(job: AudioScore, grid: Grid) {
  const path = itemPath('audio', job.id)
  const latest = await audioScore(job.id, AbortSignal.timeout(15000))
  if (latest.revision !== job.revision) throw new Error('다른 창에서 먼저 수정했어요. 새 악보를 열어 확인해 주세요.')
  return await json<AudioScore>(`${path}/notation`, undefined, grid)
}

export async function uploadScore(kind: ScoreKind, file: File, mode: 'band' | 'drums') {
  if (!file.size) throw new Error('내용이 있는 파일을 골라 주세요.')
  const pdf = kind === 'pdf'
  const limit = pdf ? 20 : 128
  const allowed = pdf ? /\.pdf$/i : /\.(wav|mp3|m4a|mp4|flac|ogg|aac|webm)$/i
  if (!allowed.test(file.name)) throw new Error(pdf ? 'PDF 파일을 골라 주세요.' : '지원하는 음원 파일을 골라 주세요.')
  if (file.size > limit * 1024 * 1024) throw new Error(`파일은 ${limit}MB까지 올릴 수 있어요.`)
  const form = new FormData()
  form.set('file', file)
  if (!pdf) form.set('mode', mode)
  const reply = await json<{ id: string }>(itemPath(kind), AbortSignal.timeout(120000), form)
  if (!scoreId(reply.id)) throw new Error('접수 여부를 확인하지 못했어요. 악보 목록을 확인해 주세요.')
  return reply.id
}

export function pendingScore() {
  const value = readPref('scores.pending')
  return scoreId(value) ? value : null
}
export const rememberPendingScore = (id: string | null) => writePref('scores.pending', id)
