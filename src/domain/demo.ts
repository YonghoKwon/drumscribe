import type { Hit } from './kit'

const at = (instrument: string, ...ticks: number[]): Hit[] => ticks.map((grid_tick) => ({ instrument, grid_tick, velocity: 90 }))
/** 그림을 미리 보는 두 마디 예시. 한 마디는 16틱이다. */
export const DEMO_TICKS = 32
export const DEMO_BPM = 84
export const DEMO: readonly Hit[] = [
  ...at('crash', 0), ...at('closed_hat', 2, 4, 6, 8, 10, 12, 16, 18, 20), ...at('open_hat', 14),
  ...at('kick', 0, 6, 8, 16, 22), ...at('snare', 20), { instrument: 'snare', grid_tick: 4, accent: true }, { instrument: 'snare', grid_tick: 12, accent: true }, { instrument: 'snare', grid_tick: 9, ghost: true },
  ...at('ride', 22), ...at('high_tom', 24, 25), ...at('mid_tom', 26, 27), ...at('floor_tom', 28, 29, 30),
]
