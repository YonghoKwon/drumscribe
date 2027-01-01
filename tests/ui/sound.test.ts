import { expect, test } from 'vitest'
import { scheduleClick } from '../../src/audio/click'
import { renderBank } from '../../src/domain/drum-voices'
import { INSTRUMENTS } from '../../src/domain/kit'

const legacyVoices = (await import('../../frontend/drum-voices.mjs' as string)) as {
  renderBank(name: string, rate: number): Float32Array[][]
}
const legacyTiming = (await import('../../frontend/timing-engine.mjs' as string)) as {
  scheduleClick: typeof scheduleClick
}

test.each([44100, 48000])('%i Hz에서 드럼 합성의 모든 샘플이 기존과 같다', (rate) => {
  for (const name of INSTRUMENTS) {
    const bank = renderBank(name, rate)
    const expected = legacyVoices.renderBank(name, rate)
    expect(bank.map((takes) => takes.length)).toEqual(expected.map((takes) => takes.length))
    for (const [layer, takes] of bank.entries()) {
      for (const [variant, samples] of takes.entries()) {
        const original = expected[layer]![variant]!
        expect(samples.every(Number.isFinite), name).toBe(true)
        expect(Buffer.from(samples.buffer).equals(Buffer.from(original.buffer)), name).toBe(true)
      }
    }
  }
}, 15_000)

function clickTrace(schedule: typeof scheduleClick, strong: boolean, customOutput: boolean) {
  const trace: unknown[][] = []
  const oscillator = {
    frequency: { value: 0 },
    start: (time: number) => trace.push(['start', time]),
    stop: (time: number) => trace.push(['stop', time]),
    connect: (node: unknown) => {
      trace.push(['connect gain', node === gain])
      return node
    },
  }
  const output = { id: 'custom' }
  const gain = {
    gain: {
      setValueAtTime: (value: number, time: number) => trace.push(['level', value, time]),
      exponentialRampToValueAtTime: (value: number, time: number) => trace.push(['ramp', value, time]),
    },
    connect: (node: unknown) => trace.push(['connect output', node]),
  }
  const context = {
    destination: { id: 'destination' },
    createOscillator: () => oscillator,
    createGain: () => gain,
  } as unknown as AudioContext
  const scheduled = schedule(context, { strong, time: 1.5 }, customOutput ? output as unknown as AudioNode : undefined)
  expect(scheduled).toBe(oscillator)
  return { trace, frequency: oscillator.frequency.value }
}

test.each([[true, false], [false, true]])('메트로놈 강박 %s와 출력 지정 %s 동작이 기존과 같다', (strong, customOutput) => {
  expect(clickTrace(scheduleClick, strong, customOutput)).toEqual(clickTrace(legacyTiming.scheduleClick, strong, customOutput))
})
