import { barsOf, example, selectPart, type Choice, type Notation, type Selection } from '../domain/practice'
import type { Hit } from '../domain/kit'
import { readPref, writePref } from './prefs'

type RecordRow = { kind: string; job_id: string; practice_id: string; last_bpm: number }
type Card = { reason: string; practice_range: { start_bar: number; end_bar: number } }
type Outcome = { result?: { score_revision?: number; report?: { cards: Card[]; focus: string } } }
export type Take = { file: File; selection: Selection; id: string; mode: 'mic' | 'file'; startSeconds?: number; laps?: number }
export type Upload = { pending?: boolean; error?: string; result?: string; requestId?: string }
export const newId = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), n => n.toString(16).padStart(2, '0')).join('')
const validId = (id: string) => /^[0-9a-f]{32}$/.test(id)

async function request<T>(path: string, signal: AbortSignal, body?: FormData): Promise<T> {
  const response = await fetch(path, { signal, cache: 'no-store', method: body ? 'POST' : 'GET', body })
  if (!response.ok) throw new Error(response.status === 409 ? '악보가 바뀌었어요. 다시 불러와 주세요.' : '서버에서 요청을 처리하지 못했어요.')
  return await response.json() as T
}

export async function library(signal: AbortSignal) {
  const [rows, logs] = await Promise.all([
    request<Choice[]>('/api/practice-scores', signal),
    request<RecordRow[]>('/api/practice-log', signal).catch(() => [] as RecordRow[]),
  ])
  const choices = rows.filter(row => validId(row.id))
  const recent = logs.find(row => row.kind === 'practice' && validId(row.practice_id) && choices.some(choice => choice.id === row.job_id))
  const selected = choices.find(row => row.id === recent?.job_id) ?? choices.find(row => row.id === readPref('practice.score')) ?? choices[0]
  return { choices, recent, selected }
}

export async function loadSelection(row: Choice, signal: AbortSignal, recent?: RecordRow): Promise<Selection> {
  if (!row.id) return { score: example, part: selectPart(example) }
  const path = `/api/jobs/${row.id}`
  const [job, data, outcome] = await Promise.all([
    request<{ revision?: number; title?: string }>(path, signal),
    request<{ notation: Notation; events: Hit[] }>(path + '/events.json', signal),
    recent?.job_id === row.id ? request<Outcome>(path + '/practice/' + recent.practice_id, signal).catch(() => null) : null,
  ])
  if (!Array.isArray(data.events)) throw new Error('악보를 읽을 수 없어요.')
  const score = { ...row, title: row.title || job.title || '이전 악보', bars: barsOf(data.notation), events: data.events, revision: job.revision }
  const result = outcome?.result
  const card = result?.report?.cards[0]
  if (card && result.score_revision === score.revision) {
    const { start_bar, end_bar } = card.practice_range
    return { score, part: selectPart(score, start_bar, end_bar, recent?.last_bpm), reason: result.report?.focus || card.reason }
  }
  const saved = readPref('practice.' + row.id) as { revision?: number; first: number; last: number; bpm: number } | null
  const part = saved && saved.revision === score.revision ? selectPart(score, saved.first, saved.last, saved.bpm) : selectPart(score)
  return { score, part }
}

export function remember({ score, part }: Selection) {
  if (!score.id) return
  writePref('practice.score', score.id)
  writePref('practice.' + score.id, { ...part, revision: score.revision })
}

export async function submitTake(take: Take, previous?: string): Promise<Upload> {
  const { score, part } = take.selection
  if (!validId(score.id)) return { error: '저장된 악보를 선택해 주세요.' }
  const path = `/api/jobs/${score.id}/practice`
  let requestId = previous ?? take.id
  const accepted = () => ({ result: `#/records/${score.id}/${requestId}` })
  const failed = () => ({ requestId, error: '접수를 확인하지 못했어요. 녹음을 저장하거나 다시 보내 주세요.' })
  if (previous) {
    try {
      const response = await fetch(path + '/' + previous, { cache: 'no-store', signal: AbortSignal.timeout(12000) })
      if (response.ok) {
        const state = await response.json() as { status: string; stage: string }
        if (state.status !== 'failed' || state.stage !== 'uploading') return accepted()
        requestId = newId()
      } else if (response.status !== 404) return failed()
    } catch { return failed() }
  }
  const form = new FormData()
  form.set('file', take.file)
  form.set('request_id', requestId)
  form.set('start_bar', String(part.first))
  form.set('end_bar', String(part.last))
  form.set('start_bpm', String(part.bpm))
  if (take.startSeconds !== undefined) form.set('start_seconds', String(take.startSeconds))
  if (score.revision !== undefined) form.set('revision', String(score.revision))
  form.set('log', JSON.stringify({ mode: take.mode, laps: take.laps ?? 1, first_bpm: part.bpm, last_bpm: part.bpm, silent_ratio: null }))
  try {
    const reply = await request<{ id: string }>(path, AbortSignal.timeout(120000), form)
    return reply.id === requestId ? accepted() : failed()
  } catch { return failed() }
}
