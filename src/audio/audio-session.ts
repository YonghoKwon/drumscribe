type SessionType = 'play-and-record' | 'playback'

/** Safari requires a capture-compatible audio session before opening the microphone. */
function setSessionType(type: SessionType): void {
  try {
    const session = (globalThis.navigator as (Navigator & { audioSession?: { type: SessionType } }) | undefined)?.audioSession
    if (session) session.type = type
  } catch {
    return
  }
}

export const forCapture = () => setSessionType('play-and-record')
export const forPlayback = () => setSessionType('playback')

export async function resumeAudio(context: AudioContext) {
  let timer: ReturnType<typeof setTimeout> | undefined
  try {
    await Promise.race([context.resume(), new Promise<never>((_, reject) => {
      timer = setTimeout(() => reject(new Error('오디오가 시작되지 않았어요. 소리 출력 장치를 확인하고 다시 시도해 주세요.')), 8000)
    })])
  } finally {
    clearTimeout(timer)
  }
}
