import onsetUrl from './live-worklet.ts?worker&url'
import captureUrl from './calibration-worklet.mjs?url&no-inline'
import { forCapture, forPlayback, resumeAudio } from './audio-session'
import { configure, constraints } from './calibration'
import type { LiveWorkletMessage } from './live-worklet'
import { TempoFollower } from '../../frontend/tempo-follow.mjs'
import { BeatPlan, ClickScheduler } from '../../frontend/timing-engine.mjs'
import { encodeWav, joinBlocks } from '../../frontend/beat-report.mjs'
import { TEMPO_WINDOW, type TempoFrame, type TempoPoint, type TempoSettings } from '../domain/tempo'

type Chunk = { time: number; samples: Float32Array }

export class TempoCapture {
  private readonly context: AudioContext
  private stream?: MediaStream
  private source?: MediaStreamAudioSourceNode
  private detector?: AudioWorkletNode
  private capture?: AudioWorkletNode
  private clicks?: ClickScheduler
  private follower?: TempoFollower
  private screenLock?: WakeLockSentinel
  private readonly blocks: Chunk[] = []
  private trace: TempoPoint[] = []
  private began = 0
  private closed = false

  constructor(private readonly settings: TempoSettings, private readonly ended: (message: string) => void) {
    if (!navigator.mediaDevices?.getUserMedia) throw new Error('마이크를 쓰려면 HTTPS 또는 localhost에서 열어 주세요. 녹음 파일로도 점검할 수 있어요.')
    if (typeof AudioContext === 'undefined' || typeof AudioWorkletNode === 'undefined') {
      throw new Error('이 브라우저는 마이크 점검을 지원하지 않아요. 녹음 파일로 점검해 주세요.')
    }
    forCapture()
    try { this.context = new AudioContext({ sampleRate: 44100, latencyHint: 'interactive' }) }
    catch (error) { forPlayback(); throw error }
  }

  private checkOpen() {
    if (this.closed) throw new DOMException('마이크 연결을 취소했어요.', 'AbortError')
  }

  async begin() {
    const audio = this.context
    await resumeAudio(audio)
    this.checkOpen()
    const stream = await navigator.mediaDevices.getUserMedia(constraints())
    if (this.closed) for (const track of stream.getTracks()) track.stop()
    this.checkOpen()
    this.stream = stream
    const tracks = stream.getAudioTracks()
    if (!tracks.length) throw new Error('마이크 입력을 받지 못했어요.')
    await Promise.all([audio.audioWorklet.addModule(onsetUrl), audio.audioWorklet.addModule(captureUrl)])
    this.checkOpen()

    const detector = this.detector = new AudioWorkletNode(audio, 'drum-onsets')
    const capture = this.capture = new AudioWorkletNode(audio, 'calibration-capture')
    await configure(detector, stream, audio)
    this.checkOpen()
    if (tracks.some(track => track.readyState === 'ended')) throw new Error('마이크 연결이 끊겼어요.')

    const mute = audio.createGain()
    mute.gain.value = 0
    mute.connect(audio.destination)
    const source = this.source = audio.createMediaStreamSource(stream)
    const { target, meter, click } = this.settings
    this.began = audio.currentTime
    const clickStart = target && click ? this.began + 0.2 : null
    const follower = this.follower = new TempoFollower({ target, clickStart })
    if (clickStart !== null && target !== null) {
      const plan = new BeatPlan({ bpm: target, startTime: clickStart, leadBars: 0, barBeats: meter })
      this.clicks = new ClickScheduler(audio, plan, time => detector.port.postMessage({ type: 'click', time }))
    }

    detector.port.onmessage = ({ data }: MessageEvent<LiveWorkletMessage>) => {
      if (data.type === 'onsets') for (const onset of data.events) follower.hit(onset)
    }
    capture.port.onmessage = ({ data }: MessageEvent<Chunk>) => this.blocks.push(data)
    source.connect(detector).connect(mute)
    source.connect(capture).connect(mute)
    const interrupted = () => this.ended('마이크 입력이 끊겨 그때까지 분석했어요.')
    for (const track of tracks) track.onended = interrupted
    detector.onprocessorerror = capture.onprocessorerror = interrupted
    audio.onstatechange = () => { if (audio.state !== 'running') interrupted() }
    void navigator.wakeLock?.request('screen').then(lock => {
      if (this.closed) return lock.release()
      this.screenLock = lock
    }).catch(() => undefined)
  }

  pumpClick() {
    this.clicks?.pump()
  }

  frame(): TempoFrame {
    const now = this.context.currentTime
    const elapsed = now - this.began
    const snapshot = this.follower!.snapshot(now)
    this.trace = this.trace.filter(point => elapsed - point.time <= TEMPO_WINDOW)
    if (snapshot.bpm !== null && !snapshot.resting) {
      this.trace.push({ time: elapsed, bpm: snapshot.bpm })
    }
    return { ...snapshot, elapsed, trace: this.trace }
  }

  close(keep = false): File | undefined {
    if (this.closed) return
    this.closed = true
    this.clicks?.stop()
    this.context.onstatechange = null
    this.source?.disconnect()
    for (const worklet of [this.detector, this.capture]) {
      if (!worklet) continue
      worklet.onprocessorerror = null
      worklet.port.onmessage = null
      worklet.port.close()
      worklet.disconnect()
    }
    for (const track of this.stream?.getTracks() ?? []) {
      track.onended = null
      track.stop()
    }
    void this.screenLock?.release().catch(() => undefined)
    void this.context.close().catch(() => undefined)
    forPlayback()
    if (!keep) return
    const samples = joinBlocks(this.blocks, this.context.sampleRate)
    this.blocks.length = 0
    return new File([encodeWav(samples, this.context.sampleRate)], '박자점검.wav', { type: 'audio/wav' })
  }
}
