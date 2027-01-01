import { expect, test } from 'vitest'
import { barsOf } from '../../src/domain/practice'
import { beatsOf, sheetAt } from '../../src/domain/staff'

const hits = (...at: number[]) => at.map((tick) => ({ instrument: 'snare', grid_tick: Math.floor(tick), subtick: (tick % 1) * 2 }))
const first = (signature: string, ...at: number[]) => beatsOf(barsOf({ bpm: 100, measure_count: 1, time_signature: signature })[0]!, hits(...at))
const shape = (beat: ReturnType<typeof beatsOf>[number]) => beat.onsets.map((onset) => `${onset.beams}${onset.dot ? '.' : ''}`).join(' ')

test('박 안의 간격으로 꼬리 수와 점을 정한다', () => {
  const beats = first('4/4', 0, 4, 6, 8, 11, 12, 12.5, 13, 14)
  expect(beats.map(shape)).toEqual(['0', '1 1', '1. 2', '3 3 2 1'])
  expect(beats.every((beat) => !beat.tuplet && !beat.rests.length)).toBe(true)
})

test('셋잇단음표와 여섯잇단음표를 나누고 꼬리 수를 맞춘다', () => {
  const beats = first('4/4', 0, 4 / 3, 8 / 3, 4, 4 + 8 / 3, ...[0, 1, 2, 3, 4, 5].map((i) => 8 + i * 2 / 3), 12 + 4 / 3, 12 + 8 / 3)
  expect(beats.map((beat) => beat.tuplet)).toEqual([3, 3, 6, 3])
  expect(beats.map(shape)).toEqual(['1 1 1', '0 1', '2 2 2 2 2 2', '1 1'])
  expect(beats[3]!.rests).toEqual([{ at: 12, ticks: 2, dot: false }])
})

test('6/8박자는 여덟째 셋씩 묶고 빈 박은 점사분쉼표다', () => {
  expect(first('6/8', 0, 2, 4, 6, 10).map(shape)).toEqual(['1 1 1', '0 1'])
  expect(first('6/8', 0)[1]!.rests).toEqual([{ at: 6, ticks: 4, dot: true }])
  expect(first('3/4', 0, 2, 4, 6, 8, 10)).toHaveLength(3)
})

test('쉼표는 첫 타격 앞을 빈틈없이 채운다', () => {
  expect(first('4/4', 3)[0]!.rests.map((rest) => [rest.at, rest.ticks])).toEqual([[0, 2], [2, 1]])
  expect(first('4/4', 3)[2]!.rests).toEqual([{ at: 8, ticks: 4, dot: false }])
})

test('못갖춘마디는 짧은 박이 앞에 온다', () => {
  const bar = barsOf({ bpm: 100, bars: [{ ticks: 6 }] })[0]!
  expect(beatsOf(bar, hits(0, 2, 4)).map(shape)).toEqual(['1', '1 1'])
  const compound = barsOf({ bpm: 100, time_signature: '6/8', bars: [{ ticks: 8 }] })[0]!
  expect(beatsOf(compound, hits(0, 2, 4, 6)).map(shape)).toEqual(['1', '1 1 1'])
  expect(beatsOf(bar, hits(2, 2 + 4 / 3, 2 + 8 / 3))[1]).toMatchObject({ from: 2, tuplet: 3 })
  expect(first('7/8', 0, 2, 4, 6, 8, 10, 12).map(shape)).toEqual(['1 1', '1 1', '1 1', '1'])
})

test('지금 마디 자리는 그대로이고 지나간 줄만 앞으로 칠 마디로 바뀐다', () => {
  expect(sheetAt(5, 14, 5, 2, 3)).toEqual([[5, 6], [7, 8], [9, 10]])
  expect(sheetAt(5, 14, 7, 2, 3)).toEqual([[11, 12], [7, 8], [9, 10]])
  expect(sheetAt(5, 14, 14, 2, 3)).toEqual([[11, 12], [13, 14], [9, 10]])
  expect(sheetAt(3, 3, 3, 1, 2)).toEqual([[3]])
  expect(sheetAt(5, 7, 7, 1, 2, true)).toEqual([[7], [5]])
  for (const [perRow, rows] of [[1, 2], [2, 3]] as const) for (let last = 1; last <= 14; last++) for (let bar = 1; bar <= last; bar++) {
    const shown = sheetAt(1, last, bar, perRow, rows, true).flat()
    expect(shown).toContain(bar)
    expect(shown).toContain(bar % last + 1)
    expect(new Set(shown).size).toBe(shown.length)
  }
  for (let bar = 2; bar <= 9; bar++) for (const [perRow, rows] of [[1, 2], [2, 3]] as const) {
    const shown = sheetAt(2, 9, bar, perRow, rows).flat()
    expect(shown).toContain(bar)
    if (bar < 9) expect(shown).toContain(bar + 1)
    expect(new Set(shown).size).toBe(shown.length)
  }
})
