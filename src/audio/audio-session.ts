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
