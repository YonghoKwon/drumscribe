import detectorUrl from './live-worklet.ts?worker&url'
import { forCapture, forPlayback, resumeAudio } from './audio-session'
import { prepareKit, type KitPlayer } from './acoustic-kit'
import { constraints, configure } from './calibration'
import { scheduleClick } from './click'
import { planFor, type Frame, type Mode, type Selection } from '../domain/practice'
import { Performance } from '../domain/performance'
import type { LiveWorkletMessage } from './live-worklet'

export type Options = { click: boolean; kind: 'simple' | 'acoustic'; offset: number }
export type Capture = { file: File; startSeconds: number }

export class Session {
  private context: AudioContext
  private stream?: MediaStream
  private recorder?: MediaRecorder
  private recording?: Promise<File>
  private finishRecording?: () => void
  private node?: AudioWorkletNode
  private player?: KitPlayer
  private readonly plan
  private readonly performance
  private start = 0
  private recorded = 0
  private latency = 0
  private note = 0
  private click = 0
  private stopped = false
  private end = Infinity

  constructor(selection: Selection, readonly mode: Mode, private options: Options, private interrupt: (reason: string) => void) {
    this.plan = planFor(selection)
    if (!this.plan.events.length) throw new Error('이 구간에는 연주할 음이 없어요. 마디를 바꿔 주세요.')
    this.performance = new Performance(this.plan, mode === 'listen')
    if (typeof AudioContext === 'undefined') throw new Error('이 브라우저에서는 웹 오디오를 사용할 수 없어요. 기존 연주 점검을 열어 주세요.')
    if (mode === 'mic') forCapture()
    else forPlayback()
    try { this.context = new AudioContext({ sampleRate: 44100 }) }
    catch (error) { forPlayback(); throw error }
  }

  private check() {
    if (this.stopped) throw new DOMException('연습을 취소했어요.', 'AbortError')
  }

  private async microphone() {
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') throw new Error('HTTPS 또는 PC의 localhost에서 마이크를 열어 주세요. 녹음 파일도 사용할 수 있어요.')
    const stream = await navigator.mediaDevices.getUserMedia(constraints())
    if (this.stopped) stream.getTracks().forEach(track => track.stop())
    this.check()
    this.stream = stream
    for (const track of stream.getAudioTracks()) {
      track.onended = () => this.interrupt('마이크 연결이 끊겼어요.')
      track.onmute = () => this.interrupt('마이크 입력이 중단됐어요.')
    }
    return this.context.createMediaStreamSource(stream)
  }

