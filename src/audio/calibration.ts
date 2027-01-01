import {
  getSelectedMicrophone, loadProfile, profileKey, removeProfile, saveProfile, type CalibrationProfile,
} from '../data/calibration'
import { levelProfile, loopbackLatency, manualLatency, observedTaps } from '../domain/calibration'
import { forCapture, forPlayback, resumeAudio } from './audio-session'
import captureModuleUrl from './calibration-worklet.mjs?url&no-inline'
import { scheduleClick } from './click'

export { getSelectedMicrophone, setSelectedMicrophone } from '../data/calibration'
export type CalibrationKind = 'auto' | 'manual' | 'levels'

type CaptureChunk = { time: number; samples: Float32Array }
const SAMPLE_RATE = 44100
const INTERVAL = .75
let microphoneIds: Set<string> | undefined

export async function listMicrophones(): Promise<{ deviceId: string; label: string }[]> {
  const devices = await navigator.mediaDevices?.enumerateDevices() ?? []
  const inputs = devices.filter(device => device.kind === 'audioinput' && device.deviceId && device.deviceId !== 'default')
  microphoneIds = new Set(inputs.map(device => device.deviceId))
  return [
    { deviceId: '', label: '기본 마이크' },
    ...inputs.map(({ deviceId, label }, index) => ({ deviceId, label: label || `마이크 ${index + 1}` })),
  ]
}

export function constraints(): MediaStreamConstraints {
  const selected = getSelectedMicrophone()
  const deviceId = selected && (!microphoneIds || microphoneIds.has(selected)) ? { exact: selected } : undefined
  return { audio: { deviceId, echoCancellation: false, noiseSuppression: false, autoGainControl: false } }
}

async function keyFor(stream: MediaStream, context: AudioContext): Promise<string> {
  const track = stream.getAudioTracks()[0]
  if (!track) throw new Error('마이크 입력을 받지 못했어요.')
  const devices = await navigator.mediaDevices.enumerateDevices()
  const sinkId = (context as AudioContext & { sinkId?: string }).sinkId || 'default'
  const output = devices.find(device => device.kind === 'audiooutput' && device.deviceId === sinkId)
  return profileKey(track.getSettings(), output, context.sampleRate)
}

export async function configure(node: AudioWorkletNode, stream: MediaStream, context: AudioContext): Promise<CalibrationProfile> {
  const profile = loadProfile(await keyFor(stream, context))
  node.port.postMessage({
    type: 'configure',
    latencySeconds: (profile.latencyMs || 0) / 1000,
    parameters: profile.levels ? { minimumFluxByBand: profile.levels.minimumFluxByBand } : {},
  })
  return profile
}

function cancellation(): Error {
  return new Error('보정을 취소했어요.')
}

async function abortable<T>(work: Promise<T>, signal: AbortSignal): Promise<T> {
  let abort: () => void = () => undefined
  const cancelled = new Promise<never>((_, reject) => {
    abort = () => reject(cancellation())
    signal.addEventListener('abort', abort, { once: true })
    if (signal.aborted) abort()
  })
  try {
    return await Promise.race([work, cancelled])
  } finally {
    signal.removeEventListener('abort', abort)
  }
}

function openMicrophone(signal: AbortSignal, setStream: (stream: MediaStream) => void): Promise<MediaStream> {
  return abortable(navigator.mediaDevices.getUserMedia(constraints()).then(input => {
    if (signal.aborted) {
      for (const track of input.getTracks()) track.stop()
      throw cancellation()
    }
    setStream(input)
    return input
  }), signal)
}

function captureStatus(kind: CalibrationKind, now: number, begin: number): string {
  if (kind === 'manual') {
    const beat = Math.floor((now - begin) / INTERVAL)
    return beat < 2 ? '준비 2박 · 헤드폰 클릭을 들어 주세요' : `${Math.min(8, beat - 1)} / 8번 · 클릭에 맞춰 쳐 주세요`
  }
  if (kind === 'levels') {
    const elapsed = now - begin - 2
    const group = Math.min(2, Math.max(0, Math.floor(elapsed / 3)))
    return elapsed < 0 ? '조용히 기다려 주세요 · 방 잡음 측정' : `${['킥', '스네어', '하이햇'][group]}을 몇 번 쳐 주세요`
  }
  return '스피커 클릭 8번을 듣고 있어요 · 조용히 기다려 주세요'
}

