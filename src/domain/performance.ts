import { LiveFollower, type LiveNote, type Onset } from './live-engine'
import { CueHold, type Cue, type Frame, type planFor } from './practice'

type Plan = ReturnType<typeof planFor>

/** 악보 속도가 바뀌는 곳에서만 추적 기준을 바꾼다. 화면과 메트로놈은 같은 시계를 쓴다. */
export class Performance {
  private index = 0
  private readonly groups: { time: number; follower: LiveFollower }[] = []
  private current = 0
  private readonly hold = new CueHold()
  private cue: Cue = 'waiting'
  private offsets: number[] = []
  private heard = 0

  constructor(private plan: Plan, private listening: boolean) {
    if (listening) return
    let note = 0
    for (let i = 0; i < plan.bars.length;) {
      const first = plan.bars[i++]!
      while (plan.bars[i]?.bpm === first.bpm) i++
      const until = plan.bars[i]?.time ?? Infinity
      const start = note
      while (note < plan.notes.length && plan.notes[note]!.time < until) note++
      this.groups.push({ time: first.time, follower: new LiveFollower(plan.events.slice(start, note), first.bpm, {
        startTick: first.tick, startTime: first.time, barTicks: first.ticks,
      }) })
    }
  }

  private tracker(time: number) {
    while (this.groups[this.current + 1] && this.groups[this.current + 1]!.time <= time) {
      this.current++
      this.heard = 0
      this.cue = 'waiting'
    }
    return this.groups[this.current]!.follower
  }

  private observe(notes: LiveNote[]) {
    const last = notes.at(-1)
    if (!last) return
    this.cue = last.status
    if (last.offset_ms !== null) {
      this.heard++
      this.offsets = [...this.offsets.slice(-23), last.offset_ms]
    }
  }

  hit(onset: Onset) {
    if (!this.listening && onset.time >= -0.05) this.observe(this.tracker(onset.time).hit(onset))
  }

  frame(time: number, latency: number): Frame {
    const bars = this.plan.bars
    while (bars[this.index + 1] && bars[this.index + 1]!.time <= time) this.index++
    const bar = bars[this.index]!
    const tick = Math.min(this.plan.end, bar.tick + Math.max(0, time - bar.time) * bar.bpm / 15)
    const count = Math.min(Math.ceil(bar.ticks / 4), Math.max(0, Math.ceil(-time * bar.bpm / 60)))
    const base = { bar: bar.number, target: bar.bpm, tick, count, offsets: this.offsets }
    if (time < 0 || this.listening) return { ...base, cue: time < 0 ? 'ready' : 'listen', bpm: null }
    if (time >= this.plan.duration) return { ...base, cue: 'end', bpm: null }
    const tracker = this.tracker(time - latency)
    this.observe(tracker.advance(time - latency))
    const cue = this.hold.show(time, tracker.lost ? 'lost' : this.heard ? this.cue : 'waiting')
    return { ...base, cue, bpm: this.heard >= 2 && !tracker.lost ? Math.round(tracker.bpm) : null }
  }
}