  private async record(stream: MediaStream) {
    const recorder = new MediaRecorder(stream)
    this.recorder = recorder
    const chunks: Blob[] = []
    recorder.ondataavailable = event => { if (event.data.size) chunks.push(event.data) }
    this.recording = new Promise(resolve => {
      this.finishRecording = () => {
        const type = recorder.mimeType || chunks[0]?.type || 'audio/webm'
        const ext = type.includes('mp4') ? 'm4a' : type.includes('ogg') ? 'ogg' : 'webm'
        resolve(new File(chunks, 'practice.' + ext, { type }))
      }
      recorder.onstop = () => {
        this.finishRecording?.()
        if (!this.stopped) this.interrupt('녹음이 중단됐어요.')
      }
    })
    await new Promise<void>((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error('녹음을 시작하지 못했어요. 마이크 연결을 확인해 주세요.')), 5000)
      recorder.onstart = () => { clearTimeout(timer); this.recorded = this.context.currentTime; resolve() }
      recorder.onerror = () => {
        clearTimeout(timer)
        const message = '녹음 중 오류가 발생했어요.'
        reject(new Error(message))
        this.interrupt(message)
      }
      try { recorder.start(500) } catch (error) { clearTimeout(timer); this.recording = undefined; reject(error) }
    })
  }

  async begin(file?: File) {
    const ctx = this.context
    await resumeAudio(ctx)
    this.check()
    let audio: AudioBufferSourceNode | undefined
    if (this.mode === 'listen') {
      this.player = await prepareKit(ctx, ctx.destination, this.options.kind, this.plan.events.map(e => e.instrument))
    } else {
      if (!ctx.audioWorklet) throw new Error('실시간 점검을 지원하지 않는 환경이에요. HTTPS 또는 localhost에서 열어 주세요.')
      let source: AudioNode
      if (file) {
        audio = ctx.createBufferSource()
        audio.buffer = await ctx.decodeAudioData(await file.arrayBuffer())
        if (this.options.offset >= audio.buffer.duration) throw new Error('시작 위치가 파일 길이보다 길어요.')
        this.end = audio.buffer.duration - this.options.offset
        source = audio
      } else source = await this.microphone()
      this.check()
      await ctx.audioWorklet.addModule(detectorUrl)
      this.check()
      const node = new AudioWorkletNode(ctx, 'drum-onsets')
      this.node = node
      node.onprocessorerror = () => this.interrupt('소리 분석이 중단됐어요.')
      if (this.stream) {
        const profile = await configure(node, this.stream, ctx)
        this.latency = profile.latencyMs / 1000
        this.check()
        await this.record(this.stream)
      }
      this.check()
      node.port.onmessage = ({ data }: MessageEvent<LiveWorkletMessage>) => {
        if (data.type === 'onsets' && !this.stopped) for (const event of data.events) {
          this.performance.hit({ ...event, time: event.time - this.start, detectedAt: ctx.currentTime - this.start })
        }
      }
      source.connect(node)
      node.connect(ctx.destination)
    }
    this.check()
    const beat = 60 / this.plan.bars[0]!.bpm
    const count = this.mode === 'mic' ? Math.ceil(this.plan.first.ticks / 4) : 0
    this.start = ctx.currentTime + 0.12 + count * beat
    for (let i = 0; i < count; i++) this.soundClick(this.start - (count - i) * beat, i === 0)
    if (audio) {
      audio.connect(ctx.destination)
      audio.start(this.start, this.options.offset)
    }
    if (this.mode === 'listen') this.end = this.plan.duration + 0.25
    ctx.onstatechange = () => {
      if (!this.stopped && ctx.state !== 'running') this.interrupt('오디오 재생이 중단됐어요.')
    }
  }

  private soundClick(time: number, strong: boolean) {
    this.node?.port.postMessage({ type: 'click', time })
    scheduleClick(this.context, { time, strong })
  }

  frame(): Frame | null {
    const time = this.context.currentTime - this.start
    if (time >= this.end) return null
    const { notes, clicks } = this.plan
    while (this.player && this.note < notes.length && notes[this.note]!.time <= time + 0.15) {
      const note = notes[this.note++]!
      if (note.time >= time) this.player(note.hit, this.start + note.time)
    }
    while (this.options.click && this.mode !== 'file' && this.click < clicks.length && clicks[this.click]!.time <= time + 0.15) {
      const click = clicks[this.click++]!
      if (click.time >= time) this.soundClick(this.start + click.time, click.strong)
    }
    const elapsed = this.mode === 'mic' ? time : Math.max(time, 0)
    return this.performance.frame(elapsed, this.latency)
  }

  async close(): Promise<Capture | undefined> {
    if (this.stopped) return
    this.stopped = true
    this.node?.port.postMessage({ type: 'stop' })
    this.node?.port.close()
    this.node?.disconnect()
    try {
      if (this.recorder?.state === 'recording' || this.recorder?.state === 'paused') this.recorder.stop()
    } catch { this.finishRecording?.() }
    this.stream?.getTracks().forEach(track => track.stop())
    void this.context.close().catch(() => undefined)
    forPlayback()
    if (this.recording) {
      const timer = setTimeout(() => this.finishRecording?.(), 5000)
      const file = await this.recording
      clearTimeout(timer)
      return { file, startSeconds: Math.max(0, this.start - this.recorded) }
    }
  }
}
