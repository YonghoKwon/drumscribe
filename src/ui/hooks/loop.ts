import { useEffect, useState } from 'react'

/** 켜져 있는 동안 처음부터 끝까지 되풀이하는 위치(틱). 꺼지면 null이다. */
export function useLoop(on: boolean, ticks: number, bpm: number): number | null {
  const [tick, setTick] = useState<number | null>(null)
  useEffect(() => {
    if (!on) return
    let frame = 0
    let from: number | null = null
    const step = (now: number) => {
      from ??= now
      setTick((((now - from) / 1000) * (bpm / 15)) % ticks)
      frame = requestAnimationFrame(step)
    }
    frame = requestAnimationFrame(step)
    return () => {
      cancelAnimationFrame(frame)
      setTick(null)
    }
  }, [on, ticks, bpm])
  return tick
}
