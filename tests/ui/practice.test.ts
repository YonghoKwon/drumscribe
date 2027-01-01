import { expect, test } from 'vitest'
import { barsOf, CueHold, example, planFor, playedOut, selectPart } from '../../src/domain/practice'
import { Performance } from '../../src/domain/performance'
import type { Hit } from '../../src/domain/kit'

const old = await import('../../frontend/score-audio.mjs' as string) as {
  scoreSchedule(events: readonly Hit[], plan: unknown, start: number, end: number, play: (h: Hit, t: number) => void): (now: number) => void
}
const timing = await import('../../frontend/timing-engine.mjs' as string) as {
  BeatPlan: new (options: unknown) => { endTime: number; at(i: number): { time: number; strong: boolean } }
}

test('박자표와 템포 변화, 겹친 타격과 반 칸의 재생 시각이 기존 앱과 같다', () => {
  const bars = barsOf({ bpm: 100, bars: [{ ticks: 16 }, { ticks: 12, bpm: 80 }, { ticks: 14, bpm: 120 }] })
  const events = [0, 16, 17, 17, 27, 28, 36, 41, 42].map(grid_tick => ({ instrument: 'kick', grid_tick, subtick: 1 }))
  const score = { ...example, bars, events }
  const plan = planFor({ score, part: selectPart(score, 2, 3, 60) })
  const reference = new timing.BeatPlan({ startTime: 0, bars: [{ length: 12, bpm: 60 }, { length: 14, bpm: 90 }] })
  const hits: { hit: Hit; time: number }[] = []
  const pump = old.scoreSchedule(events, reference, 16, 42, (hit, time) => hits.push({ hit, time }))
  for (let time = 0; time < reference.endTime; time += 0.05) pump(time)
  expect(plan.notes).toEqual(hits)
  expect(plan.duration).toBeCloseTo(reference.endTime, 10)
  for (const [i, click] of plan.clicks.entries()) {
    expect(click.time).toBeCloseTo(reference.at(i).time, 10)
    expect(click.strong).toBe(reference.at(i).strong)
  }
})

test('판정이 바뀌어도 한 상태는 최소 1초 유지한다', () => {
  const hold = new CueHold()
  expect(hold.show(0, 'early')).toBe('early')
  expect(hold.show(0.999, 'late')).toBe('early')
  expect(hold.show(1, 'late')).toBe('late')
  expect(hold.show(1.999, 'ok')).toBe('late')
})

test('무음에서 BPM을 만들지 않고 늦은 타격의 위치를 표시한다', () => {
  const plan = planFor({ score: example, part: selectPart(example) })
  const tracking = new Performance(plan, false)
  expect(tracking.frame(0, 0).bpm).toBeNull()
  tracking.hit({ time: 0.045, family: 'kick' })
  expect(tracking.frame(0.065, 0).cue).toBe('late')
  expect(tracking.frame(0.1, 0).offsets[0]).toBeCloseTo(45)
  expect(new Performance(plan, false).frame(2, 0)).toMatchObject({ bpm: null, cue: 'waiting' })
})

test('잘못된 마디 범위와 악보를 처리한다', () => {
  expect(selectPart(example, -1, 999, 500)).toEqual({ first: 1, last: 2, bpm: 400 })
  expect(() => barsOf({ bpm: 120, bars: [{ ticks: 0 }] })).toThrow()
})

test('악보가 끝나고 조용해져야 끝내며, 늦은 연주와 못 들은 연주는 자르지 않는다', () => {
  const plan = planFor({ score: example, part: selectPart(example, 1, 2, 60) })
  expect(plan.duration).toBe(8)
  expect(playedOut(7.9, 1, plan)).toBe(false)
  expect(playedOut(11, 7.5, plan)).toBe(false)
  expect(playedOut(11.5, 7.5, plan)).toBe(true)
  expect(playedOut(20, 17, plan)).toBe(false)
  expect(playedOut(600, -Infinity, plan)).toBe(false)
  const sparse = planFor({ score: { ...example, events: [0, 30].map(grid_tick => ({ instrument: 'kick', grid_tick })) }, part: selectPart(example, 1, 2, 60) })
  expect(playedOut(9, 1, sparse)).toBe(false)
  expect(playedOut(12.5, 8.5, sparse)).toBe(true)
})
