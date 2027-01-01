export const INSTRUMENTS = ['kick', 'snare', 'side_stick', 'high_tom', 'mid_tom', 'floor_tom', 'closed_hat', 'pedal_hat', 'open_hat', 'ride', 'ride_bell', 'crash', 'china', 'splash'] as const
export type Instrument = (typeof INSTRUMENTS)[number]
export type Strength = 'ghost' | 'normal' | 'accent'
export type Hat = 'closed' | 'open' | 'pedal'
export type Hit = { instrument: string; grid_tick: number; subtick?: number; velocity?: number; ghost?: boolean; accent?: boolean; articulations?: readonly string[] }
export type Lit = { level: number; strength: Strength }
export type KitState = { lit: Partial<Record<Instrument, Lit>>; now: Instrument[]; next: Instrument[]; hat: Hat }

export const NAMES: Record<Instrument, string> = {
  crash: '크래시', splash: '스플래시', china: '차이나', ride: '라이드', ride_bell: '라이드 벨', closed_hat: '하이햇', open_hat: '열린 하이햇', pedal_hat: '페달 하이햇',
  snare: '스네어', side_stick: '림', high_tom: '스몰 탐', mid_tom: '미들 탐', floor_tom: '플로어 탐', kick: '킥',
}
const ORDER = Object.keys(NAMES)
const STRENGTH = ['ghost', 'normal', 'accent'] as const
const PEAK = [0.42, 0.74, 1] as const
const HATS: Partial<Record<Instrument, Hat>> = { closed_hat: 'closed', open_hat: 'open', pedal_hat: 'pedal' }
const HOLD = 0.035
const FADE = 0.17
const SAME = 1e-6
const ACCENTS = ['accent', 'strong-accent', '^']

/** 0은 고스트, 1은 보통, 2는 악센트다. */
export function hitLayer(hit: Hit): 0 | 1 | 2 {
  const velocity = hit.velocity ?? 80
  if (hit.ghost || velocity < 48) return 0
  return hit.accent || velocity >= 106 || hit.articulations?.some((a) => ACCENTS.includes(a)) ? 2 : 1
}

type Mark = { at: number; name: Instrument; layer: 0 | 1 | 2 }
const isInstrument = (name: string): name is Instrument => (INSTRUMENTS as readonly string[]).includes(name)
const timelines = new WeakMap<readonly Hit[], Mark[]>()
function timeline(events: readonly Hit[]): Mark[] {
  const known = timelines.get(events)
  if (known) return known
  const list = events.flatMap((hit) => (isInstrument(hit.instrument) ? [{ at: hit.grid_tick + (hit.subtick ?? 0) / 2, name: hit.instrument, layer: hitLayer(hit) }] : [])).sort((a, b) => a.at - b.at)
  timelines.set(events, list)
  return list
}

/** 긴 곡에서도 화면마다 처음부터 훑지 않도록 반씩 좁혀 찾는다. */
function countUntil(list: readonly Mark[], at: number): number {
  let low = 0
  let high = list.length
  while (low < high) {
    const mid = (low + high) >> 1
    if (list[mid]!.at <= at) low = mid + 1
    else high = mid
  }
  return low
}

/** 같은 위치면 언제나 같은 그림이다. start 이상 end 미만의 음만 본다. */
export function kitState(events: readonly Hit[], tick: number | null, secondsPerTick: number, start = 0, end = Infinity): KitState {
  const state: KitState = { lit: {}, now: [], next: [], hat: 'closed' }
  if (tick === null || !Number.isFinite(tick) || !(secondsPerTick > 0)) return state
  const list = timeline(events)
  const low = countUntil(list, tick + SAME)
  let soon = low
  while (soon < list.length && list[soon]!.at < start) soon++
  const coming = list[soon]
  if (coming && coming.at < end) for (let i = soon; i < list.length && list[i]!.at <= coming.at + SAME; i++) if (!state.next.includes(list[i]!.name)) state.next.push(list[i]!.name)
  const fresh: Mark[] = []
  let hat: Hat | undefined
  for (let i = low - 1; i >= 0 && list[i]!.at >= start; i--) {
    const hit = list[i]!
    if (hit.at >= end) continue
    hat ??= HATS[hit.name]
    if ((tick - hit.at) * secondsPerTick < FADE) fresh.unshift(hit)
    else if (hat) break
  }
  state.hat = hat ?? 'closed'
  const latest = fresh.at(-1)
  for (const hit of fresh) {
    const age = Math.max(0, (tick - hit.at) * secondsPerTick)
    const level = PEAK[hit.layer] * Math.min(1, (FADE - age) / (FADE - HOLD))
    if (level > (state.lit[hit.name]?.level ?? 0)) state.lit[hit.name] = { level, strength: STRENGTH[hit.layer] }
    if (latest && hit.at > latest.at - SAME && !state.now.includes(hit.name)) state.now.push(hit.name)
  }
  state.now.sort((a, b) => ORDER.indexOf(a) - ORDER.indexOf(b))
  return state
}

export type Extras = { china: boolean; splash: boolean }
/** 차이나와 스플래시는 그 곡에 나올 때만 그린다. */
export const kitExtras = (events: readonly Hit[]): Extras => ({ china: events.some((hit) => hit.instrument === 'china'), splash: events.some((hit) => hit.instrument === 'splash') })

export const KIT_SIZE = { min: 40, max: 100, step: 10, usual: 70, phone: 100 } as const
/** 저장된 값이 없거나 깨졌으면 보통 크기로 돌아간다. */
export function kitSize(value: unknown, usual: number = KIT_SIZE.usual): number {
  if (typeof value !== 'number' || !Number.isFinite(value)) return usual
  return Math.min(KIT_SIZE.max, Math.max(KIT_SIZE.min, Math.round(value / KIT_SIZE.step) * KIT_SIZE.step))
}