export async function calibrate(kind: CalibrationKind, signal: AbortSignal, status: (text: string) => void): Promise<string> {
  if (signal.aborted) throw cancellation()
  status('마이크를 연결하고 있어요.')
  forCapture()
  let context: AudioContext | undefined
  let stream: MediaStream | undefined
  let source: MediaStreamAudioSourceNode | undefined
  let node: AudioWorkletNode | undefined
  let mute: GainNode | undefined
  let ticker: ReturnType<typeof setInterval> | undefined
  let timer: ReturnType<typeof setTimeout> | undefined
  try {
    const audio = context = new AudioContext({ latencyHint: 'interactive', sampleRate: SAMPLE_RATE })
    await abortable(resumeAudio(audio), signal)
    if (signal.aborted) throw cancellation()
    const input = await openMicrophone(signal, opened => { stream = opened })
    const key = await abortable(keyFor(input, audio), signal)
    const previous = loadProfile(key)
    await abortable(audio.audioWorklet.addModule(captureModuleUrl), signal)
    if (signal.aborted) throw cancellation()

    node = new AudioWorkletNode(audio, 'calibration-capture')
    mute = audio.createGain()
    mute.gain.value = 0
    node.connect(mute).connect(audio.destination)
    source = audio.createMediaStreamSource(input)
    source.connect(node)
    const chunks: CaptureChunk[] = []
    node.port.onmessage = (event: MessageEvent<CaptureChunk>) => chunks.push(event.data)

    const begin = audio.currentTime + .5
    const times = kind === 'levels' ? [] : Array.from({ length: kind === 'manual' ? 10 : 8 }, (_, index) => begin + index * INTERVAL)
    for (const time of times) scheduleClick(audio, { time, strong: false })
    const end = kind === 'levels' ? begin + 11 : times.at(-1)! + .7
    status(captureStatus(kind, audio.currentTime, begin))
    ticker = setInterval(() => status(captureStatus(kind, audio.currentTime, begin)), 100)
    await abortable(new Promise<void>(resolve => {
      timer = setTimeout(resolve, Math.max(0, end - audio.currentTime) * 1000)
    }), signal)
    if (signal.aborted) throw cancellation()

    const base = chunks[0]?.time
    if (base == null || base >= end) throw new Error('마이크 입력을 받지 못했어요.')
    const pcm = new Float32Array(Math.ceil((end - base) * audio.sampleRate))
    for (const chunk of chunks) {
      const at = Math.round((chunk.time - base) * audio.sampleRate)
      if (at >= 0 && at < pcm.length) pcm.set(chunk.samples.subarray(0, pcm.length - at), at)
    }
    if (kind === 'levels') {
      const sections = [0, 1, 2].map(index => ({
        start: begin + 2 + index * 3 - base, end: begin + 5 + index * 3 - base,
      }))
      const levels = levelProfile(pcm, audio.sampleRate, sections)
      saveProfile(key, { ...previous, levels })
      return `소리 크기를 저장했어요 · 방 잡음 RMS ${levels.noiseRms.toFixed(5)}`
    }
    const clicks = times.map(time => time - base)
    const latency = kind === 'auto'
      ? loopbackLatency(pcm, audio.sampleRate, clicks)
      : manualLatency(clicks.slice(2), observedTaps(pcm, audio.sampleRate, clicks, previous.latencyMs))
    saveProfile(key, { ...previous, ...latency })
    return `지연 ${latency.latencyMs.toFixed(1)}ms를 저장했어요 · 흔들림 ${latency.spreadMs.toFixed(1)}ms`
  } finally {
    clearInterval(ticker)
    clearTimeout(timer)
    if (node) {
      node.port.onmessage = null
      node.port.close()
      node.disconnect()
    }
    mute?.disconnect()
    source?.disconnect()
    for (const track of stream?.getTracks() ?? []) track.stop()
    try {
      if (context && context.state !== 'closed') await context.close()
    } finally {
      forPlayback()
    }
  }
}

export async function resetCalibration(signal = new AbortController().signal): Promise<void> {
  if (signal.aborted) throw cancellation()
  forCapture()
  let stream: MediaStream | undefined
  let context: AudioContext | undefined
  try {
    const input = await openMicrophone(signal, opened => { stream = opened })
    if (signal.aborted) throw cancellation()
    context = new AudioContext({ sampleRate: SAMPLE_RATE })
    const key = await abortable(keyFor(input, context), signal)
    if (signal.aborted) throw cancellation()
    removeProfile(key)
  } finally {
    for (const track of stream?.getTracks() ?? []) track.stop()
    try {
      if (context && context.state !== 'closed') await context.close()
    } finally {
      forPlayback()
    }
  }
}
