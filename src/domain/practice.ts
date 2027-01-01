import { DEMO, DEMO_BPM } from './demo'
import { INSTRUMENTS, type Hit } from './kit'

export type Choice = { id: string; title: string; kind: string }
/** beat는 음표 꼬리를 묶는 한 박의 길이다. 6/8처럼 셋으로 나뉘는 박자는 6, 나머지는 4다. lead는 못갖춘마디의 짧은 첫 박이다. */
export type Bar = { number: number; tick: number; ticks: number; bpm: number; beat: number; lead: number }
export type Score = Choice & { revision?: number; bars: Bar[]; events: readonly Hit[] }
export type Part = { first: number; last: number; bpm: number }
export type Selection = { score: Score; part: Part; reason?: string }
export type Mode = 'mic' | 'listen' | 'file'
export type Cue = 'ready' | 'listen' | 'waiting' | 'ok' | 'early' | 'late' | 'missed' | 'lost' | 'end'
export type Frame = { tick: number; bar: number; target: number; bpm: number | null; cue: Cue; count: number; offsets: number[]; lap?: number; heard?: boolean }
export type Notation = { bpm: number; measure_count?: number; time_signature?: string; bars?: { ticks: number; bpm?: number }[] }
export const atTick = (hit: Hit) => hit.grid_tick + (hit.subtick ?? 0) / 2

export function barsOf(notation: Notation): Bar[] {
  const [top, bottom] = (notation.time_signature ?? '4/4').split('/').map(Number)
  const count = notation.bars?.length || notation.measure_count
  if (!count || !Number.isInteger(count) || count < 1 || count > 10000) throw new Error('마디 수를 확인해 주세요.')
  const compound = bottom === 8 && top! > 3 && top! % 3 === 0
  let tick = 0
  return Array.from({ length: count }, (_, index) => {
    const source = notation.bars?.[index]
    const ticks = source?.ticks ?? top! * 16 / bottom!
    const bpm = source?.bpm ?? notation.bpm
    if (!Number.isFinite(ticks) || ticks <= 0 || ticks > 1024 || !Number.isFinite(bpm) || bpm < 20 || bpm > 400) throw new Error('악보의 박자표와 BPM을 확인해 주세요.')
    const pickup = index === 0 && ticks < top! * 16 / bottom!
    const beat = compound && (pickup || ticks % 6 === 0) ? 6 : 4
    const bar = { number: index + 1, tick, ticks, bpm, beat, lead: pickup ? ticks % beat : 0 }
    tick += ticks
    return bar
  })
}

export const example: Score = { id: '', title: '예시 리듬', kind: '연습용', events: DEMO, bars: barsOf({ bpm: DEMO_BPM, measure_count: 2 }) }

export function selectPart(score: Score, first = 1, last = score.bars.length, bpm?: number): Part {
  first = Math.max(1, Math.min(score.bars.length, Math.round(first) || 1))
  last = Math.max(first, Math.min(score.bars.length, Math.round(last) || first))
  const speed = bpm && Number.isFinite(bpm) ? bpm : score.bars[first - 1]!.bpm
  return { first, last, bpm: Math.min(400, Math.max(20, speed)) }
}

/** 악보가 끝난 뒤 한 마디(적어도 2.5초) 동안 조용하면 다 친 것이다. 마지막 타격을 아직 못 들었으면 악보의 가장 긴 쉼만큼 더 기다리고, 들은 소리가 없으면 스스로 끝내지 않는다. */
export function playedOut(time: number, heard: number, { bars, duration, notes }: { bars: readonly Bar[]; duration: number; notes: readonly { time: number }[] }) {
  const last = bars.at(-1)!
  const rest = notes.reduce((longest, note, i) => Math.max(longest, note.time - (notes[i - 1]?.time ?? note.time)), 0)
  const quiet = Math.max(2.5, last.ticks * 15 / last.bpm) + (heard < (notes.at(-1)?.time ?? 0) - 0.25 ? rest : 0)
  return time >= duration && heard > -Infinity && time - heard >= quiet
}

export function planFor({ score, part }: Selection) {
  const first = score.bars[part.first - 1]!
  const tempo = part.bpm / first.bpm
  let duration = 0
  const bars = score.bars.slice(part.first - 1, part.last).map(bar => {
    const bpm = Math.max(20, Math.min(400, bar.bpm * tempo))
    const entry = { ...bar, bpm, time: duration }
    duration += bar.ticks * 15 / bpm
    return entry
  })
  const final = bars.at(-1)!
  const end = final.tick + final.ticks
  const unique = new Map<string, Hit>()
  for (const hit of score.events) {
    const tick = atTick(hit)
    if (tick >= first.tick && tick < end && INSTRUMENTS.some(name => name === hit.instrument)) unique.set(`${tick}:${hit.instrument}`, hit)
  }
  const events = [...unique.values()].sort((a, b) => atTick(a) - atTick(b))
  let index = 0
  const notes = events.map(hit => {
    const tick = atTick(hit)
    while (bars[index + 1] && bars[index + 1]!.tick <= tick) index++
    const bar = bars[index]!
    return { hit, time: bar.time + (tick - bar.tick) * 15 / bar.bpm }
  })
  const clicks = bars.flatMap(bar => Array.from({ length: Math.ceil(bar.ticks / 4) }, (_, beat) => ({
    time: bar.time + beat * 60 / bar.bpm, strong: beat === 0,
  })))
  return { bars, events, notes, clicks, duration, end, first }
}

export class CueHold {
  private until = -Infinity
  private value: Cue = 'waiting'
  show(now: number, next: Cue): Cue {
    if (now >= this.until && this.value !== next) {
      this.value = next
      this.until = now + 1
    }
    return this.value
  }
}
