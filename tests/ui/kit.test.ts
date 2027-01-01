import { expect, test } from 'vitest'
import { INSTRUMENTS, KIT_SIZE, kitExtras, kitSize, kitState, NAMES, type Hit } from '../../src/domain/kit'
import { DEMO, DEMO_TICKS } from '../../src/domain/demo'

const old = (await import('../../frontend/drum-kit-view.mjs' as string)) as { kitState: (...a: unknown[]) => { lit: Record<string, { level: number; strength: string }>; now: string[]; next: string[]; hat: string } }
const voices = (await import('../../frontend/drum-voices.mjs' as string)) as { INSTRUMENTS: string[] }
const spt = 15 / 100

test('지금 앱과 악기 목록이 같다', () => {
  expect([...INSTRUMENTS]).toEqual(voices.INSTRUMENTS)
  for (const name of INSTRUMENTS) expect(NAMES[name]).toBeTruthy()
})

const every: Hit[] = INSTRUMENTS.flatMap((instrument, i) => [{ instrument, grid_tick: 3 * i, subtick: i % 2, velocity: 20 + i * 8 }, { instrument, grid_tick: 3 * i + 1, accent: i % 3 === 0, ghost: i % 4 === 1 }])
test.each([['모든 악기', every, 0, Infinity], ['반복 구간', every, 9, 30], ['예시 리듬', [...DEMO], 0, DEMO_TICKS]] as const)('%s: 어느 위치에서나 지금 앱과 같은 그림이다', (_, events, start, end) => {
  for (let tick = -1; tick < 46; tick += 0.05) {
    const was = old.kitState(events, tick, spt, start, end)
    const now = kitState(events, tick, spt, start, end)
    expect(now.now).toEqual(was.now)
    expect([...now.next].sort()).toEqual([...was.next].sort())
    expect(now.hat).toBe(was.hat)
    expect(Object.keys(now.lit).sort()).toEqual(Object.keys(was.lit).sort())
    for (const [name, lit] of Object.entries(now.lit)) {
      expect(lit.level).toBeCloseTo(was.lit[name]!.level, 9)
      expect(lit.strength).toBe(was.lit[name]!.strength)
    }
  }
})
test('멈추면 아무것도 켜지지 않는다', () => expect(kitState(every, null, spt)).toEqual({ lit: {}, now: [], next: [], hat: 'closed' }))

test.each([[null, KIT_SIZE.usual], ['90', KIT_SIZE.usual], [NaN, KIT_SIZE.usual], [5, 40], [400, 100], [74, 70], [80, 80]])('크기 %s는 %s가 된다', (from, to) => expect(kitSize(from)).toBe(to))
test('차이나와 스플래시는 곡에 있을 때만 그린다', () => {
  expect(kitExtras(DEMO)).toEqual({ china: false, splash: false })
  expect(kitExtras([{ instrument: 'china', grid_tick: 0 }])).toEqual({ china: true, splash: false })
})
