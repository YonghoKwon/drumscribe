export function scheduleClick(
  ctx: AudioContext,
  event: { strong: boolean; time: number },
  output: AudioNode = ctx.destination,
): OscillatorNode {
  const oscillator = ctx.createOscillator()
  const gain = ctx.createGain()
  oscillator.frequency.value = event.strong ? 2520 : 2400
  gain.gain.setValueAtTime(event.strong ? 0.06 : 0.035, event.time)
  gain.gain.exponentialRampToValueAtTime(0.0001, event.time + 0.012)
  oscillator.connect(gain).connect(output)
  oscillator.start(event.time)
  oscillator.stop(event.time + 0.015)
  return oscillator
}
