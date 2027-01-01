import type { Hit, Instrument } from './kit'
import { atTick, type Bar } from './practice'

export type Onset = { at: number; hits: Hit[]; beams: number; dot: boolean }
export type Rest = { at: number; ticks: number; dot: boolean }
export type Beat = { onsets: Onset[]; rests: Rest[]; tuplet?: 3 | 6 }
const LENGTHS = [6, 4, 3, 2, 1.5, 1, 0.75, 0.5]
const BEAMS: Record<number, number> = { 6: 0, 4: 0, 3: 1, 2: 1, 1.5: 2, 1: 2, 0.75: 3, 0.5: 3 }
const DOTTED = [6, 3, 1.5, 0.75]
const near = (value: number) => Math.abs(value - Math.round(value)) < 0.02
const written = (ticks: number) => LENGTHS.find((length) => length <= ticks + 0.02) ?? 0.5
export const LINE: Record<Instrument, number> = {
  kick: 7, snare: 3, side_stick: 3, high_tom: 1, mid_tom: 2, floor_tom: 5, closed_hat: -1,
  pedal_hat: 9, open_hat: -1, ride: 0, ride_bell: 0, crash: -2, china: -2, splash: -2,
}

/** 한 박을 셋이나 여섯으로 나눈 타격인지 본다. 서른둘째 칸에 모두 맞으면 아니다. */
function tupletOf(places: number[]): 3 | 6 | undefined {
  if (places.every((place) => near(place * 2)) || !places.every((place) => near(place * 1.5))) return undefined
  return places.every((place) => near(place * 0.75)) ? 3 : 6
}

/** 한 마디를 박마다 나눠 꼬리와 쉼표를 정한다. 못갖춘마디는 뒤에서부터 박을 센다. 음은 다음 음이나 박 끝까지 이어지는 것으로 본다. */
export function beatsOf(bar: Bar, events: readonly Hit[]): Beat[] {
  const end = bar.tick + bar.ticks
  const pickup = bar.number === 1 ? bar.ticks % bar.beat : 0
  const beats: Beat[] = []
  for (let from = bar.tick, until; from < end - 0.02; from = until) {
    until = Math.min(end, from + (from === bar.tick && pickup ? pickup : bar.beat))
    const groups = new Map<number, Hit[]>()
    for (const hit of events) {
      const at = atTick(hit)
      if (at >= from - 1e-6 && at < until - 1e-6) groups.set(at, [...(groups.get(at) ?? []), hit])
    }
    const times = [...groups.keys()].sort((a, b) => a - b)
    const tuplet = bar.beat === 4 && until - from === 4 ? tupletOf(times.map((at) => at - from)) : undefined
    const stretch = tuplet ? 1.5 : 1
    const onsets = times.map((at, i) => {
      const length = written(((times[i + 1] ?? until) - at) * stretch)
      return { at, hits: groups.get(at)!, beams: BEAMS[length]!, dot: DOTTED.includes(length) }
    })
    const rests: Rest[] = []
    const first = times[0] ?? until
    for (let at = from; (first - at) * stretch > 0.48;) {
      const length = (first - at) * stretch
      const ticks = times.length ? written(length) : written(until - from)
      const plain = times.length && DOTTED.includes(ticks) ? ticks / 1.5 : ticks
      rests.push({ at, ticks: DOTTED.includes(plain) ? plain / 1.5 : plain, dot: DOTTED.includes(plain) })
      at += plain / stretch
    }
    beats.push({ onsets, rests, ...(tuplet && { tuplet }) })
  }
  return beats
}

/** 악보를 몇 마디씩 묶어 자리마다 하나를 보인다. 지나간 자리는 곧바로 앞으로 칠 묶음으로 바뀐다. 반복할 때 끝의 다음은 처음이다. */
export function sheetAt(first: number, last: number, current: number, perRow: number, rows: number, loop = false): number[][] {
  const page = Math.floor((current - first) / perRow)
  const pages = Math.ceil((last - first + 1) / perRow)
  return Array.from({ length: Math.min(rows, pages) }, (_, slot) => {
    const ahead = page + ((slot - page) % rows + rows) % rows
    const shown = ahead < pages ? ahead : loop ? ahead % pages : ahead - rows
    return Array.from({ length: perRow }, (_, i) => first + shown * perRow + i).filter((bar) => bar <= last)
  })
}
