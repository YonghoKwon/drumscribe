import type { LevelProfile } from '../domain/calibration'

type DeviceIdentity = { deviceId?: string; groupId?: string; label?: string }
type CalibrationStorage = Pick<Storage, 'getItem' | 'setItem'>
export type CalibrationProfile = {
  latencyMs: number
  spreadMs?: number
  offsets?: number[]
  method?: 'manual-eight' | 'speaker-loopback-eight'
  levels?: LevelProfile
  savedAt?: string
}

const STORE = 'drumscribe.microphone-calibration.v1'
const SELECTED = 'drumscribe.microphone-choice.v1'

export function profileKey(input: DeviceIdentity, output: DeviceIdentity | undefined, sampleRate: number): string {
  return JSON.stringify([input.deviceId, input.groupId || '', output?.deviceId || 'default', output?.groupId || '', output?.label || '', sampleRate])
}

function profiles(storage: CalibrationStorage): Record<string, CalibrationProfile> {
  return JSON.parse(storage.getItem(STORE) || '{}') as Record<string, CalibrationProfile>
}

export function loadProfile(key: string, storage: CalibrationStorage = localStorage): CalibrationProfile {
  return profiles(storage)[key] || { latencyMs: 0 }
}

export function saveProfile(key: string, profile: CalibrationProfile, storage: CalibrationStorage = localStorage): CalibrationProfile {
  const all = profiles(storage)
  const saved = { ...profile, savedAt: new Date().toISOString() }
  all[key] = saved
  storage.setItem(STORE, JSON.stringify(all))
  return saved
}

export function removeProfile(key: string, storage: CalibrationStorage = localStorage): void {
  const remaining = Object.fromEntries(Object.entries(profiles(storage)).filter(([savedKey]) => savedKey !== key))
  storage.setItem(STORE, JSON.stringify(remaining))
}

export function getSelectedMicrophone(): string {
  try {
    return localStorage.getItem(SELECTED) || ''
  } catch {
    return ''
  }
}

export function setSelectedMicrophone(deviceId: string): void {
  localStorage.setItem(SELECTED, deviceId)
}
